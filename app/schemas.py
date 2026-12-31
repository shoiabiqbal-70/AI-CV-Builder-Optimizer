"""Pydantic models: what agents exchange, what the graph stores, and what the API returns."""

from typing import Any, Literal, get_args

from pydantic import BaseModel, Field, field_validator, model_validator

FactKind = Literal["skill", "achievement", "responsibility", "project", "language", "other"]


class AgentOutput(BaseModel):
    """Base for everything a model returns. It forgives harmless slips, so they do not cost a retry."""

    @model_validator(mode="before")
    @classmethod
    def drop_nulls(cls, data: Any) -> Any:
        """Models often send null for "nothing". Leaving the key out lets the default apply."""
        return {k: v for k, v in data.items() if v is not None} if isinstance(data, dict) else data


# ---------------------------------------------------------------- job description


class Skill(AgentOutput):
    """One requirement. Synonyms let "K8s" in a CV match "Kubernetes" in a job post."""

    name: str
    synonyms: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def accept_plain_text(cls, data: Any) -> Any:
        """Accept "Python" as well as {"name": "Python"}."""
        return {"name": data} if isinstance(data, str) else data


class JobProfile(AgentOutput):
    """Output of the Job Analyst."""

    is_job_description: bool = True
    title: str = ""
    seniority: str = ""
    must_have: list[Skill] = Field(default_factory=list)
    nice_to_have: list[Skill] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------- candidate facts


class Source(BaseModel):
    """Where a fact came from. This is what makes every CV line traceable."""

    type: Literal["cv", "interview", "user_edit"]
    location: str  # a CV section, "Answer 3", or "Profile review"
    quote: str = ""  # the user's exact words


class Experience(BaseModel):
    """A job. Code copies these fields into the CV; no agent ever rewrites them."""

    id: str = ""
    employer: str
    title: str
    start: str = ""
    end: str = ""
    source: Source


class Education(BaseModel):
    """A degree or course of study. Copied by code, like a job."""

    id: str = ""
    institution: str
    degree: str
    start: str = ""
    end: str = ""
    source: Source


class Certification(BaseModel):
    """A certificate. Copied by code, like a job."""

    id: str = ""
    name: str
    issuer: str = ""
    date: str = ""
    source: Source


# Sections that code prints exactly as the user wrote them. No agent rewrites them.
ExtraKind = Literal["soft_skills", "courses", "awards", "conferences", "publications", "memberships", "volunteering", "interests", "references"]


class Extra(BaseModel):
    """One award, conference, publication, soft skill or similar. Copied by code, like a certificate."""

    id: str = ""
    kind: ExtraKind
    title: str = Field(default="", max_length=300)
    organisation: str = Field(default="", max_length=200)
    date: str = Field(default="", max_length=60)
    detail: str = Field(default="", max_length=600)
    source: Source


class PersonalDetail(BaseModel):
    """One personal detail, such as a driving licence. It is printed only because the user added it."""

    label: str = Field(default="", max_length=60)
    value: str = Field(default="", max_length=200)


class Fact(BaseModel):
    """One thing the user told us, tied to a job when we know which one."""

    id: str = ""
    kind: FactKind = "other"
    text: str
    experience_id: str = ""
    source: Source


class Contact(BaseModel):
    """Contact details. These are never sent to an AI model."""

    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    links: list[str] = Field(default_factory=list)
    # Printed only if the user types something here, which is how they "explicitly ask" for
    # personal details such as nationality or date of birth to appear.
    personal_details: str = ""
    personal: list[PersonalDetail] = Field(default_factory=list, max_length=20)


LanguageLevel = Literal["Native", "C2", "C1", "B2", "B1", "A2", "A1"]


class Language(BaseModel):
    """A spoken language with its level on the European scale (CEFR). The user enters it; no agent touches it."""

    name: str = Field(max_length=60)
    level: LanguageLevel = "B1"


