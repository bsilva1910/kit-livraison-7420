"""The part of cto_office.utils.llm that the applications use, as its README describes it, answering nothing.

LLMSettings reads nothing and LLMClient never calls anybody: whoever asks gets StandInError, and the application falls back on
what it does without a model.
"""

from __future__ import annotations

from typing import Any, Dict, List


class StandInError(RuntimeError):
    pass


NOT_HERE = "cto-office stand-in: the language model of the bank is only reachable from the bank"


class LLMSettings:
    def __init__(self, **_values: Any) -> None:
        pass


class LLMClient:
    def __init__(self, settings: LLMSettings, session: Any) -> None:
        self.settings = settings
        self.session = session

    async def call_llm(self, system_msg: str, prompt: str, timeout: int = 30) -> Dict[str, Any]:
        raise StandInError(NOT_HERE)


class ModelManager:
    def __init__(self, settings: LLMSettings, session: Any) -> None:
        self.settings = settings
        self.session = session

    async def fetch_available_models(self) -> List[str]:
        raise StandInError(NOT_HERE)

    def set_model(self, model: str) -> None:
        raise StandInError(NOT_HERE)
