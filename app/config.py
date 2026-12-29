"""All settings and constants in one place. Secrets come from environment variables only."""

import os
from functools import lru_cache

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()  # reads a local .env file if there is one; on Render the variables already exist

# One entry per AI provider. Agents ask for a "fast" or "strong" model and never name a model
# themselves, so changing provider means changing LLM_PROVIDER and nothing else.
# Prices are US dollars per one million tokens (DeepSeek: peak price, so costs are never understated).
PROVIDERS: dict[str, dict] = {
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "fast": "deepseek-flash",
        "strong": "deepseek-v4-pro",
        "extra_body": {"thinking": {"type": "disabled"}},  # quicker and cheaper for short JSON tasks
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        # Both work with a free key. "gemini-3.8-flash" is stronger, but a free key gets 20 requests a day.
        "fast": "gemini-3.1-flash-lite",
        "strong": "gemini-3.5-flash-lite",
        "extra_body": {"reasoning_effort": "low"},
    },
    # "fake" is a rule-based stand-in for tests and for trying the screens without an API key.
    "fake": {"base_url": "", "fast": "fake-fast", "strong": "fake-strong", "extra_body": {}},
}

PRICES: dict[str, tuple[float, float]] = {  # model: (input price, output price)
    "deepseek-flash": (0.30, 1.20),
    "deepseek-v4-pro": (1.32, 3.96),
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.8-flash": (1.50, 7.50),
}

# The version of each prompt file in use. To try a new prompt, add writer.v2.md and change this.
PROMPT_VERSIONS: dict[str, str] = {
    "job_analyst": "v1",
    "cv_parser": "v1",
    "gap_analysis": "v1",
    "interviewer_ask": "v2",
    "interviewer_extract": "v2",
    "writer": "v2",
    "fact_checker": "v1",
    "cover_letter": "v1",
    "interview_coach": "v1",
    "outreach": "v1",
}


class Settings(BaseModel):
    """Typed settings. Every default is safe for local development."""

    # --- AI model ---
    llm_provider: str = "deepseek"
    llm_api_key: str = ""
    llm_timeout_seconds: float = 120.0  # reading a six-page CV produces a long reply
    llm_max_retries: int = 2  # network retries for each call
    llm_max_wait_seconds: float = 8.0  # longest pause when the provider says "try again in N seconds"
    llm_fallback: bool = True  # if the "strong" model is overloaded, finish the step with the "fast" one
    llm_strong_timeout_seconds: float = 45.0  # how long to wait for "strong" when there is a fallback
    llm_strong_pause_seconds: float = 300.0  # after a failure, skip "strong" this long instead of waiting again
    judge_provider: str = ""  # used only by the evaluation; empty means "same as llm_provider"
    judge_api_key: str = ""
    fake_plant_fabrication: bool = False  # makes the fake model lie once, to demo the Fact-Checker

    # --- Storage ---
    database_url: str = ""  # empty means a local SQLite file
    sqlite_path: str = "data/app.db"
    session_ttl_hours: int = 24
    saved_session_ttl_hours: int = 30 * 24  # for a CV that is saved to an account
    database_connect_timeout_seconds: int = 10  # a sleeping Neon database can need several seconds
    database_query_timeout_seconds: int = 15
    database_max_retries: int = 2  # for opening a connection

    # --- Input limits ---
    max_upload_bytes: int = 5 * 1024 * 1024  # a text CV is far below 5 MB; bigger files are mostly images
    max_photo_bytes: int = 8 * 1024 * 1024  # phone photos are often 3 to 6 MB
    max_cv_pages: int = 10
    min_extracted_chars: int = 150  # less text than this means a scanned or empty file
    min_job_chars: int = 200
    max_job_chars: int = 15_000
    max_answer_chars: int = 2_000

    # --- Job post from a link ---
    job_page_timeout_seconds: float = 15.0  # for the whole page, with its redirects
    max_job_page_bytes: int = 3 * 1024 * 1024
    max_job_page_redirects: int = 4

    # --- Loop limits: every loop in the graph stops because of one of these ---
    max_questions_build: int = 12
    max_questions_optimize: int = 5
    max_follow_ups_per_topic: int = 1
    max_transferable_questions: int = 2
    max_separate_gaps: int = 3  # after this many "no" answers, the remaining skills share one question
    max_rewrites: int = 2

    # --- CV output ---
    max_cv_output_pages: int = 2

    # --- Rate limits, per client address ---
    requests_per_minute: int = 60
    sessions_per_hour: int = 20
    job_pages_per_hour: int = 30
    logins_per_quarter_hour: int = 10  # per address, and also per email, against guessing passwords

    # --- Accounts (optional for users) ---
    jwt_secret: str = ""  # signs the login tokens; without it, a restart signs everyone out
    login_days: int = 7

    # --- Tracing (optional) ---
    langfuse_secret_key: str = ""
    langfuse_project_id: str = ""
    langfuse_base_url: str = "https://cloud.langfuse.com"
    langfuse_timeout_seconds: float = 5.0  # short, because the user waits for it
    langfuse_max_retries: int = 1

    @classmethod
    def from_env(cls) -> "Settings":
        """Build settings from environment variables with the same names in capitals."""
        found = {name: os.environ[name.upper()] for name in cls.model_fields if os.environ.get(name.upper())}
        return cls(**found)  # Pydantic converts "60" to 60 and "true" to True

    @property
    def provider(self) -> dict:
        """The settings of the chosen provider."""
        if self.llm_provider not in PROVIDERS:
            raise ValueError(f"LLM_PROVIDER must be one of {sorted(PROVIDERS)}")
        return PROVIDERS[self.llm_provider]


@lru_cache
def get_settings() -> Settings:
    """Read the environment once and reuse the result."""
    return Settings.from_env()