class CandidateProfile(BaseModel):
    """Everything we know about the user."""

    contact: Contact = Field(default_factory=Contact)
    experiences: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)
    facts: list[Fact] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list, max_length=20)
    extras: list[Extra] = Field(default_factory=list, max_length=100)
    hidden_sections: list[str] = Field(default_factory=list, max_length=30)  # sections the user turned off
    confirmed_gaps: list[str] = Field(default_factory=list)  # "I don't have it" answers

    def assign_ids(self) -> None:
        """Give every item without an id the next free one: E1, D1, C1, F1, X1..."""
        groups = {"E": self.experiences, "D": self.education, "C": self.certifications, "F": self.facts, "X": self.extras}
        for prefix, items in groups.items():
            used = [int(i.id[1:]) for i in items if i.id[1:].isdigit()]
            next_number = max(used, default=0) + 1
            for item in items:
                if not item.id:
                    item.id = f"{prefix}{next_number}"
                    next_number += 1

    def evidence(self) -> dict[str, str]:
        """Map each id to all the words that support it. The Fact-Checker reads only this."""
        found: dict[str, str] = {}
        for e in self.experiences:
            found[e.id] = f"{e.title} at {e.employer}, {e.start} to {e.end}. {e.source.quote}"
        for d in self.education:
            found[d.id] = f"{d.degree}, {d.institution}, {d.start} {d.end}. {d.source.quote}"
        for c in self.certifications:
            found[c.id] = f"{c.name}, {c.issuer}, {c.date}. {c.source.quote}"
        for f in self.facts:
            found[f.id] = f"{f.text} {f.source.quote}"
        return found

    def for_agents(self) -> dict:
        """The profile without contact details, safe to send to an AI provider.

        Extras stay out too: a Writer that sees "talk on slow queries" may claim database work the user never did.
        """
        return self.model_dump(exclude={"contact", "languages", "extras", "hidden_sections"})


# ---------------------------------------------------------------- raw agent outputs


class FoundExperience(AgentOutput):
    """A job as an agent reads it, before code has checked it against the text."""

    employer: str = ""
    title: str = ""
    start: str = ""
    end: str = ""
    quote: str = ""
    section: str = ""


class FoundEducation(AgentOutput):
    """A degree as an agent reads it."""

    institution: str = ""
    degree: str = ""
    start: str = ""
    end: str = ""
    quote: str = ""
    section: str = ""


class FoundCertification(AgentOutput):
    """A certificate as an agent reads it."""

    name: str = ""
    issuer: str = ""
    date: str = ""
    quote: str = ""
    section: str = ""


class FoundFact(AgentOutput):
    """A fact as an agent reads it. The employer links it to a job."""

    kind: FactKind = "other"
    text: str = ""
    employer: str = ""
    title: str = ""  # the job title, needed when someone held two jobs at one employer
    quote: str = ""
    section: str = ""

    @field_validator("kind", mode="before")
    @classmethod
    def unknown_kind_is_other(cls, kind: Any) -> str:
        """A new label such as "tool" should not lose the whole CV."""
        return kind if kind in get_args(FactKind) else "other"


class Findings(AgentOutput):
    """Output of the CV Parser, and the base of the Interviewer's extraction."""

    experiences: list[FoundExperience] = Field(default_factory=list)
    education: list[FoundEducation] = Field(default_factory=list)
    certifications: list[FoundCertification] = Field(default_factory=list)
    facts: list[FoundFact] = Field(default_factory=list)


class AnswerFindings(Findings):
    """Output of the Interviewer after reading one answer."""

    quality: Literal["clear", "vague", "no_experience", "refused", "off_topic"] = "clear"


class Question(AgentOutput):
    """Output of the Interviewer when it words the next question."""

    question: str


class GapItem(AgentOutput):
    """One requirement compared with the candidate's facts."""

    requirement: str
    importance: Literal["must_have", "nice_to_have"] = "must_have"
    status: Literal["matched", "transferable", "missing"] = "missing"
    evidence_ids: list[str] = Field(default_factory=list)
    note: str = ""
    worth_asking: bool = True  # False when the user is unlikely to have it


class GapAnalysis(AgentOutput):
    """Output of the gap analysis."""

    items: list[GapItem] = Field(default_factory=list)


class DraftLine(AgentOutput):
    """One sentence or bullet, with the facts it is based on and why it was written this way."""

    text: str
    fact_ids: list[str] = Field(default_factory=list)
    reason: str = ""


class DraftExperience(AgentOutput):
    """Bullets for one job. The job itself is named only by id."""

    experience_id: str
    bullets: list[DraftLine] = Field(default_factory=list)


SectionName = Literal["summary", "skills", "experience", "projects", "education", "certifications", "languages"]
DEFAULT_ORDER: list[SectionName] = ["summary", "skills", "experience", "projects", "education", "certifications", "languages"]


# Every section a CV can have, in the usual order. The Writer orders only the ones above.
SECTION_TITLES: dict[str, str] = {
    "summary": "Professional Summary",
    "skills": "Skills",
    "soft_skills": "Soft Skills",
    "experience": "Work Experience",
    "projects": "Projects",
    "education": "Education",
    "certifications": "Certifications",
    "courses": "Courses and Training",
    "awards": "Awards",
    "publications": "Publications",
    "conferences": "Conferences",
    "memberships": "Memberships",
    "volunteering": "Volunteering",
    "languages": "Languages",
    "interests": "Interests",
    "references": "References",
}
INLINE_SECTIONS = ("skills", "soft_skills", "languages", "interests")  # printed as one line: "Python, SQL, Git"


