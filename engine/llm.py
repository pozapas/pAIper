"""Robust LLM wrapper around reviewer.client.chat.

Key responsibilities:
  * Hold provider/model/key/reasoning config and accumulate token usage.
  * `complete()` — plain text completion.
  * `json()` — completion that MUST return JSON, with fence-stripping, balanced-brace
    extraction, trailing-comma tolerance, and a single "repair" retry. It NEVER raises
    on a parse failure — it returns a sentinel so one bad pass can't kill the review.

This module imports nothing from Streamlit.
"""

from __future__ import annotations

import json
import os
import re
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

import engine  # noqa: F401 — ensures reviewer.* is on sys.path
from reviewer.client import chat as _chat  # type: ignore

from .config import env_var_for, estimate_cost
from .local_models import Endpoint, LocalModel, strip_reasoning

# One semaphore per (server, model) so parallel review passes never send more
# concurrent requests than a local model profile allows.
_LOCAL_SLOTS: dict[tuple[str, str], threading.BoundedSemaphore] = {}
_LOCAL_SLOTS_LOCK = threading.Lock()


def _local_slot(base_url: str, model: str, size: int) -> threading.BoundedSemaphore:
    key = (base_url, model)
    with _LOCAL_SLOTS_LOCK:
        sem = _LOCAL_SLOTS.get(key)
        if sem is None or getattr(sem, "_pa_size", None) != size:
            sem = threading.BoundedSemaphore(max(1, size))
            sem._pa_size = size  # type: ignore[attr-defined]
            _LOCAL_SLOTS[key] = sem
        return sem


