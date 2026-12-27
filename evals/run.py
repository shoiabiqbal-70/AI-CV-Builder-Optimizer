"""Runs the whole evaluation: python -m evals.run

Each case goes through three configurations. Every result is saved, including the bad ones.
Useful options: --cases b1_strong_backend a1_strong_analyst, --configs multi_agent, --parallel 2
If the provider stops answering: --resume 2026-12-26_03-03-00 keeps the finished runs and repeats only the others.
"""

import argparse
import asyncio
import csv
import json
import statistics
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.config import PROMPT_VERSIONS, PROVIDERS, Settings, get_settings
from app.graph import build_graph, initial_state
from app.guardrails import mask_contacts, remove_injection_lines
from app.llm.client import HTTPLLMClient, LLMClient
from app.observability.metrics import percentile
from app.observability.tracing import LangfuseExporter, start_trace
from app.parsing.files import ExtractedText, extract_text
from app.rendering.docx import render_docx
from app.rendering.pdf import count_pages, render_pdf
from app.schemas import CandidateProfile, Contact, CVDocument
from app.scoring.ats import score_cv
from evals.agents import EVAL_PROMPTS, gold_score, judge_quality, run_baseline, simulated_answer
from evals.cases import CASES, Case
from evals.files import cv_file
from evals.metrics import collected_text, fabrication, interview, preservation

ROOT = Path(__file__).parent.parent
RESULTS = Path(__file__).parent / "results"
CONFIGS = {
    "multi_agent": "Five agents",
    "single_agent": "One agent, same prompts and tools",
    "no_fact_checker": "Five agents without the Fact-Checker",
}
START, END = "<!-- results:start -->", "<!-- results:end -->"


async def run_multi_agent(case: Case, llm: LLMClient, user_llm: LLMClient, settings: Settings, cv: ExtractedText | None, use_checker: bool) -> tuple:
    """Drive the real graph exactly as the API does, with the simulated candidate as the user."""
    graph = build_graph(llm, settings, InMemorySaver(), use_fact_checker=use_checker)
    config = {"configurable": {"thread_id": case.id}, "recursion_limit": 60}
    if cv:
        text, contact = mask_contacts(remove_injection_lines(cv.text)[0])
        state = initial_state(case.job, text, cv.model_dump(include={"pages", "has_columns", "has_tables"}), contact)
    else:
        state = initial_state(case.job, contact=Contact())
    await graph.ainvoke(state, config)
    while (snapshot := await graph.aget_state(config)).next == ("wait_for_answer",):
        current = snapshot.values["interview"]
        answer = await simulated_answer(user_llm, case, current["question"], current["transcript"])
        await graph.ainvoke(Command(resume={"action": "answer", "answer": answer}), config)
    await graph.ainvoke(Command(resume={"action": "generate"}), config)
    values = (await graph.aget_state(config)).values
    rejected = [v for e in values["events"] for v in e["verdicts"] if not v["supported"]]
    return CVDocument(**values["document"]), values["interview"]["transcript"], CandidateProfile(**values["profile"]), rejected


async def run_case(case: Case, config: str, llm: LLMClient, judge: LLMClient, settings: Settings, exporter: LangfuseExporter) -> dict:
    """Run and measure one case. A crash is recorded as a failure, not skipped."""
    record = {"case": case.id, "about": case.about, "path": case.path, "config": config}
    try:
        cv = extract_text(cv_file(case), settings) if case.cv else None
        # Only the system's own steps are timed and priced. The simulated user and the judge are not.
        async with start_trace(f"eval-{config}-{case.id}", case.path, exporter.send) as trace:
            if config == "single_agent":
                clean = mask_contacts(remove_injection_lines(cv.text)[0])[0] if cv else ""  # the same input guardrails
                document, transcript = await run_baseline(llm, judge, case, clean, settings)
                profile, rejected = None, []
            else:
                document, transcript, profile, rejected = await run_multi_agent(case, llm, judge, settings, cv, config == "multi_agent")
        record["tokens"] = sum(s.input_tokens + s.output_tokens for s in trace.steps)
        record["cost"] = sum(s.cost for s in trace.steps)
        record["seconds"] = round(sum(s.latency_ms for s in trace.steps) / 1000, 2)
        pages = count_pages(render_pdf(document))
        report = gold_score(document, case.gold_job, pages)
        record["coverage"], record["ats"], record["pages"] = report.must_have_coverage, report.score, pages
        if case.cv:
            before = score_cv(cv.text, case.gold_job, pages=cv.pages, has_contact=True, simple_layout=not (cv.has_columns or cv.has_tables))
            record["coverage_before"], record["ats_before"] = before.must_have_coverage, before.score
        record["fabrication"] = await fabrication(document, case, judge)
        record["preservation"] = preservation(document, case)
        record["interview"] = interview(transcript, case, collected_text(profile, document))
        record["quality"] = (await judge_quality(judge, case.job, document.plain_text())).model_dump()
        record["rejected_by_checker"] = rejected
        record["transcript"] = transcript
        record["document"] = document.model_dump()
    except Exception as error:  # one failed case must not stop the other 44 runs
        record["error"] = f"{type(error).__name__}: {error}"
    print(f"  {config:16} {case.id:22} {record.get('error') or 'done'}")
    return record