class CVDraft(AgentOutput):
    """Output of the Writer. It holds no employer, title, date or degree, only ids."""

    summary: list[DraftLine] = Field(default_factory=list)
    skills: list[DraftLine] = Field(default_factory=list)
    experiences: list[DraftExperience] = Field(default_factory=list)
    projects: list[DraftLine] = Field(default_factory=list)
    section_order: list[SectionName] = Field(default_factory=lambda: list(DEFAULT_ORDER))

    @field_validator("section_order", mode="before")
    @classmethod
    def known_sections_only(cls, names: Any) -> Any:
        """Ignore section names that the template does not have."""
        return [n for n in names if n in DEFAULT_ORDER] if isinstance(names, list) else names


class Verdict(AgentOutput):
    """One Fact-Checker decision."""

    claim_id: str
    text: str = ""
    supported: bool
    reason: str = ""
    checked_by: Literal["code", "agent"] = "agent"
    attempt: int = 1


class VerdictList(AgentOutput):
    """Output of the Fact-Checker model call."""

    verdicts: list[Verdict] = Field(default_factory=list)


class CoverLetterDraft(AgentOutput):
    """Output of the optional Cover Letter agent, with facts cited like a CV."""

    lines: list[DraftLine] = Field(default_factory=list)


class PrepDraft(AgentOutput):
    """One likely interview question, as the Interview Coach writes it."""

    question: str
    kind: Literal["technical", "behavioural", "motivation", "gap"] = "technical"
    why: str = ""
    points: list[DraftLine] = Field(default_factory=list)
    tip: str = ""

    @field_validator("kind", mode="before")
    @classmethod
    def unknown_kind_is_technical(cls, kind: Any) -> str:
        """A new label should not lose the question."""
        return kind if kind in ("technical", "behavioural", "motivation", "gap") else "technical"


class InterviewPrepDraft(AgentOutput):
    """Output of the Interview Coach."""

    questions: list[PrepDraft] = Field(default_factory=list)


class OutreachDraft(AgentOutput):
    """Output of the Outreach Writer, with facts cited like a CV."""

    headline: DraftLine = Field(default_factory=lambda: DraftLine(text=""))
    about: list[DraftLine] = Field(default_factory=list)
    message: list[DraftLine] = Field(default_factory=list)


# ---------------------------------------------------------------- finished CV and reports


class CVLine(BaseModel):
    """A checked line in the finished CV, still linked to its facts."""

    text: str
    fact_ids: list[str] = Field(default_factory=list)
    edited: bool = False  # the user changed it, so the Fact-Checker has not seen this wording
    warning: str = ""  # what the exact rules say about an edited line


class PrepQuestion(BaseModel):
    """A likely interview question with checked talking points."""

    question: str
    kind: str
    why: str = ""
    tip: str = ""
    points: list[CVLine] = Field(default_factory=list)


class Outreach(BaseModel):
    """Texts to use beside the CV."""

    headline: str = ""
    about: str = ""
    message: str = ""


class CVEntry(BaseModel):
    """A job, degree or certificate with its locked fields and its bullets."""

    heading: str
    subheading: str = ""
    dates: str = ""
    fact_ids: list[str] = Field(default_factory=list)
    bullets: list[CVLine] = Field(default_factory=list)


class CVSection(BaseModel):
    """One section. A section holds either lines or entries."""

    name: SectionName | ExtraKind
    title: str
    lines: list[CVLine] = Field(default_factory=list)
    entries: list[CVEntry] = Field(default_factory=list)


class CVDocument(BaseModel):
    """The finished CV. The PDF, the DOCX and the preview are all made from this one object."""

    contact: Contact
    sections: list[CVSection] = Field(default_factory=list)

    def plain_text(self) -> str:
        """All CV text except contact details, used for scoring."""
        parts: list[str] = []
        for section in self.sections:
            parts.append(section.title)
            parts += [line.text for line in section.lines]
            for entry in section.entries:
                parts += [entry.heading, entry.subheading, entry.dates]
                parts += [bullet.text for bullet in entry.bullets]
        return "\n".join(p for p in parts if p)


class ATSReport(BaseModel):
    """The ATS score and how it was reached."""

    score: int
    parts: dict[str, float]
    matched: list[str]
    missing: list[str]
    must_have_coverage: float  # 0 to 1
    pages: int


