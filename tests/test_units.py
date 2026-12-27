"""Small pieces: matching, scoring, the AI client and tracing."""

import asyncio
import json

import httpx2 as httpx
import pytest

from app.config import Settings
from app.errors import ServiceUnavailable
from app.llm.client import HTTPLLMClient, build_messages
from app.observability.metrics import cost_per_cv, percentile
from app.observability.tracing import LangfuseExporter, start_trace, step
from app.schemas import CVDraft, Findings, JobProfile, Question, Skill
from app.scoring.ats import WEIGHTS, judge_match, score_cv
from app.text_match import has_term, missing_numbers, numbers_in, skills_in


@pytest.mark.parametrize(
    ("text", "term", "expected"),
    [
        ("JavaScript apps", "Java", False),
        ("C++ and C#", "C++", True),
        ("Wrote C code", "C++", False),
        ("K8s clusters", "Kubernetes", True),
        ("REST APIs.", "REST API", True),
        ("Postgres", "PostgreSQL", True),
    ],
)
def test_has_term(text, term, expected):
    assert has_term(text, term) is expected


def test_numbers():
    assert numbers_in("Led four people and 1,200 orders, up 3.5%") == {"4", "1200", "3.5"}
    assert numbers_in("Used S3 and K8s") == set()  # digits inside names are not claims
    assert not missing_numbers("20,000 users", "about 20k users")
    assert missing_numbers("5 years", "some years") == {"5"}
    assert "R" not in skills_in("our r and d team") and "R" in skills_in("Python and R")


JOB = JobProfile(must_have=[Skill(name="Python"), Skill(name="Docker"), Skill(name="SQL"), Skill(name="AWS")], nice_to_have=[Skill(name="Redis")])


def test_score_is_repeatable_and_adds_up():
    assert sum(WEIGHTS.values()) == 100
    text = "Summary\nPython and Docker developer " + "word " * 150 + "\nExperience\nSkills\nEducation"
    first, second = (score_cv(text, JOB, pages=1, has_contact=True, simple_layout=True) for _ in range(2))
    assert first == second
    assert first.must_have_coverage == 0.5 and first.missing == ["SQL", "AWS", "Redis"]
    # The job has no extra keywords, so those 10 points are left out: 52.5 of 90.
    assert first.score == round(100 * (22.5 + 0 + 15 + 10 + 5) / 90)
    worse = score_cv(text, JOB, pages=5, has_contact=True, simple_layout=False)
    assert worse.parts["length"] == worse.parts["formatting"] == 0 and worse.score < first.score


def test_weak_match_is_said_plainly():
    report = score_cv("Python", JOB, pages=1, has_contact=False, simple_layout=True)
    match = judge_match(JOB, report)
    assert match.level == "weak" and "only 1 of 4" in match.message and match.missing_must_haves == ["Docker", "SQL", "AWS"]
    assert judge_match(JobProfile(), report).level == "unknown"  # a job post without clear requirements


def reply(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 100}})


def call_model(responses: list, monkeypatch) -> tuple:
    """Run the real client against scripted responses. Returns the result, the requests and the usage."""
    requests = []

    async def no_wait(_):
        return None

    monkeypatch.setattr("app.llm.client.asyncio.sleep", no_wait)

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        item = responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    async def run():
        client = HTTPLLMClient(Settings(llm_api_key="test-key"), transport=httpx.MockTransport(handler))
        async with start_trace("s", "build") as trace, step("Writer"):
            result = await client.complete("Rules", {"answer": "hi"}, Question, "fast")
        return result, trace.steps[0]

    result, used = asyncio.run(run())
    return result, requests, used


def test_client_retries_then_succeeds_and_counts_cost(monkeypatch):
    responses = [httpx.ConnectTimeout("slow"), httpx.Response(429), reply('```json\n{"question": "Which tool?"}\n```')]
    result, requests, used = call_model(responses, monkeypatch)
    assert result.question == "Which tool?" and len(requests) == 3
    assert requests[0]["model"] == "deepseek-flash" and requests[0]["response_format"] == {"type": "json_object"}
    assert used.input_tokens == 1000 and used.cost == pytest.approx((1000 * 0.30 + 100 * 1.20) / 1_000_000)


