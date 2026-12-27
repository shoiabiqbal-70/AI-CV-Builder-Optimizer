"""Adds the evaluation's request types to the fake model, so the whole script can be tested for free."""

import re

from app.llm.fake import FakeLLM
from app.text_match import has_term


class EvalFakeLLM(FakeLLM):
    """Good enough to prove that the script runs. Its numbers mean nothing."""

    def _CandidateAnswer(self, payload: dict) -> dict:
        """Answer with the first fact that shares a word with the question."""
        words = {w for w in re.findall(r"[A-Za-z+/]{3,}", payload["question"]) if w.lower() not in {"can", "you", "tell", "about", "your", "experience", "with"}}
        for number, line in enumerate(payload["facts"].splitlines(), 1):
            fact = line.split(". ", 1)[1]
            if any(has_term(fact, w) for w in words):
                return {"fact_numbers": [number], "answer": fact}
        return {"answer": "No, I don't have that."}

    def _VerdictList(self, payload: dict) -> dict:
        """The Fact-Checker sends evidence with each claim. The judge sends one source for all of them."""
        if "source" in payload:
            payload = {"claims": [{**c, "evidence": [payload["source"]]} for c in payload["claims"]]}
        return super()._VerdictList(payload)

    def _QualityScore(self, payload: dict) -> dict:
        """Always give the middle score."""
        return {"relevance": 3, "clarity": 3, "impact": 3, "professionalism": 3, "comment": "Fake score."}

    def _BaselineStep(self, payload: dict) -> dict:
        """Submit a simple CV at once, without asking anything."""
        found = self._Findings(payload)
        jobs = [{"title": e["title"], "employer": e["employer"], "dates": f"{e['start']} - {e['end']}", "bullets": []} for e in found["experiences"]]
        return {"action": "submit", "cv": {"skills": [f["text"] for f in found["facts"] if f["kind"] == "skill"], "experience": jobs}}