class MatchReport(BaseModel):
    """An honest view of fit, kept apart from the ATS score."""

    level: Literal["strong", "partial", "weak", "unknown"]
    message: str
    missing_must_haves: list[str] = Field(default_factory=list)


class Change(BaseModel):
    """One entry in the Path B change log."""

    type: Literal["reworded", "added", "removed", "reordered", "kept"]
    section: str
    before: str = ""
    after: str = ""
    reason: str = ""


class ActivityEvent(BaseModel):
    """One row in the Agent Activity panel."""

    agent: str
    action: str
    detail: str = ""
    latency_ms: int = 0
    verdicts: list[Verdict] = Field(default_factory=list)


# ---------------------------------------------------------------- API requests and responses


class AnswerRequest(BaseModel):
    """One interview turn. "no_experience" is the "I don't have this" button."""

    action: Literal["answer", "no_experience", "finish"] = "answer"
    answer: str = ""

    model_config = {"json_schema_extra": {"examples": [{"action": "answer", "answer": "I led a team of 4 building a Django app."}]}}


class LineEdit(BaseModel):
    """Change one line of the finished CV or cover letter. An empty "after" removes the line."""

    before: str = Field(min_length=1)
    after: str = Field(default="", max_length=600)


class ProfileUpdate(BaseModel):
    """The profile after the user has reviewed it."""

    profile: CandidateProfile

    @field_validator("profile")
    @classmethod
    def names_are_filled(cls, profile: CandidateProfile) -> CandidateProfile:
        """Reject blank locked fields, because the CV would print an empty heading."""
        if any(not e.employer.strip() or not e.title.strip() for e in profile.experiences):
            raise ValueError("Every job needs an employer and a title.")
        if any(not f.text.strip() for f in profile.facts):
            raise ValueError("A fact cannot be empty. Delete it instead.")
        if any(not x.name.strip() for x in profile.languages):
            raise ValueError("A language needs a name. Delete the row instead.")
        return profile


class TemplateInfo(BaseModel):
    """One CV design in the picker."""

    id: str
    name: str
    about: str
    group: str
    ats_safe: bool


class CurrentQuestion(BaseModel):
    """The question the interview is waiting on."""

    text: str
    number: int
    limit: int
    notice: str = ""  # e.g. a gentle nudge after an off-topic reply


class SessionState(BaseModel):
    """What the frontend needs to draw the current screen."""

    session_id: str
    path: Literal["build", "optimize"]
    # "reading_answer" and "writing" are seen while a step runs, or after it failed and can be retried.
    stage: Literal["interview", "reading_answer", "review", "writing", "completed"]
    job: JobProfile | None = None
    question: CurrentQuestion | None = None
    transcript: list[dict] = Field(default_factory=list)
    gaps: GapAnalysis | None = None
    ats_before: ATSReport | None = None
    profile: CandidateProfile | None = None
    warnings: list[str] = Field(default_factory=list)


class SessionCreated(SessionState):
    """Returned once. The token must be sent with every later request."""

    token: str


class JobLink(BaseModel):
    """The address of a job post."""

    link: str = Field(min_length=1, max_length=2000)


class JobPost(BaseModel):
    """The job post found at an address. The user checks it before the session starts."""

    title: str = ""
    text: str
    link: str
    shortened: bool = False  # the page had more text than a job description may have


class NewAccount(BaseModel):
    """What signing up needs. A long password is better than one with special characters."""

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=128)


class Credentials(BaseModel):
    """What signing in needs."""

    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class Account(BaseModel):
    """The signed-in user."""

    email: str


class SignedIn(Account):
    """Send the token with later requests, as "Authorization: Bearer <access_token>"."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"


class SavedSession(BaseModel):
    """One CV in the user's account. The times are seconds since 1970."""

    session_id: str
    path: Literal["build", "optimize"]
    title: str
    created_at: int
    expires_at: int


class CVResult(BaseModel):
    """The generated CV and its reports."""

    document: CVDocument
    ats_before: ATSReport | None = None
    ats_after: ATSReport
    match: MatchReport
    change_log: list[Change] = Field(default_factory=list)
    interview_prep: list[PrepQuestion] = Field(default_factory=list)
    outreach: Outreach = Field(default_factory=Outreach)
    cover_letter: list[CVLine] = Field(default_factory=list)


class FileInfo(BaseModel):
    """One downloadable file."""

    format: Literal["pdf", "docx", "txt", "json"]
    filename: str
    url: str


class ErrorResponse(BaseModel):
    """The one shape every error uses."""

    code: str
    message: str
    request_id: str = ""
