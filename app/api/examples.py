"""Example requests and responses for the API documentation. Maya Torres is an invented person.

tests/test_api_docs.py checks every example against its model, so the examples cannot go out of date.
"""

SESSION_ID = "PXsXWu420Xx-cGwE"

ERRORS = {
    400: {"code": "bad_input", "message": "Please paste the job description."},
    401: {"code": "not_signed_in", "message": "Please sign in first."},
    404: {"code": "not_found", "message": "This session does not exist."},
    409: {"code": "wrong_stage", "message": "Finish the interview before generating the CV."},
    413: {"code": "file_too_large", "message": "The file is over 5 MB."},
    415: {"code": "unsupported_file", "message": "This file type is not supported. Upload a PDF, DOCX, TXT or MD file. Save text files as UTF-8."},
    422: {"code": "invalid_request", "message": "action: Input should be 'answer', 'no_experience' or 'finish'"},
    429: {"code": "rate_limited", "message": "Too many requests. Please wait a minute and try again."},
    503: {"code": "ai_unavailable", "message": "The AI model is not responding. Your progress is saved, so please try again."},
}

_JOB = {
    "title": "Backend Developer",
    "must_have": [{"name": "Python"}, {"name": "FastAPI"}, {"name": "Docker"}],
    "nice_to_have": [{"name": "Redis"}],
    "responsibilities": ["Build and maintain web services"],
    "keywords": ["testing"],
}
_PROFILE = {
    "contact": {"name": "Maya Torres", "email": "maya.torres@example.com", "phone": "+44 7700 900123"},
    "experiences": [
        {
            "id": "E1",
            "employer": "Northwind Labs",
            "title": "Backend Developer",
            "start": "Mar 2021",
            "end": "Present",
            "source": {"type": "cv", "location": "Experience", "quote": "Backend Developer | Northwind Labs | Mar 2021 - Present"},
        }
    ],
    "facts": [
        {
            "id": "F1",
            "kind": "responsibility",
            "text": "Built a FastAPI service that handles 20,000 orders a day",
            "experience_id": "E1",
            "source": {"type": "cv", "location": "Experience", "quote": "Built a FastAPI service that handles 20,000 orders a day"},
        },
        {"id": "F2", "kind": "skill", "text": "Python", "source": {"type": "cv", "location": "Skills", "quote": "Python"}},
    ],
}
_DOCKER_FACT = {
    "id": "F3",
    "kind": "responsibility",
    "text": "Used Docker to package the orders service",
    "experience_id": "E1",
    "source": {"type": "interview", "location": "Answer 1", "quote": "I used Docker to package the orders service"},
}
_REVIEWED = {**_PROFILE, "facts": [*_PROFILE["facts"], _DOCKER_FACT]}
_GAPS = {
    "items": [
        {"requirement": "Python", "status": "matched", "evidence_ids": ["F2"]},
        {"requirement": "FastAPI", "status": "matched", "evidence_ids": ["F1"]},
        {"requirement": "Docker", "status": "missing"},
        {"requirement": "Redis", "importance": "nice_to_have", "status": "missing"},
    ]
}


def _score(score: int, must_have: float, matched: list[str], missing: list[str], coverage: float) -> dict:
    """An ATS report. Its parts add up to the score."""
    parts = {"must_have": must_have, "nice_to_have": 0, "keywords": 10, "sections": 15, "length": 5, "formatting": 5}
    return {"score": score, "parts": parts, "matched": matched, "missing": missing, "must_have_coverage": coverage, "pages": 1}


_BEFORE = _score(65, 30, ["Python", "FastAPI", "testing"], ["Docker", "Redis"], 0.667)
_AFTER = _score(80, 45, ["Python", "FastAPI", "Docker", "testing"], ["Redis"], 1.0)

STATE = {
    "session_id": SESSION_ID,
    "path": "optimize",
    "stage": "interview",
    "job": _JOB,
    "question": {"text": "Have you used Docker at Northwind Labs, for example to package your FastAPI service?", "number": 1, "limit": 5},
    "transcript": [],
    "gaps": _GAPS,
    "ats_before": _BEFORE,
    "profile": _PROFILE,
}
CREATED = {**STATE, "token": "the-secret-token-of-this-session"}
REVIEW = {
    **STATE,
    "stage": "review",
    "question": None,
    "transcript": [{"question": STATE["question"]["text"], "answer": "Yes, I used Docker to package the orders service."}],
    "profile": _REVIEWED,
}

