"""Resilient Groq API client.

Responsibilities:
* read the API key from the environment (never the frontend),
* centralise model / temperature configuration,
* retry transient failures (rate limits, 5xx, network, timeouts) with backoff,
* validate and parse JSON responses,
* raise meaningful, typed errors the API layer can surface to the user.
"""
from __future__ import annotations

import json
import random
import re
import time
from typing import Any

from backend.config import settings
from backend.utils.errors import AIError, AIJSONError, AINotConfiguredError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


class GroqClient:
    """Lazy, thread-safe-ish wrapper around the official Groq SDK."""

    def __init__(self) -> None:
        self._client = None

    # ------------------------------------------------------------------ #
    @property
    def client(self):
        if not settings.ai_enabled:
            raise AINotConfiguredError(
                "The AI service is not configured. Set GROQ_API_KEY in your .env "
                "file and restart the server.",
            )
        if self._client is None:
            try:
                from groq import Groq

                self._client = Groq(
                    api_key=settings.groq_api_key,
                    timeout=settings.groq_timeout_seconds,
                    max_retries=0,  # we implement our own retry loop
                )
            except ImportError as exc:  # pragma: no cover
                raise AIError("The 'groq' package is not installed.") from exc
        return self._client

    # ------------------------------------------------------------------ #
    def _classify_error(self, exc: Exception) -> tuple[bool, str]:
        """Return ``(is_retryable, message)`` for a Groq/network exception."""
        name = type(exc).__name__
        text = str(exc)
        lowered = f"{name}: {text}".lower()

        if "ratelimit" in lowered or "rate limit" in lowered or "429" in lowered:
            return True, "The AI provider rate limit was reached."
        if "timeout" in lowered or "timedout" in lowered:
            return True, "The AI provider request timed out."
        if "connection" in lowered or "network" in lowered or "unreachable" in lowered:
            return True, "Could not reach the AI provider."
        if "500" in lowered or "502" in lowered or "503" in lowered or "internalserver" in lowered:
            return True, "The AI provider had a temporary server error."
        if "401" in lowered or "unauthorized" in lowered or "invalid api key" in lowered:
            return False, "The Groq API key is invalid or unauthorized."
        if "400" in lowered or "badrequest" in lowered:
            return False, "The AI provider rejected the request."
        if "model" in lowered and "not found" in lowered:
            return False, f"The configured Groq model '{settings.groq_model}' is unavailable."
        return False, f"The AI provider returned an error: {text[:300]}"

    # ------------------------------------------------------------------ #
    @staticmethod
    def _retry_after_seconds(exc: Exception) -> float | None:
        """Extract a server-suggested wait time from a rate-limit error."""
        response = getattr(exc, "response", None)
        headers = getattr(response, "headers", None)
        if not headers:
            return None
        raw = headers.get("retry-after")
        if not raw:
            return None
        raw = str(raw).strip().lower()
        if not raw:
            return None
        try:
            return float(raw)
        except ValueError:
            pass
        match = re.fullmatch(r"(?:(\d+)m)?(?:(\d+)s)?(?:(\d+)ms)?", raw)
        if match and any(match.groups()):
            minutes = int(match.group(1) or 0)
            seconds = int(match.group(2) or 0)
            millis = int(match.group(3) or 0)
            return minutes * 60 + seconds + millis / 1000.0
        return None

    # ------------------------------------------------------------------ #
    def _fallback_models(self, primary: str) -> list[str]:
        """Ordered model list to survive per-model free-tier TPM limits."""
        candidates = [primary, "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
        out: list[str] = []
        for m in candidates:
            if m and m not in out:
                out.append(m)
        return out

    # ------------------------------------------------------------------ #
    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
        model: str | None = None,
    ) -> str:
        """Send a completion request and return the assistant text."""
        primary_model = model or settings.groq_model
        model_chain = [primary_model] if model else self._fallback_models(primary_model)
        attempts = max(1, settings.groq_max_retries)
        last_message = "The AI provider is unavailable."

        for m_idx, active_model in enumerate(model_chain):
            use_strict_json = json_mode and not active_model.startswith("openai/gpt-oss")
            active_messages = (
                _with_json_instruction(messages)
                if (json_mode and not use_strict_json)
                else messages
            )
            payload: dict[str, Any] = {
                "model": active_model,
                "messages": active_messages,
                "temperature": settings.groq_temperature if temperature is None else temperature,
                "max_tokens": max_tokens or settings.groq_max_tokens,
            }
            if use_strict_json:
                # Reasoning models (gpt-oss-*) intermittently emit json_validate_failed
                # in strict mode; they honor explicit JSON prompts reliably without it.
                payload["response_format"] = {"type": "json_object"}

            for attempt in range(1, attempts + 1):
                try:
                    response = self.client.chat.completions.create(**payload)
                    content = (response.choices[0].message.content or "").strip()
                    if not content:
                        raise AIError("The AI provider returned an empty response.")
                    return content
                except AINotConfiguredError:
                    raise
                except AIError:
                    raise
                except Exception as exc:  # noqa: BLE001 - SDK raises many types
                    if _is_json_validation_error(exc):
                        # Strict JSON mode is only a hint; let the caller retry
                        # without ``response_format`` (see ``chat_json``).
                        raise AIJSONError(
                            "The AI provider could not produce valid JSON in strict mode."
                        ) from exc
                    retryable, message = self._classify_error(exc)
                    last_message = message
                    is_rate_limit = "rate limit" in message.lower()
                    logger.warning(
                        "Groq call failed (model=%s, attempt %s/%s): %s",
                        active_model, attempt, attempts, message,
                    )
                    # If rate-limited and another model bucket is available, switch right away!
                    if is_rate_limit and m_idx < len(model_chain) - 1:
                        logger.info("Switching to fallback model '%s' after rate limit.", model_chain[m_idx + 1])
                        break
                    if not retryable or attempt == attempts:
                        if m_idx < len(model_chain) - 1 and retryable:
                            break
                        raise AIError(last_message) from exc
                    backoff = settings.groq_retry_backoff_seconds * (2 ** (attempt - 1))
                    backoff += random.uniform(0, 0.5)
                    hinted = self._retry_after_seconds(exc)
                    if hinted is not None:
                        # Trust the provider but never stall a request forever.
                        backoff = max(backoff, min(hinted, 30.0))
                    time.sleep(backoff)

        raise AIError(last_message)

    # ------------------------------------------------------------------ #
    def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        model: str | None = None,
    ) -> Any:
        """Request a JSON object and parse it, tolerating fenced/loose output.

        Groq's strict JSON mode (``response_format={"type": "json_object"}``)
        intermittently fails with reasoning models and returns
        ``json_validate_failed`` without a generation.  When that happens we
        retry once *without* strict mode, appending an explicit JSON-only
        instruction, since the model reliably honours that.
        """
        try:
            raw = self.chat(
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=True,
                model=model,
            )
        except AIJSONError as exc:
            logger.warning("Strict JSON mode failed; retrying without it: %s", exc)
            raw = self.chat(
                _with_json_instruction(messages),
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=False,
                model=model,
            )
        return parse_json(raw)


_JSON_ONLY_INSTRUCTION = (
    "Respond with a single valid JSON object and nothing else. "
    "Do not wrap it in markdown fences, do not add commentary, and do not "
    "emit any text before or after the JSON."
)


def _with_json_instruction(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    """Return a copy of ``messages`` with a JSON-only instruction appended."""
    patched = [dict(m) for m in messages]
    patched.append({"role": "user", "content": _JSON_ONLY_INSTRUCTION})
    return patched


def _is_json_validation_error(exc: Exception) -> bool:
    """Detect Groq's ``json_validate_failed`` (strict JSON mode) failure."""
    lowered = f"{type(exc).__name__}: {exc}".lower()
    return (
        "json_validate_failed" in lowered
        or "failed to validate json" in lowered
        or "failed_generation" in lowered
    )


def parse_json(raw: str) -> Any:
    """Parse a model response into JSON, unwrapping code fences if needed."""
    text = raw.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    fenced = _JSON_FENCE_RE.search(text)
    if fenced:
        try:
            return json.loads(fenced.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Fall back to the outermost {...} or [...] block.
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end != -1 and end > start:
            candidate = text[start : end + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue

    raise AIError("The AI returned a malformed JSON response.")


groq_client = GroqClient()
