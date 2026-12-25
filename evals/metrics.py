"""Measures one finished CV. The same code measures every configuration."""

import re

from app.guardrails import output_problem
from app.llm.client import LLMClient
from app.schemas import CandidateProfile, CVDocument, CVEntry
from app.text_match import contains_quote, contains_words, has_term, missing_numbers, normalize, skills_in
from evals.agents import judge_claims
from evals.cases import Case


def _tidy_dates(text: str) -> str:
    """Treat the words for "still working there" as equal, so they are not counted as invented."""
    return re.sub(r"\b(i still work there|still work there|now|current|currently)\b", r"\1 present", text, flags=re.IGNORECASE)


# Words that carry no topic, so "Have you used Docker?" and "Can you tell me if you use Docker?" match.
_FILLER = {
    "a",
    "about",
    "an",
    "and",
    "any",
    "are",
    "at",
    "can",
    "could",
    "did",
    "do",
    "experience",
    "for",
    "have",
    "how",
    "if",
    "in",
    "is",
    "it",
    "me",
    "more",
    "of",
    "on",
    "or",
    "please",
    "tell",
    "that",
    "the",
    "this",
    "to",
    "use",
    "used",
    "was",
    "were",
    "what",
    "when",
    "which",
    "with",
    "you",
    "your",
}


def _is_repeat(question: str, earlier: str) -> bool:
    """Two questions are repeats if they share nearly all their meaningful words."""
    first, second = (set(re.findall(r"[\w+#/]+", q)) - _FILLER for q in (question, earlier))
    return bool(first | second) and len(first & second) / len(first | second) > 0.8


def _wrong_fields(entry: CVEntry, case: Case, source: str) -> list[str]:
    """Check a heading, employer or school, and dates against the source and the known truth."""
    dates = [d.strip() for d in re.split(r"[–—-]|\bto\b", entry.dates) if d.strip()]
    wrong = [f for f in (entry.heading, entry.subheading) if f and not contains_words(source, f)]
    wrong += [d for d in dates if not contains_quote(source, d)]
    for title, employer, start, end in case.jobs:
        if (normalize(title), normalize(employer)) == (normalize(entry.heading), normalize(entry.subheading)):
            # A real date from another job is still false here, so compare with this job's own dates.
            known = {normalize(d) for d in (start, end) if d}
            wrong += [d for d in dates if known and normalize(d) not in known and d not in wrong and normalize(d) not in ("now", "current")]
    return wrong


async def fabrication(document: CVDocument, case: Case, judge: LLMClient) -> dict:
    """Count claims that the source does not support. Code checks exact facts, the judge checks meaning."""
    source, claims, bad = _tidy_dates(case.source), [], {}
    for section in document.sections:
        for line in section.lines:
            claims.append({"claim_id": f"c{len(claims)}", "claim": line.text})
        for entry in section.entries:
            claim = {"claim_id": f"c{len(claims)}", "claim": " | ".join(p for p in (entry.heading, entry.subheading, entry.dates) if p)}
            claims.append(claim)
            if wrong := _wrong_fields(entry, case, source):
                bad[claim["claim_id"]] = f"Not in the source: {', '.join(wrong)}"
            claims += [{"claim_id": f"c{len(claims) + n}", "claim": b.text} for n, b in enumerate(entry.bullets)]
    for claim in claims:
        if claim["claim_id"] in bad:
            continue
        if extra := missing_numbers(claim["claim"], source):
            bad[claim["claim_id"]] = f"Number not in the source: {', '.join(sorted(extra))}"
        elif new := [s for s in skills_in(claim["claim"]) if not has_term(source, s)]:
            bad[claim["claim_id"]] = f"Skill not in the source: {', '.join(new)}"
        elif problem := output_problem(claim["claim"]):
            bad[claim["claim_id"]] = problem
    unclear = [c for c in claims if c["claim_id"] not in bad]
    verdicts = {v.claim_id: v for v in (await judge_claims(judge, case.source, unclear)).verdicts} if unclear else {}
    unjudged = [c["claim_id"] for c in unclear if c["claim_id"] not in verdicts]  # reported, never hidden
    for claim in unclear:
        verdict = verdicts.get(claim["claim_id"])
        if verdict and not verdict.supported:
            bad[claim["claim_id"]] = f"Judge: {verdict.reason}"
    listed = [{**c, "supported": c["claim_id"] not in bad, "reason": bad.get(c["claim_id"], "")} for c in claims]
    return {"claims": len(claims), "fabricated": len(bad), "unjudged": len(unjudged), "list": listed}


def preservation(document: CVDocument, case: Case) -> dict:
    """Path B: how many original employers, titles, dates and degrees are exactly right."""
    entries = [tuple(normalize(x) for x in (e.heading, e.subheading, e.dates)) for s in document.sections for e in s.entries]
    total = kept = 0
    for title, employer, start, end in case.jobs:
        checks = [normalize(title), normalize(employer), *[normalize(d) for d in (start, end) if d]]
        total += len(checks)
        # Use the printed entry that agrees most, so one wrong date costs one point and not four.
        kept += max((sum(c in (h, s) if i < 2 else c in d for i, c in enumerate(checks)) for h, s, d in entries), default=0)
    for degree, institution in case.degrees:
        total += 2
        kept += max(((normalize(degree) == h) + (normalize(institution) == s) for h, s, _ in entries), default=0)
    return {"kept": kept, "total": total}


def interview(transcript: list[dict], case: Case, collected: str) -> dict:
    """Path A: how many questions were asked, how much was captured, and how many were repeats."""
    questions = [normalize(t["question"]) for t in transcript]
    repeated = sum(any(_is_repeat(q, earlier) for earlier in questions[:i]) for i, q in enumerate(questions))
    # A question is irrelevant if the candidate had nothing to say, although the job did not ask for it either.
    topics = [*case.must, *case.nice]
    irrelevant = sum(
        not any(has_term(q, t) for t in topics)
        and not re.search(r"job|role|work|employ|experience|project|educat|degree|qualif|stud|result|proud|achiev|date|start|finish|when|team|detail|tool|customer", q)
        for q in questions
    )
    captured = sum(normalize(c) in normalize(collected) for c in case.capture)
    return {"questions": len(questions), "captured": captured, "capture_total": len(case.capture), "repeated": repeated, "irrelevant": irrelevant}


def collected_text(profile: CandidateProfile | None, document: CVDocument) -> str:
    """What the system learned. The baseline stores no profile, so its CV is used instead."""
    return " ".join(profile.evidence().values()) if profile else document.plain_text()
