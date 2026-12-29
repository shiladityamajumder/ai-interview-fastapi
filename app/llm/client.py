"""One small interface to the language model.

Callers pass a Pydantic model and get a filled-in instance back. The service is forced to
answer in that shape, so nothing here parses free text.
"""

import asyncio
import json
import time
from functools import lru_cache
from typing import Any, Protocol

import openai
import structlog
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings
from app.observability import LLM_SECONDS, LLM_TOKENS

logger = structlog.get_logger(__name__)

MAX_OUTPUT_TOKENS = 4000


class ModelError(Exception):
    """The model was unavailable, or its answer was unusable. Worth trying again."""


class LanguageModel(Protocol):
    async def generate[T: BaseModel](
        self, purpose: str, instructions: str, data: dict[str, Any], result: type[T]
    ) -> T:
        """Follow the instructions for the given data.

        `data` is where text from users goes. It is sent as JSON in its own message, and
        never mixed into the instructions.
        """
        ...


class OpenAIModel:
    """Works with OpenAI and everything that copies its API, such as Ollama and vLLM."""

    def __init__(self, settings: Settings) -> None:
        self.model = settings.llm_model
        self.options: dict[str, Any] = {"max_completion_tokens": MAX_OUTPUT_TOKENS}
        if settings.llm_reasoning_effort:
            self.options["reasoning_effort"] = settings.llm_reasoning_effort
        if settings.llm_temperature is not None:
            self.options["temperature"] = settings.llm_temperature
        self.client = openai.AsyncOpenAI(
            api_key=settings.llm_api_key.get_secret_value(),
            base_url=settings.llm_base_url,
            timeout=settings.llm_timeout_seconds,
            max_retries=2,
        )
        self.slots = asyncio.Semaphore(settings.llm_concurrency)

    async def generate[T: BaseModel](
        self, purpose: str, instructions: str, data: dict[str, Any], result: type[T]
    ) -> T:
        outcome = "error"
        async with self.slots:
            started = time.perf_counter()
            try:
                completion = await self.client.chat.completions.parse(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
                    ],
                    response_format=result,
                    **self.options,
                )
                if completion.usage:
                    tokens = (
                        LLM_TOKENS.labels(purpose, "input"),
                        LLM_TOKENS.labels(purpose, "output"),
                    )
                    tokens[0].inc(completion.usage.prompt_tokens)
                    tokens[1].inc(completion.usage.completion_tokens)
                parsed = completion.choices[0].message.parsed
                if parsed is None:
                    raise ModelError("The model refused to answer")
                outcome = "ok"
                return parsed
            except (openai.OpenAIError, ValidationError) as exc:
                # The original message can contain what the user wrote.
                raise ModelError(type(exc).__name__) from None
            finally:
                LLM_SECONDS.labels(purpose, outcome).observe(time.perf_counter() - started)


@lru_cache
def get_model() -> LanguageModel:
    settings = get_settings()
    if settings.llm_provider == "demo":
        from app.llm.demo import DemoModel

        return DemoModel()
    return OpenAIModel(settings)