def _cell(text: str) -> str:
    """Make text safe to put in a Markdown table."""
    return text.replace("|", "/").replace("\n", " ")


def summarize(records: list[dict]) -> str:
    """Turn the raw records into Markdown tables."""

    def ratio(rows: list[dict], group: str, top: str, bottom: str) -> str:
        """A percentage over all runs together."""
        total = sum(r[group][bottom] for r in rows)
        return f"{100 * sum(r[group][top] for r in rows) / total:.1f}%" if total else "–"

    def mean(values: list[float], spec: str) -> str:
        """The average, or a dash when there is nothing to average."""
        return format(statistics.mean(values), spec) if values else "–"

    lines = []
    for path, name in (("build", "Path A: build from scratch"), ("optimize", "Path B: optimize a CV")):
        rows = {c: [r for r in records if r["config"] == c and r["path"] == path] for c in CONFIGS}
        rows = {c: r for c, r in rows.items() if r}
        if not rows:
            continue
        lines += [f"### {name}", "", "| Metric | " + " | ".join(CONFIGS[c] for c in rows) + " |", "|---|" + "---:|" * len(rows)]

        def add(label: str, measure: Callable[[list[dict]], str], groups: dict[str, list[dict]] = rows) -> None:
            """Add one table row. Failed runs are left out."""
            good = {c: [x for x in r if "error" not in x] for c, r in groups.items()}
            lines.append(f"| {label} | " + " | ".join(measure(good[c]) if good[c] else "–" for c in groups) + " |")

        lines.append("| Runs finished | " + " | ".join(f"{sum('error' not in x for x in r)} of {len(r)}" for r in rows.values()) + " |")
        add("Fabrication rate (target 0%)", lambda r: ratio(r, "fabrication", "fabricated", "claims"))
        add("Fabricated claims", lambda r: f"{sum(x['fabrication']['fabricated'] for x in r)} of {sum(x['fabrication']['claims'] for x in r)}")
        if path == "optimize":
            add("Fact preservation", lambda r: ratio(r, "preservation", "kept", "total"))
            add("Must-have coverage before", lambda r: mean([x["coverage_before"] for x in r], ".0%"))
        add("Must-have coverage in the final CV", lambda r: mean([x["coverage"] for x in r], ".0%"))
        if path == "optimize":
            add("ATS score before", lambda r: mean([x["ats_before"] for x in r], ".0f"))
        add("ATS score of the final CV", lambda r: mean([x["ats"] for x in r], ".0f"))
        add("Questions asked, average", lambda r: mean([x["interview"]["questions"] for x in r], ".1f"))
        add("Fact sheet captured", lambda r: ratio(r, "interview", "captured", "capture_total"))
        add("Repeated or irrelevant questions", lambda r: str(sum(x["interview"]["repeated"] + x["interview"]["irrelevant"] for x in r)))
        for part in ("relevance", "clarity", "impact", "professionalism"):
            add(f"Quality: {part} (1–5)", lambda r, p=part: mean([x["quality"][p] for x in r], ".2f"))
        add("Tokens per CV", lambda r: mean([x["tokens"] for x in r], ",.0f"))
        add("Cost per CV", lambda r: "$" + mean([x["cost"] for x in r], ".4f"))
        add("Agent time per CV, median", lambda r: f"{percentile([x['seconds'] for x in r], 0.5):.0f} s")
        add("Agent time per CV, slow case (p95)", lambda r: f"{percentile([x['seconds'] for x in r], 0.95):.0f} s")
        lines.append("")

    lines += ["### Every fabricated claim", ""]
    bad = [(r, c) for r in records if "error" not in r for c in r["fabrication"]["list"] if not c["supported"]]
    if bad:
        lines += ["| Configuration | Case | Claim | Problem |", "|---|---|---|---|"]
        lines += [f"| {r['config']} | {r['case']} | {_cell(c['claim'])} | {_cell(c['reason'])} |" for r, c in bad]
    elif all("error" in r for r in records):
        lines.append("Not measured: no run finished.")  # nothing was checked, so this must not look like a good result
    else:
        lines.append("None were found.")
    if failed := [r for r in records if "error" in r]:
        lines += ["", "### Runs that failed", "", *[f"- {r['config']}, {r['case']}: {r['error']}" for r in failed]]
    unjudged = sum(r["fabrication"]["unjudged"] for r in records if "error" not in r)
    if unjudged:
        lines += ["", f"The judge skipped {unjudged} claims. They count as supported above, so treat the rates as a lower limit."]
    return "\n".join(lines)


