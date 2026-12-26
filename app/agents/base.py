"""What every agent shares: a name, a prompt file, a model tier and a validated reply."""

from functools import lru_cache
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from app.config import PROMPT_VERSIONS
from app.llm.client import LLMClient

Model = TypeVar("Model", bound=BaseModel)
PROMPT_DIR = Path(__file__).parent.parent / "prompts"


@lru_cache
def load_prompt(name: str) -> str:
    """Read the version of a prompt that config.py selects."""
    return (PROMPT_DIR / f"{name}.{PROMPT_VERSIONS[name]}.md").read_text(encoding="utf-8")


class Agent:
    """Base class. A subclass has one job and one public method for it."""

    name = "Agent"
    tier = "fast"  # "fast" or "strong"; config.py turns this into a model name

    def __init__(self, llm: LLMClient) -> None:
        """Keep the model client that every call goes through."""
        self.llm = llm

    async def ask(self, prompt: str, payload: dict, output: type[Model]) -> Model:
        """Send a prompt with its data and get back a checked object."""
        return await self.llm.complete(load_prompt(prompt), payload, output, self.tier)