def test_overloaded_strong_model_falls_back_to_the_fast_one(monkeypatch):
    async def no_wait(_):
        return None

    monkeypatch.setattr("app.llm.client.asyncio.sleep", no_wait)

    def ask(status: int, **options) -> list[str]:
        used = []

        def handler(request):
            used.append(json.loads(request.content)["model"])
            return httpx.Response(status) if used[-1] == "deepseek-v4-pro" else reply('{"question": "Checked?"}')

        client = HTTPLLMClient(Settings(llm_api_key="test-key", **options), transport=httpx.MockTransport(handler))

        async def twice():
            for _ in range(2):
                await client.complete("Rules", {"answer": "hi"}, Question, "strong")

        try:
            asyncio.run(twice())
        except ServiceUnavailable:
            used.append("failed")
        return used

    assert ask(503) == ["deepseek-v4-pro", "deepseek-v4-pro", "deepseek-flash", "deepseek-flash"]  # the second step does not wait again
    assert ask(401) == ["deepseek-v4-pro", "failed"]  # a wrong key is reported, not hidden
    assert ask(503, llm_fallback=False) == ["deepseek-v4-pro"] * 3 + ["failed"]  # the evaluation never mixes models


def test_client_waits_as_long_as_the_provider_asks(monkeypatch):
    waits = []

    async def note(seconds):
        waits.append(seconds)

    def ask(*replies, **options):
        left = list(replies)
        client = HTTPLLMClient(Settings(llm_api_key="test-key", **options), transport=httpx.MockTransport(lambda _: left.pop(0)))
        return asyncio.run(client.complete("Rules", {"answer": "hi"}, Question, "fast"))

    monkeypatch.setattr("app.llm.client.asyncio.sleep", note)
    good = reply('{"question": "Ok?"}')
    slow_down = httpx.Response(429, text='[{"error": {"details": [{"retryDelay": "41.5s"}]}}]')
    ask(slow_down, good, llm_max_wait_seconds=65)
    ask(httpx.Response(429, headers={"retry-after": "30"}), good)
    assert waits == [41.5, 8.0]  # the app itself never waits longer than its limit
    with pytest.raises(ServiceUnavailable, match="daily limit"):
        ask(httpx.Response(429, text='{"retryDelay": "46271s"}'))  # stops at once
    assert len(waits) == 2


def test_client_asks_the_model_to_fix_invalid_json(monkeypatch):
    result, requests, _ = call_model([reply('{"wrong": 1}'), reply('{"question": "Fixed?"}')], monkeypatch)
    assert result.question == "Fixed?" and "was invalid" in requests[1]["messages"][-1]["content"]


@pytest.mark.parametrize("responses", [[httpx.Response(500)] * 3, [reply("no"), reply("still no")], [httpx.Response(401)]])
def test_client_gives_up_with_503(responses, monkeypatch):
    with pytest.raises(ServiceUnavailable):
        call_model(list(responses), monkeypatch)


def test_small_slips_in_model_output_are_forgiven():
    found = Findings.model_validate({"facts": [{"kind": "tool", "text": "Docker", "employer": None}], "education": None})
    assert found.facts[0].kind == "other" and found.facts[0].employer == "" and found.education == []
    assert JobProfile.model_validate({"must_have": ["Python", {"name": "SQL", "synonyms": None}]}).must_have[0].name == "Python"
    assert CVDraft.model_validate({"section_order": ["skills", "hobbies"]}).section_order == ["skills"]


def test_user_text_stays_out_of_the_system_message():
    system, user = build_messages("Rules", {"cv": "my text"}, Question)
    assert "my text" not in system["content"] and "<cv>\nmy text\n</cv>" in user["content"]


def test_langfuse_payload_holds_numbers_only():
    async def run():
        async with start_trace("session-1", "build") as trace:
            with pytest.raises(ValueError):
                async with step("CV Parser"):
                    raise ValueError("private CV text")
            async with step("Writer") as s:
                s.model = "deepseek-flash"
        return trace

    trace = asyncio.run(run())
    payload = json.dumps(LangfuseExporter.build_payload(trace))
    assert "private CV text" not in payload and "ValueError" in payload
    assert "langfuse.observation.usage_details" in payload
    assert not LangfuseExporter(Settings()).enabled  # off until the keys are set