# ─────────────────────────────────────────────────────────────────────────────
# Safe JSON parsing
# ─────────────────────────────────────────────────────────────────────────────

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _strip_fences(text: str) -> str:
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*```\s*$", "", t)
    return t.strip()


def _remove_trailing_commas(text: str) -> str:
    return re.sub(r",(\s*[}\]])", r"\1", text)


def safe_json(text: str, expected: type = dict) -> Any | None:
    """Best-effort parse of LLM output into a dict or list.

    Strategy:
      1. Strip code fences and parse directly.
      2. Scan for the first balanced JSON object/array via JSONDecoder.raw_decode.
      3. Retry after removing trailing commas.
    Returns the parsed value matching `expected` (dict or list), else None.
    """
    if not text or not text.strip():
        return None

    candidates: list[str] = []
    stripped = _strip_fences(text)
    candidates.append(stripped)
    candidates.append(_remove_trailing_commas(stripped))

    opener = "{" if expected is dict else "["
    decoder = json.JSONDecoder()

    for cand in candidates:
        # direct parse
        try:
            val = json.loads(cand)
            if isinstance(val, expected):
                return val
        except json.JSONDecodeError:
            pass
        # scan for a balanced structure of the expected kind. Only accept one that covers
        # most of the text: if the outer object is malformed, a nested piece (e.g. one
        # finding) must not be mistaken for the whole answer — return None so the caller's
        # repair retry runs instead.
        i = cand.find(opener)  # the outermost structure starts at the first opener
        if i != -1:
            try:
                val, _ = decoder.raw_decode(cand, i)
                if isinstance(val, expected):
                    return val
            except json.JSONDecodeError:
                pass
        # also accept a dict when a list was requested if it wraps a list
        if expected is list:
            try:
                val = json.loads(cand)
                if isinstance(val, dict):
                    for v in val.values():
                        if isinstance(v, list):
                            return v
            except json.JSONDecodeError:
                pass

    return None


# ─────────────────────────────────────────────────────────────────────────────
# Client
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    calls: int = 0
    cost_usd: float = 0.0
    cost_known: bool = True

    def add(self, model: str, prompt: int, completion: int) -> None:
        self.prompt_tokens += prompt
        self.completion_tokens += completion
        self.calls += 1
        c = estimate_cost(model, prompt, completion)
        if c is None:
            self.cost_known = False
        else:
            self.cost_usd += c

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class LLMClient:
    """Configured client for a single review run."""

    provider_id: str
    model: str
    api_key: str = ""
    reasoning_effort: str | None = None
    temperature: float = 0.0
    default_max_tokens: int = 6144
    base_url: str = ""
    usage: Usage = field(default_factory=Usage)
    # Set for provider_id == "local": the saved model profile and its server.
    local_model: LocalModel | None = None
    local_endpoint: Endpoint | None = None

    def __post_init__(self) -> None:
        if self.provider_id == "local":
            if self.local_model is None or self.local_endpoint is None:
                raise ValueError("Local provider needs a saved local model and its endpoint.")
            self.model = self.local_model.model_id
            return
        if self.provider_id == "ollama":
            if self.base_url:
                os.environ["OLLAMA_BASE_URL"] = self.base_url
            os.environ["REVIEW_PROVIDER"] = self.provider_id
            return
        # The underlying reviewer.client reads keys from env vars.
        if self.api_key:
            os.environ[env_var_for(self.provider_id)] = self.api_key
        os.environ["REVIEW_PROVIDER"] = self.provider_id

    # ── core call ────────────────────────────────────────────────────────────
    def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user})
        if self.provider_id == "local":
            return self._complete_local(
                messages,
                max_tokens=max_tokens or self.default_max_tokens,
                temperature=temperature,
            )
        if self.provider_id == "ollama":
            return self._complete_ollama(
                messages,
                max_tokens=max_tokens or self.default_max_tokens,
                temperature=self.temperature if temperature is None else temperature,
            )
        if self.provider_id == "anthropic":
            return self._complete_anthropic(system, user, max_tokens=max_tokens or self.default_max_tokens)
        text, usage = _chat(
            messages,
            model=self.model,
            temperature=self.temperature if temperature is None else temperature,
            max_tokens=max_tokens or self.default_max_tokens,
            reasoning_effort=self.reasoning_effort,
            provider=self.provider_id,
        )
        self.usage.add(
            usage.get("model", self.model),
            usage.get("prompt_tokens", 0),
            usage.get("completion_tokens", 0),
        )
        return text or ""

    def _complete_anthropic(self, system: str, user: str, *, max_tokens: int) -> str:
        """Call Claude through the official Anthropic SDK.

        Current Claude models reject `temperature` and fixed thinking budgets, so this
        path uses adaptive thinking with an effort level instead of the OpenAI-compatible
        shim. Thinking tokens count toward max_tokens, so we give generous headroom and
        stream to avoid HTTP timeouts.
        """
        import anthropic

        client = anthropic.Anthropic(api_key=self.api_key or os.environ.get("ANTHROPIC_API_KEY") or None)
        model = self.model.removeprefix("anthropic/")
        effort = {"low": "low", "medium": "medium", "high": "high"}.get(self.reasoning_effort or "", "medium")
        kwargs: dict[str, Any] = dict(
            model=model,
            max_tokens=max(max_tokens * 4, 32000),
            messages=[{"role": "user", "content": user}],
        )
        if system:
            kwargs["system"] = system
        legacy = any(t in model for t in ("-3-", "-4-5", "4-1", "claude-3"))
        if not legacy:
            kwargs["thinking"] = {"type": "adaptive"}
            kwargs["output_config"] = {"effort": effort}
        # Server-side refusal fallback (Claude API only; Haiku has no fallback).
        use_fallback = any(t in model for t in ("opus-5", "sonnet-5-5", "fable"))

        def _run(with_fallback: bool):
            extra = {}
            if with_fallback:
                extra = dict(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
            with client.beta.messages.stream(**kwargs, **extra) as stream:
                return stream.get_final_message()

        try:
            msg = _run(use_fallback)
        except anthropic.BadRequestError as exc:
            if use_fallback and "fallback" in str(exc).lower():
                msg = _run(False)
            else:
                raise
        self.usage.add(model, msg.usage.input_tokens or 0, msg.usage.output_tokens or 0)
        if msg.stop_reason == "refusal":
            return ""
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")

    def _complete_ollama(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
    ) -> str:
        base_url = (self.base_url or os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{base_url}/api/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(f"Ollama request failed ({exc.code}): {details}") from exc
        except Exception as exc:
            raise RuntimeError(
                f"Ollama is not reachable at {base_url}. Start Ollama locally, "
                "or use a reachable Ollama-compatible endpoint."
            ) from exc

        prompt_tokens = int(data.get("prompt_eval_count") or 0)
        completion_tokens = int(data.get("eval_count") or 0)
        self.usage.add(self.model, prompt_tokens, completion_tokens)
        message = data.get("message") or {}
        return str(message.get("content") or data.get("response") or "")

    def _complete_local(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float | None,
    ) -> str:
        """OpenAI-compatible call to a local server / exo cluster."""
        lm, ep = self.local_model, self.local_endpoint
        assert lm is not None and ep is not None
        payload: dict[str, Any] = {
            "model": lm.model_id,
            "messages": messages,
            "stream": False,
            # Reasoning models spend output tokens thinking; never go below the profile floor.
            "max_tokens": max(int(max_tokens), int(lm.max_output_tokens or 0)),
        }
        # Profile temperature wins; with none set, the server's per-model sampling
        # defaults apply (thinking models are tuned for them).
        if lm.temperature is not None:
            payload["temperature"] = lm.temperature
        effort = lm.reasoning_effort or self.reasoning_effort
        if effort:
            payload["reasoning_effort"] = effort
        payload.update(lm.extra_body or {})

        headers = {"Content-Type": "application/json"}
        if ep.api_key:
            headers["Authorization"] = f"Bearer {ep.api_key}"
        req = urllib.request.Request(
            f"{ep.v1}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with _local_slot(ep.v1, lm.model_id, lm.max_parallel):
            try:
                with urllib.request.urlopen(req, timeout=max(60, int(lm.timeout_s))) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
            except urllib.error.HTTPError as exc:
                details = exc.read().decode("utf-8", errors="replace")[:500]
                hint = ""
                if exc.code in (404, 400) and ep.kind == "exo":
                    hint = " Is the model loaded on the cluster? Load it in Manage local models."
                raise RuntimeError(f"{ep.name} request failed ({exc.code}): {details}{hint}") from exc
            except TimeoutError as exc:
                raise RuntimeError(
                    f"{lm.label} did not answer within {lm.timeout_s}s. Raise the timeout "
                    "in Manage local models, or pick a faster model."
                ) from exc
            except urllib.error.URLError as exc:
                raise RuntimeError(
                    f"{ep.name} is not reachable at {ep.v1}. Start the server (for exo: open the EXO app)."
                ) from exc

        usage = data.get("usage") or {}
        self.usage.add(f"local:{lm.model_id}", int(usage.get("prompt_tokens") or 0),
                       int(usage.get("completion_tokens") or 0))
        choices = data.get("choices") or [{}]
        message = choices[0].get("message") or {}
        raw = str(message.get("content") or "")
        dump_dir = os.environ.get("PAIPER_DEBUG_RAW_DIR")
        if dump_dir:  # opt-in: keep raw local-model replies for debugging
            import time as _t

            os.makedirs(dump_dir, exist_ok=True)
            with open(os.path.join(dump_dir, f"{_t.time():.3f}.json"), "w") as fh:
                json.dump({"request_tail": messages[-1]["content"][-300:], "raw": raw,
                           "finish": choices[0].get("finish_reason"), "usage": usage}, fh)
        return strip_reasoning(raw)

    # ── JSON call with repair retry ───────────────────────────────────────────
    def json(
        self,
        system: str,
        user: str,
        *,
        expected: type = dict,
        max_tokens: int | None = None,
    ) -> Any | None:
        raw = self.complete(system, user, max_tokens=max_tokens)
        parsed = safe_json(raw, expected=expected)
        if parsed is not None:
            return parsed

        # One repair attempt: hand the model its own broken output back.
        repair_sys = "You convert text into STRICT, valid JSON. Output ONLY JSON, no prose, no code fences."
        kind = "object" if expected is dict else "array"
        repair_user = (
            f"The following should be a single JSON {kind} but is malformed or wrapped in prose. "
            f"Return ONLY the corrected JSON {kind}.\n\n{raw[:12000]}"
        )
        raw2 = self.complete(repair_sys, repair_user, max_tokens=max_tokens)
        return safe_json(raw2, expected=expected)
