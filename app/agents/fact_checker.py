"""Agent 5: checks every claim against the user's facts, independently of the Writer."""

import re
from collections.abc import Iterator

from app.agents.base import Agent
from app.guardrails import output_problem
from app.schemas import CandidateProfile, CVDraft, DraftLine, JobProfile, Verdict, VerdictList
from app.text_match import has_term, missing_numbers, normalize, shows_skill, skills_in

# Words that raise the user's level, and purposes that sound good. Both are fine only if the user said them.
_LEVEL = r"\b(proficien|expert|extensive|highly|advanced|seasoned|proven|in-depth|accomplished|master(?:y|ed))"
_PURPOSE = r"\bto (support|drive|inform|improve|enhance|optimi[sz]e|ensure|boost|increase|enable|facilitate|streamline|maximi[sz]e|strengthen)\b"


def overstated(claim: str, proof: str) -> str:
    """The first word that promises more than the facts say, or an empty string."""
    words, proof = normalize(claim), normalize(proof)
    return next((m[1] for pattern in (_LEVEL, _PURPOSE) for m in re.finditer(pattern, words) if not re.search(rf"\b{re.escape(m[1])}", proof)), "")


def claims_in(draft: CVDraft) -> Iterator[tuple[str, DraftLine, str]]:
    """Yield (claim id, line, job id) for every line of a draft."""
    for i, line in enumerate(draft.summary):
        yield f"summary.{i}", line, ""
    for i, line in enumerate(draft.skills):
        yield f"skill.{i}", line, ""
    for entry in draft.experiences:
        for i, line in enumerate(entry.bullets):
            yield f"{entry.experience_id}.{i}", line, entry.experience_id
    for i, line in enumerate(draft.projects):
        yield f"project.{i}", line, ""


class FactChecker(Agent):
    """Two checks: exact rules in code, then a model that judges the meaning."""

    name = "Fact-Checker"
    tier = "strong"  # a different and stronger model than the Writer's

    def check_with_code(self, claim_id: str, line: DraftLine, job_id: str, profile: CandidateProfile, job: JobProfile) -> str:
        """Return why code rejects a claim, or an empty string if it passes."""
        evidence = profile.evidence()
        if not line.fact_ids:
            return "It does not cite any fact."
        if unknown := [i for i in line.fact_ids if i not in evidence]:
            return f"It cites facts that do not exist: {', '.join(unknown)}."
        # A bullet must not borrow an achievement from another job.
        owners = {f.id: f.experience_id for f in profile.facts} | {e.id: e.id for e in profile.experiences}
        if job_id and any(owners.get(i) not in ("", None, job_id) for i in line.fact_ids):
            return "It uses a fact from a different job."
        if problem := output_problem(line.text):
            return problem
        proof = " ".join(evidence[i] for i in line.fact_ids)
        if extra := missing_numbers(line.text, proof):
            return f"This number is not in the facts: {', '.join(sorted(extra))}."
        synonyms = {s.name: s.synonyms for s in [*job.must_have, *job.nice_to_have]}
        if claim_id.startswith("skill."):
            return "" if shows_skill(proof, line.text, synonyms.get(line.text)) else "This skill is not in the facts."
        if word := overstated(line.text, proof):
            return f'"{word}" claims more than the facts say. State only what the facts say.'
        for skill in skills_in(line.text, list(synonyms)):
            if not has_term(proof, skill, synonyms.get(skill)):
                return f"{skill} is not in the cited facts."
        return ""

    async def check(self, draft: CVDraft, profile: CandidateProfile, job: JobProfile, attempt: int, approved: set[str] | None = None) -> list[Verdict]:
        """Return one verdict for every claim. Anything without a clear yes is rejected."""
        evidence, verdicts, for_model = profile.evidence(), [], []
        for claim_id, line, job_id in claims_in(draft):
            base = {"claim_id": claim_id, "text": line.text, "attempt": attempt}
            if reason := self.check_with_code(claim_id, line, job_id, profile, job):
                verdicts.append(Verdict(**base, supported=False, reason=reason, checked_by="code"))
            elif claim_id.startswith("skill."):
                verdicts.append(Verdict(**base, supported=True, reason="Found word for word in the facts.", checked_by="code"))
            elif line.text in (approved or set()):
                verdicts.append(Verdict(**base, supported=True, reason="Approved in an earlier round.", checked_by="agent"))
            else:
                for_model.append((base, [evidence[i] for i in line.fact_ids]))
        if for_model:
            # The model sees each claim beside its evidence. It never sees the job or the Writer's reasons.
            payload = {"claims": [{"claim_id": b["claim_id"], "claim": b["text"], "evidence": proof} for b, proof in for_model]}
            answers = {v.claim_id: v for v in (await self.ask("fact_checker", payload, VerdictList)).verdicts}
            for base, _ in for_model:
                answer = answers.get(base["claim_id"])
                supported = bool(answer and answer.supported)
                reason = answer.reason if answer else "The Fact-Checker gave no answer for this claim."
                verdicts.append(Verdict(**base, supported=supported, reason=reason, checked_by="agent"))
        return verdicts
