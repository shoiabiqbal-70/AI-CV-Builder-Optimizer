"""A rule-based stand-in for the AI model. Free, offline, and the same every time.

Used by the tests and for trying the screens without an API key (LLM_PROVIDER=fake). It is not
clever, and results made with it say nothing about the quality of the real system.
"""

import re

from pydantic import BaseModel

from app.text_match import has_term, normalize, skills_in

_DATE = r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? )?(?:19|20)\d{2}"
_RANGE = re.compile(rf"({_DATE})\s*(?:-|–|—|to|until|till)\s*({_DATE}|present|now|today|current)", re.IGNORECASE)
_HEADINGS = {
    "summary": "summary",
    "profile": "summary",
    "skills": "skills",
    "experience": "experience",
    "work experience": "experience",
    "education": "education",
    "projects": "projects",
    "certifications": "certifications",
    "certificates": "certifications",
    "languages": "languages",
    "awards": "awards",
    "conferences": "conferences",
    "interests": "interests",
}


class FakeLLM:
    """Answers each request type with simple rules instead of a model."""

    def __init__(self, plant_fabrication: bool = False) -> None:
        """Set plant_fabrication to test that the Fact-Checker finds a lie."""
        self.plant_fabrication = plant_fabrication  # adds one false bullet to the first draft
        self.calls: list[str] = []  # lets tests check which agents ran

    async def complete(self, system: str, payload: dict, output: type[BaseModel], tier: str) -> BaseModel:
        """Pick the rule that matches the requested output type."""
        self.calls.append(output.__name__)
        return output.model_validate(getattr(self, f"_{output.__name__}")(payload))

    # ------------------------------------------------------------ Job Analyst

    def _JobProfile(self, payload: dict) -> dict:
        """Find known skills before and after the words "nice to have"."""
        text = payload["job_description"]
        lower = text.lower()
        split = min((i for i in (lower.find(w) for w in ("nice to have", "nice-to-have", "preferred", "bonus")) if i >= 0), default=len(text))
        must = skills_in(text[:split])
        lines = [line.strip(" -•*") for line in text.splitlines() if line.strip()]
        return {
            "title": lines[0][:80],
            "seniority": next((w for w in ("senior", "junior", "lead", "graduate") if w in lower), ""),
            "must_have": [{"name": s} for s in must],
            "nice_to_have": [{"name": s} for s in skills_in(text[split:]) if s not in must],
            "responsibilities": [line for line in lines if line.lower().startswith(("build", "design", "work", "own", "analy"))][:5],
            "keywords": [w for w in ("team", "testing", "stakeholders", "deployment", "documentation") if w in lower],
        }

    # ------------------------------------------------------------ CV Parser

    def _Findings(self, payload: dict) -> dict:
        """Read a CV written as "Title | Employer | Dates" lines under standard headings."""
        found: dict[str, list] = {"experiences": [], "education": [], "certifications": [], "facts": []}
        section, employer = "", ""
        for raw in payload["cv"].splitlines():
            line = raw.strip().lstrip("-•* ").strip()
            key = _HEADINGS.get(line.lower().rstrip(":"))
            if key:
                section, employer = key, ""
                continue
            if not line or line.startswith("["):
                continue
            base = {"quote": line, "section": section.title()}
            parts = [p.strip() for p in line.split(" | ")]
            dates = _RANGE.search(line)
            if section == "experience" and len(parts) >= 2 and not raw.strip().startswith(("-", "•")):
                employer = parts[1]  # the format is "Title | Employer | Dates"
                found["experiences"].append({"title": parts[0], "employer": employer, "start": dates[1] if dates else "", "end": dates[2] if dates else "", **base})
            elif section == "education" and len(parts) >= 2:
                found["education"].append({"degree": parts[0], "institution": parts[1], "start": dates[1] if dates else "", "end": dates[2] if dates else "", **base})
            elif section == "certifications":
                found["certifications"].append({"name": parts[0], "issuer": parts[1] if len(parts) > 1 else "", **base})
            elif section == "skills":
                found["facts"] += [{"kind": "skill", "text": s.strip(), "quote": s.strip(), "section": "Skills"} for s in re.split(r"[,;]", line) if s.strip()]
            elif section in ("experience", "projects", "awards", "conferences", "interests"):
                found["facts"].append({"kind": "project" if section == "projects" else "responsibility", "text": line, "employer": employer, **base})
        return found

    # ------------------------------------------------------------ Interviewer

    def _GapAnalysis(self, payload: dict) -> dict:
        """Call every unclear requirement missing and worth asking about."""
        return {"items": [{**r, "status": "missing", "worth_asking": True} for r in payload["requirements"]]}

    def _Question(self, payload: dict) -> dict:
        """Fill in a fixed sentence for each way of asking."""
        topic = payload["topic"]
        return {
            "question": {
                "new": f"Can you tell me about your experience with {topic}?" if not topic.startswith(("your", "any", "a ")) else f"Please tell me about {topic}.",
                "follow_up": f"Could you give one detail about {topic}, such as what you built, when, or the result?",
                "transferable": f"No problem. Have you done anything related to {topic}?",
            }[payload["mode"]]
        }

    def _AnswerFindings(self, payload: dict) -> dict:
        """Find a job, a degree or skills in an answer with patterns."""
        answer, question = payload["answer"], payload["question"]
        lower = answer.lower()
        if any(p in lower for p in ("rather not", "prefer not", "no comment")):
            return {"quality": "refused"}
        if any(p in lower for p in ("weather", "joke", "football")):
            return {"quality": "off_topic"}
        found: dict[str, list] = {"experiences": [], "education": [], "facts": []}
        dates = _RANGE.search(answer)
        job = re.search(r"(?:worked as|work as|was|am|as) (?:an? )?([A-Za-z ]+?) at ([A-Z][\w&. ]*?)(?=,| from| since|\.|$)", answer)
        degree = re.search(r"((?:BSc|BE|BA|MSc|MA|Bachelor|Master|Diploma)[\w ]*?)(?:,| from| at) ([A-Z][\w ]+?)(?=,| from| in \d|\.|$)", answer)
        when = {"start": dates[1] if dates else "", "end": dates[2] if dates else ""}
        if job:
            found["experiences"].append({"title": job[1].strip(), "employer": job[2].strip(), "quote": job[0], **when})
        elif degree:
            found["education"].append({"degree": degree[1].strip(), "institution": degree[2].strip(), "quote": degree[0], **when})
        elif dates and "start and finish" in question:
            found["experiences"].append({"quote": dates[0], **when})
        else:
            for sentence in [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]:
                found["facts"].append(
                    {"kind": "responsibility", "text": sentence, "quote": sentence, "employer": (payload["known_jobs"] or [{"employer": ""}])[0]["employer"]}
                )
            for skill in skills_in(answer if len(answer.split()) > 2 else f"{question} {answer}"):
                quote = skill if skill.lower() in lower else answer
                found["facts"].append({"kind": "skill", "text": skill, "quote": quote})
        return {"quality": "vague" if len(answer.split()) < 4 else "clear", **found}

    # ------------------------------------------------------------ Writer

    def _CVDraft(self, payload: dict) -> dict:
        """Copy the facts into a CV, with the skills the job wants first."""
        profile, job = payload["profile"], payload["job"]
        wanted = [s["name"] for s in job["must_have"] + job["nice_to_have"]]
        facts = profile["facts"]
        skills = [f for f in facts if f["kind"] == "skill"]
        skills.sort(key=lambda f: not any(has_term(f["text"], w) for w in wanted))  # wanted skills first
        entries = []
        for number, e in enumerate(profile["experiences"]):
            own = [f for f in facts if f["experience_id"] == e["id"] and f["kind"] != "skill"]
            bullets = [{"text": f["text"], "fact_ids": [f["id"]], "reason": "Relevant to this job."} for f in own[:5]]
            if self.plant_fabrication and number == 0 and "rejected_claims" not in payload and own:
                bullets.append({"text": "Cut cloud costs by 45% with Kubernetes", "fact_ids": [own[0]["id"]], "reason": "Planted for the demo."})
            entries.append({"experience_id": e["id"], "bullets": bullets})
        summary = []
        if profile["experiences"]:
            e = profile["experiences"][0]
            summary.append({"text": f"{e['title']} with experience at {e['employer']}.", "fact_ids": [e["id"]], "reason": "Opens with the latest role."})
        return {
            "summary": summary,
            "skills": [{"text": f["text"], "fact_ids": [f["id"]]} for f in skills],
            "experiences": entries,
            "projects": [{"text": f["text"], "fact_ids": [f["id"]]} for f in facts if not f["experience_id"] and f["kind"] != "skill"],
        }

    def _CoverLetterDraft(self, payload: dict) -> dict:
        """Put three facts between an opening and a closing sentence."""
        facts = [f for f in payload["profile"]["facts"] if f["kind"] != "skill"][:3]
        body = [{"text": f"In my work, this is an example of what I did: {f['text']}", "fact_ids": [f["id"]]} for f in facts]
        return {"lines": [{"text": f"I am applying for the {payload['job']['title']} role."}, *body, {"text": "Thank you for your time."}]}

    def _InterviewPrepDraft(self, payload: dict) -> dict:
        """Ask one question about each of four facts and two missing skills."""
        facts = [f for f in payload["profile"]["facts"] if f["kind"] != "skill"][:4]
        questions = [{"question": "Tell me about a piece of work you are proud of.", "kind": "behavioural", "why": "They want a concrete example.", "tip": "Name the result first.", "points": [{"text": f["text"], "fact_ids": [f["id"]]}]} for f in facts]
        gaps = [{"question": f"What is your experience with {m}?", "kind": "gap", "why": "The job asks for it.", "tip": "Be honest and name a related strength."} for m in payload["missing"][:2]]
        return {"questions": questions + gaps}

    def _OutreachDraft(self, payload: dict) -> dict:
        """Build the three texts from the first skills and facts."""
        facts = payload["profile"]["facts"]
        skills = [f for f in facts if f["kind"] == "skill"][:3]
        work = [{"text": f["text"], "fact_ids": [f["id"]]} for f in facts if f["kind"] != "skill"][:3]
        return {
            "headline": {"text": ", ".join(f["text"] for f in skills), "fact_ids": [f["id"] for f in skills]},
            "about": work,
            "message": [{"text": f"I am applying for the {payload['job']['title']} role."}, *work[:2], {"text": "Thank you for your time."}],
        }

    # ------------------------------------------------------------ Fact-Checker

    def _VerdictList(self, payload: dict) -> dict:
        """Support a claim when enough of its words appear in its evidence."""
        verdicts = []
        for claim in payload["claims"]:
            words = set(re.findall(r"[a-z]{4,}", normalize(claim["claim"])))
            proof = set(re.findall(r"[a-z]{4,}", normalize(" ".join(claim["evidence"]))))
            supported = not words or len(words & proof) / len(words) >= 0.4
            verdicts.append({"claim_id": claim["claim_id"], "supported": supported, "reason": "Supported" if supported else "The evidence does not say this."})
        return {"verdicts": verdicts}