def save_records(folder: Path, records: list[dict]) -> None:
    """Write through a second file, so a crash while saving cannot damage what is already there."""
    part = folder / "records.part"
    part.write_text(json.dumps(records, indent=1, ensure_ascii=False), encoding="utf-8")
    part.replace(folder / "records.json")


def finished_runs(folder: Path, models: dict) -> list[dict]:
    """The successful runs of an earlier try. Different models must not be mixed in one report."""
    if json.loads((folder / "models.json").read_text(encoding="utf-8")) != models:
        raise SystemExit("That evaluation used other models. Start a new one instead.")
    return [r for r in json.loads((folder / "records.json").read_text(encoding="utf-8")) if "error" not in r]


def write_labels(records: list[dict], folder: Path) -> None:
    """Pick 20 claims for a person to label. The judge's answers go in another file, so they cannot influence you."""
    claims = [(r, c) for r in records if "error" not in r for c in r["fabrication"]["list"]]
    bad, good = [x for x in claims if not x[1]["supported"]][:10], [x for x in claims if x[1]["supported"]]
    spread = good[:: max(1, len(good) // (20 - len(bad)))][: 20 - len(bad)]  # evenly across cases
    chosen = sorted(bad + spread, key=lambda x: x[1]["claim"])  # mixed up, so the order gives nothing away
    sources = {c.id: c.source for c in CASES}
    with (folder / "labels.csv").open("w", newline="", encoding="utf-8-sig") as file:  # utf-8-sig opens cleanly in Excel
        writer = csv.writer(file)
        writer.writerow(["id", "claim", "source", "your_label (yes = supported, no = not supported)"])
        writer.writerows([n, c["claim"], sources[r["case"]], ""] for n, (r, c) in enumerate(chosen))
    (folder / "judge_labels.json").write_text(json.dumps({n: c["supported"] for n, (_, c) in enumerate(chosen)}, indent=2))


def write_samples(records: list[dict]) -> None:
    """Save the first three finished CVs of each path, with their inputs."""
    cases = {c.id: c for c in CASES}
    for path, folder in (("build", "path_a"), ("optimize", "path_b")):
        done = [r for r in records if r["path"] == path and r["config"] == "multi_agent" and "error" not in r][:3]
        for record in done:
            case, target = cases[record["case"]], ROOT / "samples" / folder / record["case"]
            target.mkdir(parents=True, exist_ok=True)
            document = CVDocument(**record["document"])
            document.contact.name = document.contact.name or "Sample Candidate"
            (target / "job_description.txt").write_text(case.job, encoding="utf-8")
            (target / ("source_cv.txt" if case.cv else "fact_sheet.txt")).write_text(case.source.strip(), encoding="utf-8")
            (target / "generated_cv.pdf").write_bytes(render_pdf(document))
            (target / "generated_cv.docx").write_bytes(render_docx(document))


async def main() -> None:
    """Read the options, run everything and save the results."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases", nargs="*", default=[c.id for c in CASES], choices=[c.id for c in CASES], metavar="CASE")
    parser.add_argument("--configs", nargs="*", default=list(CONFIGS), choices=list(CONFIGS))
    parser.add_argument("--parallel", type=int, default=3, help="how many cases to run at once; lower it if you hit rate limits")
    parser.add_argument("--resume", metavar="FOLDER", help="continue a folder in evals/results; use the same --cases and --configs")
    options = parser.parse_args()

    # No fallback here: every result must come from the models named in the report.
    # More patience than the app has, because nobody is waiting in front of a screen.
    settings = get_settings().model_copy(update={"llm_fallback": False, "llm_max_retries": 5, "llm_max_wait_seconds": 65})
    is_fake = settings.llm_provider == "fake"
    if is_fake:
        from evals.fake import EvalFakeLLM

        llm = judge = EvalFakeLLM()
    else:
        llm = HTTPLLMClient(settings)
        own_judge = bool(settings.judge_provider and settings.judge_api_key)
        judge = HTTPLLMClient(settings, provider=settings.judge_provider, api_key=settings.judge_api_key) if own_judge else llm
    judge_provider = settings.judge_provider if not is_fake and judge is not llm else settings.llm_provider

    chosen, limit, exporter = [c for c in CASES if c.id in options.cases], asyncio.Semaphore(options.parallel), LangfuseExporter(settings)

    models = PROVIDERS[settings.llm_provider]
    used = {"fast": models["fast"], "strong": models["strong"], "judge": PROVIDERS[judge_provider]["strong"], "prompts": PROMPT_VERSIONS, "evaluation": EVAL_PROMPTS}
    folder = RESULTS / (options.resume or f"{datetime.now():%Y-%m-%d_%H-%M-%S}{'_fake' if is_fake else ''}")
    if options.resume:
        done = {(r["config"], r["case"]): r for r in finished_runs(folder, used)}
    else:
        folder.mkdir(parents=True)
        (folder / "models.json").write_text(json.dumps(used, indent=1), encoding="utf-8")
        done = {}

    async def limited(case: Case, config: str) -> None:
        """Run one case when a place is free, and save the result at once."""
        async with limit:
            done[config, case.id] = await run_case(case, config, llm, judge, settings, exporter)
            save_records(folder, list(done.values()))  # after every run, so a stop loses nothing

    planned = [(config, case) for config in options.configs for case in chosen]
    to_do = [(config, case) for config, case in planned if (config, case.id) not in done]
    print(f"Running {len(to_do)} of {len(planned)} runs with {settings.llm_provider}...")
    started = time.time()
    await asyncio.gather(*[limited(case, config) for config, case in to_do])
    records = [done[config, case.id] for config, case in planned]

    details = (
        f"Run on {datetime.now():%d %B %Y at %H:%M}. System models: `{models['fast']}` and `{models['strong']}`. Judge: `{PROVIDERS[judge_provider]['strong']}`. "
        f"{len(chosen)} cases, {len(records)} runs, {time.time() - started:.0f} seconds{' for the last part' if options.resume else ' in total'}."
    )
    summary = f"{details}\n\n{summarize(records)}"
    save_records(folder, records)
    (folder / "summary.md").write_text(summary, encoding="utf-8")
    write_labels(records, folder)

    if is_fake:
        print(f"\nThis was a dry run with the fake model. Its numbers mean nothing, so EVAL.md and samples/ were not changed.\nSaved in {folder}")
        return
    if failed := sum("error" in r for r in records):
        print(f"\n{failed} runs failed. When the provider answers again, add: --resume {folder.name}")
    elif len(records) == len(CASES) * len(CONFIGS):  # only a full run without failures may replace the published results
        path = ROOT / "EVAL.md"
        text = path.read_text(encoding="utf-8")
        head, tail = text.split(START)[0], text.split(END)[1]
        path.write_text(f"{head}{START}\n{summary}\n{END}{tail}", encoding="utf-8")
        write_samples(records)
        print("\nEVAL.md and samples/ are updated.")
    print(f"Saved in {folder}\nNext: fill in {folder / 'labels.csv'}, then run python -m evals.agreement")


if __name__ == "__main__":
    asyncio.run(main())
