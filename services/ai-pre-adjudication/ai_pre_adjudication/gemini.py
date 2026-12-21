"""Asks Gemini on Google Cloud. One call with a fixed form, no tools."""

import asyncio
import logging
import time
from importlib.resources import files
from typing import Any

from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from ai_pre_adjudication.documents import Document
from ai_pre_adjudication.errors import Problem, model_unavailable
from ai_pre_adjudication.facts import Seen
from ai_pre_adjudication.settings import Settings

PROMPT_VERSION = "v1"
PROMPT = files("ai_pre_adjudication").joinpath(f"prompts/{PROMPT_VERSION}.md").read_text("utf-8")
CALL_SECONDS = 25.0
SECOND_CALL_NEEDS = 10.0  # seconds left, otherwise it is not worth starting
MAX_ANSWER_TOKENS = 4096

log = logging.getLogger(__name__)


class GeminiReader:
    prompt_version = PROMPT_VERSION

    def __init__(self, settings: Settings, credentials: Any = None, network: Any = None) -> None:
        """`credentials` and `network` replace Google in tests."""
        self.model = settings.model
        self._client = genai.Client(
            vertexai=True,
            project=settings.project,
            location="global",
            credentials=credentials,
            http_options=types.HttpOptions(
                timeout=int(CALL_SECONDS * 1000),
                httpx_async_client=network,
                # The adjudicator repeats. Repeating here too would multiply calls and cost.
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        self._config = types.GenerateContentConfig(
            system_instruction=PROMPT,
            temperature=0,
            max_output_tokens=MAX_ANSWER_TOKENS,
            response_mime_type="application/json",
            response_json_schema=Seen.model_json_schema(),
        )

    async def read(self, claim_type: str, documents: list[Document], deadline: float) -> Seen:
        """`deadline` is a time of the event loop. An answer in the wrong form is asked for once more."""
        now = asyncio.get_running_loop().time
        content = [
            types.Part.from_text(text=f"Type of claim: {claim_type}. Number of documents: {len(documents)}."),
            *[types.Part.from_bytes(data=d.data, mime_type=d.content_type) for d in documents],
        ]
        seen = await self._ask(content, deadline - now())
        if seen is None and deadline - now() >= SECOND_CALL_NEEDS:
            seen = await self._ask(content, deadline - now())
        if seen is None:
            raise model_unavailable()
        return seen

    async def _ask(self, content: list[types.Part], seconds_left: float) -> Seen | None:
        """None if the answer does not fit the form."""
        started = time.perf_counter()
        try:
            async with asyncio.timeout(min(CALL_SECONDS, seconds_left)):
                answer = await self._client.aio.models.generate_content(
                    model=self.model, contents=types.Content(role="user", parts=content), config=self._config
                )
        except Exception as error:
            # Only the kind of error: its text could quote a document.
            code = getattr(error, "code", None) if isinstance(error, errors.APIError) else None
            log.error("model_failed", extra={"model": self.model, "error_type": type(error).__name__, "code": code})
            if code == 429:
                raise Problem(429, "QUOTA_REACHED", "The model is busy") from None
            if code == 400:
                raise Problem(422, "DOCUMENT_UNREADABLE", "The model cannot read the documents") from None
            raise model_unavailable() from None

        finished = bool(answer.candidates) and answer.candidates[0].finish_reason == types.FinishReason.STOP  # type: ignore[index]
        try:
            seen = Seen.model_validate_json(answer.text or "") if finished else None
        except ValidationError:
            seen = None
        usage = answer.usage_metadata
        fields = {
            "model": self.model,
            "prompt_version": PROMPT_VERSION,
            "input_tokens": usage.prompt_token_count if usage else None,
            "output_tokens": usage.candidates_token_count if usage else None,
            "duration_ms": round((time.perf_counter() - started) * 1000),
            "fits_form": seen is not None,
        }
        log.info("model_answered", extra=fields)
        return seen