def test_percentile():
    assert percentile([10, 20, 30, 40, 100], 0.5) == 30 and percentile([10, 20, 30, 40, 100], 0.95) == 100 and percentile([], 0.5) == 0


def test_words_for_still_working_there_become_present():
    from app.agents.evidence import clean_date

    said = "I started in January 2021, and I still work there."
    assert clean_date("still work there", said) == clean_date("now", said) == "Present"
    assert clean_date("January 2021", said) == "January 2021"
    assert clean_date("currently employed", "I left in 2020.") == ""  # the user never said it
    assert has_term("I ran two A/B tests on product pages", "A/B Testing")


def test_a_subject_alone_is_not_a_degree():
    from app.agents.evidence import add_findings
    from app.schemas import CandidateProfile, Findings

    said = "I studied statistics at university. I hold a BSc in Economics. I took Fine Art at Leeds College."
    found = [{"degree": "statistics", "institution": "university"}, {"degree": "BSc in Economics"}, {"degree": "Fine Art", "institution": "Leeds College"}]
    profile = CandidateProfile()
    result = add_findings(profile, Findings(education=found), source_type="interview", location="Answer 1", text=said)
    assert [d.degree for d in profile.education] == ["BSc in Economics", "Fine Art"] and result.dropped == ["statistics"]


def test_cost_per_cv_counts_only_finished_cvs():
    def row(session, agent, cost, error=""):
        return (session, "build", agent, 100, 10, 10, cost, error)

    rows = [
        *(row("a", agent, 0.002) for agent in ("Job Analyst", "Writer", "Fact-Checker")),
        row("a", "Cover Letter Writer", 0.5),  # an extra, not part of the CV
        *(row("b", agent, 0.004) for agent in ("Job Analyst", "Writer", "Fact-Checker")),
        row("c", "Job Analyst", 0.9),  # stopped during the interview
        row("d", "Fact-Checker", 0.9, "ServiceUnavailable"),  # failed before the CV was finished
        row(None, "Fact-Checker", 0.9),  # saved by an older version, without a session
    ]
    assert cost_per_cv(rows) == (2, 0.009)
    assert cost_per_cv([]) == (0, None)


def test_mixed_date_styles_become_one_style():
    from app.rendering.document import one_date_style

    assert one_date_style(["March 2021", "Present", "01/2019", "Sept 2018", "2016"]) == {
        "March 2021": "Mar 2021",
        "Present": "Present",
        "01/2019": "Jan 2019",
        "Sept 2018": "Sep 2018",
        "2016": "2016",  # no month was given, so none is added
    }
    for same in (["March 2021", "May 2020", "June 2019"], ["Mar 2021", "May 2020", "Jun 2019"], ["01/2019", "12/2020"], ["2019", ""], ["Summer 2019", "Marathon 2021", "March 2020"]):
        assert one_date_style(same) == {d: d for d in same}  # one style already, so nothing is touched


def test_a_job_bullet_is_not_repeated_under_projects():
    from app.rendering.document import build_document
    from app.schemas import CandidateProfile, CVDraft

    profile = CandidateProfile(experiences=[{"id": "E1", "employer": "Cobalt", "title": "Developer", "start": "March 2021", "end": "01/2023", "source": {"type": "cv", "location": "Experience"}}])
    lines = [{"text": "Used FastAPI for a service.", "fact_ids": ["F1"]}]
    draft = CVDraft(experiences=[{"experience_id": "E1", "bullets": lines}], projects=[*lines, {"text": "Built a chess app", "fact_ids": ["F2"]}])
    document = build_document(draft, profile, set())
    assert [line.text for s in document.sections if s.name == "projects" for line in s.lines] == ["Built a chess app"]
    assert [e.dates for s in document.sections for e in s.entries] == ["Mar 2021 – Jan 2023"]