RESULT = {
    "document": {
        "contact": _PROFILE["contact"],
        "sections": [
            {
                "name": "summary",
                "title": "Professional Summary",
                "lines": [{"text": "Backend Developer experienced with FastAPI and Docker.", "fact_ids": ["E1", "F1", "F3"]}],
            },
            {
                "name": "skills",
                "title": "Skills",
                "lines": [{"text": "Python", "fact_ids": ["F2"]}, {"text": "FastAPI", "fact_ids": ["F1"]}, {"text": "Docker", "fact_ids": ["F3"]}],
            },
            {
                "name": "experience",
                "title": "Work Experience",
                "entries": [
                    {
                        "heading": "Backend Developer",
                        "subheading": "Northwind Labs",
                        "dates": "Mar 2021 – Present",
                        "fact_ids": ["E1"],
                        "bullets": [
                            {"text": "Built a FastAPI service handling 20,000 orders a day.", "fact_ids": ["F1"]},
                            {"text": "Packaged the orders service with Docker.", "fact_ids": ["F3"]},
                        ],
                    }
                ],
            },
        ],
    },
    "ats_before": _BEFORE,
    "ats_after": _AFTER,
    "match": {"level": "strong", "message": "Strong match: your CV shows 3 of 3 must-have requirements."},
    "change_log": [
        {
            "type": "reworded",
            "section": "Experience",
            "before": "Built a FastAPI service that handles 20,000 orders a day",
            "after": "Built a FastAPI service handling 20,000 orders a day.",
            "reason": "The job asks for FastAPI.",
        },
        {"type": "added", "section": "Experience", "after": "Packaged the orders service with Docker.", "reason": "Based on what you told us in the interview."},
    ],
}
WITH_LETTER = {
    **RESULT,
    "cover_letter": [
        {"text": "I am applying for the Backend Developer role."},
        {"text": "At Northwind Labs I built a FastAPI service that handles 20,000 orders a day.", "fact_ids": ["E1", "F1"]},
    ],
}
WITH_PREP = {
    **RESULT,
    "interview_prep": [
        {
            "question": "How did you package your services with Docker?",
            "kind": "technical",
            "why": "Docker is a must-have for this job.",
            "tip": "Name the service first, then the result.",
            "points": [{"text": "You used Docker to package the orders service.", "fact_ids": ["F3"]}],
        }
    ],
}
WITH_OUTREACH = {
    **RESULT,
    "outreach": {
        "headline": "Backend Developer | Python, FastAPI, Docker",
        "about": "I built a FastAPI service that handles 20,000 orders a day.",
        "message": "I am applying for the Backend Developer role. At Northwind Labs I built a FastAPI service that handles 20,000 orders a day.",
    },
}
WITH_EDIT = {
    **RESULT,
    "document": {
        "contact": _PROFILE["contact"],
        "sections": [
            {
                "name": "summary",
                "title": "Professional Summary",
                "lines": [{"text": "Backend Developer who builds FastAPI services.", "fact_ids": ["E1", "F1", "F3"], "edited": True}],
            }
        ],
    },
}

ACTIVITY = [
    {"agent": "Job Analyst", "action": "Read the job description", "detail": "Backend Developer: 3 must-haves, 1 nice to have.", "latency_ms": 2100},
    {
        "agent": "Fact-Checker",
        "action": "Rejected claims",
        "detail": "0 supported, 1 rejected.",
        "latency_ms": 3400,
        "verdicts": [
            {"claim_id": "E1.1", "text": "Led the move to Kubernetes.", "supported": False, "reason": "Kubernetes is not in the cited facts.", "checked_by": "code"}
        ],
    },
]
FILES = [{"format": f, "filename": f"CV.{f}", "url": f"/api/v1/sessions/{SESSION_ID}/files/{f}"} for f in ("pdf", "docx", "txt", "json")]
TEMPLATE_LIST = [{"id": "classic", "name": "Classic", "about": "Centered and traditional. Suits any job.", "group": "ATS-safe", "ats_safe": True}]
_NUMBERS = {"steps": 12, "p50_ms": 2100, "p95_ms": 5300, "input_tokens": 18200, "output_tokens": 6400, "cost_usd": 0.0142, "error_rate": 0.0}
METRICS = {"by_agent": {"Writer": _NUMBERS}, "by_path": {"optimize": {**_NUMBERS, "cvs": 2, "cost_per_cv_usd": 0.0071}}}
HEALTH = {"status": "ok"}
ACCOUNT = {"email": "maya.torres@example.com"}
SIGNED_IN = {**ACCOUNT, "access_token": "eyJhbGciOiJIUzI1NiJ9.example.signature", "token_type": "bearer"}
SAVED_SESSIONS = [{"session_id": SESSION_ID, "path": "optimize", "title": "Backend Developer", "created_at": 1798500000, "expires_at": 1801092000}]

# Swagger UI shows these as a list to choose from.
ANSWERS = {
    "answer": {"summary": "Answer the question", "value": {"action": "answer", "answer": "Yes, I used Docker to package the orders service."}},
    "no_experience": {"summary": "I don't have this", "value": {"action": "no_experience"}},
    "finish": {"summary": "End the interview early", "value": {"action": "finish"}},
}
PROFILES = {"reviewed": {"summary": "Save the reviewed facts", "value": {"profile": _REVIEWED}}}
LINE_EDITS = {
    "change": {
        "summary": "Change a line",
        "value": {"before": "Backend Developer experienced with FastAPI and Docker.", "after": "Backend Developer who builds FastAPI services."},
    },
    "remove": {"summary": "Remove a line", "value": {"before": "Packaged the orders service with Docker.", "after": ""}},
}
JOB_TEXT = (
    "Backend Developer. We are looking for a backend developer to join our team and build web services. "
    "Responsibilities: build and maintain web services, and work with the team on testing. "
    "Requirements: Python, FastAPI and Docker. Nice to have: Redis. Apply with your CV."
)
JOB_LINKS = {"link": {"summary": "The address of one job post", "value": {"link": "https://example.com/jobs/backend-developer"}}}
JOB_POST = {"title": "Backend Developer", "text": JOB_TEXT, "link": "https://example.com/jobs/backend-developer", "shortened": False}
CREDENTIALS = {"maya": {"summary": "Email and password", "value": {"email": "maya.torres@example.com", "password": "three-quiet-green-birds"}}}
