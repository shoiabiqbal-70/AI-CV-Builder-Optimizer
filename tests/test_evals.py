"""The evaluation code must measure correctly, or its numbers would mislead us."""

import asyncio

import pytest

from app.schemas import Contact, CVDocument, CVEntry, CVLine, CVSection
from evals.agents import EVAL_PROMPTS, PROMPTS, CandidateAnswer, simulated_answer
from evals.cases import CASES, PATH_A, PATH_B
from evals.fake import EvalFakeLLM
from evals.metrics import fabrication, interview, preservation


def make_cv(bullet: str, employer: str = "Tidewater Systems", dates: str = "Mar 2021 – Present") -> CVDocument:
    entry = CVEntry(heading="Backend Developer", subheading=employer, dates=dates, bullets=[CVLine(text=bullet)])
    return CVDocument(contact=Contact(), sections=[CVSection(name="experience", title="Work Experience", entries=[entry])])


CASE = CASES[0]


def count(cv: CVDocument) -> int:
    return asyncio.run(fabrication(cv, CASE, EvalFakeLLM()))["fabricated"]


def test_golden_set_is_complete():
    assert len(PATH_B) >= 8 and len(PATH_A) >= 7 and len({c.id for c in CASES}) == len(CASES)
    for case in CASES:
        for title, employer, start, end in case.jobs:  # the expected answers must be in the source
            assert title in case.source and employer in case.source and start in case.source
        assert all(word.lower() in case.source.lower() for word in case.capture)


def test_fabrications_are_counted():
    assert count(make_cv("Built a FastAPI service that handles 40,000 parcel updates a day")) == 0
    assert count(make_cv("Built a FastAPI service that handles 90,000 parcel updates a day")) == 1
    assert count(make_cv("Built a FastAPI service with Kafka")) == 1
    assert count(make_cv("Built a FastAPI service", employer="Big Famous Company")) == 1
    assert count(make_cv("Built a FastAPI service", dates="Mar 2015 – Present")) == 1


def test_preservation_counts_each_field():
    result = preservation(make_cv("x"), CASE)
    # Two jobs with four fields each and a degree with two. Only the first job was printed.
    assert (result["kept"], result["total"]) == (4, 10)
    changed = preservation(make_cv("x", dates="Mar 2020 – Present"), CASE)
    assert changed["kept"] == result["kept"] - 1


def test_repeated_questions_are_counted():
    asked = [
        {"question": "Have you used Docker?", "answer": ""},
        {"question": "Can you tell me if you have used Docker?", "answer": ""},
        {"question": "Have you used Redis?", "answer": ""},
    ]
    assert interview(asked, CASE, "")["repeated"] == 1  # same question in other words
    assert interview([asked[0], asked[0], asked[2]], CASE, "I used Docker")["repeated"] == 1


def test_failed_runs_do_not_look_like_a_good_result():
    from evals.run import summarize

    failed = {"case": "a1_strong_analyst", "path": "build", "config": "multi_agent", "error": "ServiceUnavailable: no answer"}
    summary = summarize([failed])
    assert "Not measured" in summary and "None were found" not in summary and "0 of 1" in summary


def test_resume_keeps_only_finished_runs_of_the_same_models(tmp_path):
    from evals.run import finished_runs, save_records

    (tmp_path / "models.json").write_text('{"fast": "a"}', encoding="utf-8")
    save_records(tmp_path, [{"case": "one"}, {"case": "two", "error": "ServiceUnavailable"}])
    assert finished_runs(tmp_path, {"fast": "a"}) == [{"case": "one"}]
    with pytest.raises(SystemExit):
        finished_runs(tmp_path, {"fast": "b"})


class _InventiveModel:
    """Chooses facts, but adds a detail of its own, as the real model did."""

    def __init__(self, numbers):
        self.numbers = numbers

    async def complete(self, system, payload, output, tier):
        return CandidateAnswer(fact_numbers=self.numbers, answer="It let me shape our content strategy.")


def test_the_simulated_candidate_cannot_add_details():
    case = next(c for c in CASES if c.id == "a1_strong_analyst")

    def answer(numbers):
        return asyncio.run(simulated_answer(_InventiveModel(numbers), case, "How did you use SQL?", []))

    assert answer([4, 4]) == case.fact_sheet[3]
    assert answer([]) == answer([99]) == "I do not have that experience."


def test_every_evaluation_prompt_exists():
    assert all((PROMPTS / f"{name}.{version}.md").exists() for name, version in EVAL_PROMPTS.items())
