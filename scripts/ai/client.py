"""OpenAI-compatible client for this project's model endpoint.

Why this module exists: the pipeline used to speak Ollama's *native* API --
`POST /api/generate`, `ollama run` as a fallback, `ollama list` to probe.
The endpoint the project actually uses is OpenAI-compatible only (notes
rows 9-11): there is no `/api/generate` route, and the `ollama` CLI has no
models pulled, so both old paths were dead code that failed at the first
call. Every request now goes through one transport here, so the request
shape and the response rule live in exactly one place.

Two measured facts shape the code:

* `choices[0].message.content` holds the answer;
  `choices[0].message.reasoning_content` holds the model's chain of
  thought. They are separate fields and this client reads only the first.
  Concatenating them yields the answer twice, once buried in its own
  working-out (notes row 10).
* The endpoint exposes one usable model, `qwen3.8-flash-next-iq3_s`
  (owned_by `strata`); notes row 30.

Configuration resolves in a fixed order, most specific first:
explicit argument, then environment variable, then `llm-config.yml`, then
the built-in default.
"""

from __future__ import annotations

import os
from typing import Any, Callable, Optional

import requests

DEFAULT_BASE_URL = "https://ai.skytech.dk"
# The model the backend actually serves (notes rows 47, 55). The old
# `qwen3.8-flash-next-iq3_s` is a proxy alias: while Inkling is loaded it
# answers HTTP 500 in 0.0 s, so anything falling through to this constant
# fails instantly rather than slowly.
DEFAULT_MODEL = "inkling-2-mini-sq-10"
DEFAULT_TIMEOUT = 300

ENV_BASE_URL = "TI_AI_BASE_URL"
ENV_MODEL = "TI_AI_MODEL"
ENV_API_KEY = "TI_AI_API_KEY"

# scripts/ai/llm-config.yml, used when nothing more specific is given.
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "llm-config.yml")


class ModelError(RuntimeError):
    """A model call failed, or returned something unusable."""


def load_config(path: Optional[str] = None) -> dict[str, Any]:
    """Read `llm-config.yml`, returning `{}` when it is absent.

    The file existed for years without ever being read by any code, so it
    documented a model that could not be reached. It is now the third rung
    of the precedence chain rather than decoration.
    """
    path = path or CONFIG_PATH
    if not os.path.exists(path):
        return {}
    try:
        import yaml
    except ImportError:  # pragma: no cover - PyYAML is in requirements
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            loaded = yaml.safe_load(handle) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _pick(explicit: Optional[str], env: str, config: dict, key: str, default: str) -> str:
    """Most specific wins: argument, environment, config file, default."""
    if explicit:
        return explicit
    from_env = os.environ.get(env)
    if from_env:
        return from_env
    from_config = config.get(key)
    if isinstance(from_config, str) and from_config:
        return from_config
    return default


def resolve_base_url(
    base_url: Optional[str] = None, config: Optional[dict] = None
) -> str:
    return _pick(
        base_url,
        ENV_BASE_URL,
        config if config is not None else load_config(),
        "base_url",
        DEFAULT_BASE_URL,
    )


def resolve_model(model: Optional[str] = None, config: Optional[dict] = None) -> str:
    return _pick(
        model,
        ENV_MODEL,
        config if config is not None else load_config(),
        "model",
        DEFAULT_MODEL,
    )


def profile_for(model: str | None = None,
                config: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Per-model defaults from `llm-config.yml` (`profiles:`), or `{}`.

    Reasons this exists rather than three flags per run: the two models differ
    in thinking level and context window (xhigh / 256K against low / 16K),
    and a run that forgets one produces either truncated output or a
    40-minute silence. Resolving it from the model id means the right setting
    travels with the model (notes row 50).
    """
    config = config if config is not None else load_config()
    name = model or resolve_model(None, config)
    profiles = config.get("profiles") or {}
    if name in profiles:
        return dict(profiles[name] or {})
    for key, value in profiles.items():
        # Tolerate a re-tagged model: `inkling-2-mini-sq-10` vs
        # `inkling-2-mini-gsq-rco-iq3_s` differ in the middle, not the stem.
        if key.split("-")[:3] == name.split("-")[:3]:
            return dict(value or {})
    return {}


def _endpoint(base_url: str, tail: str) -> str:
    """Accept a host, a `/v1` root, or a full URL; return the full URL.

    The old code appended `/api/generate` to whatever it was given, which
    silently produced a 404 against an OpenAI-compatible server. Accepting
    the three forms people actually type removes a class of "it just does
    not answer" confusion.
    """
    url = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    if url.endswith(tail):
        return url
    if url.endswith("/v1"):
        return f"{url}/{tail}"
    return f"{url}/v1/{tail}"


def chat_url(base_url: Optional[str] = None, config: Optional[dict] = None) -> str:
    return _endpoint(resolve_base_url(base_url, config), "chat/completions")


def models_url(base_url: Optional[str] = None, config: Optional[dict] = None) -> str:
    return _endpoint(resolve_base_url(base_url, config), "models")


def extract_content(payload: dict[str, Any]) -> str:
    """Return the answer from an OpenAI-compatible response.

    Reads `choices[0].message.content` and nothing else. `reasoning_content`
    is the model's chain of thought: usable for debugging, wrong as an
    answer, and never a fallback (notes row 10).
    """
    try:
        message = payload["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ModelError(
            f"response has no choices[0].message: {str(payload)[:200]}"
        ) from exc
    content = message.get("content") or ""
    if not content.strip():
        reasoning = len(message.get("reasoning_content") or "")
        raise ModelError(
            "response content was empty"
            + (f" (reasoning_content had {reasoning} chars, which is not the answer)" if reasoning else "")
        )
    return content.strip()


def chat(
    prompt: Optional[str] = None,
    *,
    messages: Optional[list[dict[str, str]]] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    temperature: float = 0.5,
    timeout: int = DEFAULT_TIMEOUT,
    max_tokens: Optional[int] = None,
    reasoning_effort: Optional[str] = None,
    usage_out: Optional[dict] = None,
    api_key: Optional[str] = None,
    config: Optional[dict] = None,
    post: Optional[Callable[..., Any]] = None,
) -> str:
    """Send one prompt and return the answer text.

    `post` exists so tests can assert the request without a network call;
    production always uses `requests.post`.
    """
    if messages is None:
        if prompt is None:
            raise ModelError("chat() needs either prompt= or messages=")
        messages = [{"role": "user", "content": prompt}]

    config = config if config is not None else load_config()
    url = chat_url(base_url, config)
    payload: dict[str, Any] = {
        "model": resolve_model(model, config),
        "messages": messages,
        "temperature": temperature,
    }
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    if reasoning_effort is not None:
        # Measured: the endpoint accepts this and returns the same output as
        # sending nothing, i.e. the model is already at its configured effort
        # (notes row 43). Sending it explicitly keeps that from silently
        # depending on a server default we cannot see.
        payload["reasoning_effort"] = reasoning_effort

    key = api_key or os.environ.get(ENV_API_KEY)
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    send = post or requests.post
    try:
        response = send(url, json=payload, headers=headers, timeout=timeout)
    except Exception as exc:  # requests raises several unrelated classes
        raise ModelError(f"POST {url} failed: {exc}") from exc

    status = getattr(response, "status_code", 200)
    if status >= 400:
        body = getattr(response, "text", "")
        raise ModelError(f"POST {url} returned HTTP {status}: {str(body)[:300]}")
    try:
        payload_out = response.json()
    except Exception as exc:
        raise ModelError(f"POST {url} returned non-JSON: {exc}") from exc
    if usage_out is not None:
        # Recording usage is how a run explains its own latency: a 12k-token
        # reasoning pass is a different thing from a slow network, and only
        # the token counts tell them apart (notes row 45).
        usage_out.update(payload_out.get("usage") or {})
    return extract_content(payload_out)


def list_models(
    base_url: Optional[str] = None,
    *,
    timeout: int = 20,
    config: Optional[dict] = None,
    get: Optional[Callable[..., Any]] = None,
) -> list[str]:
    """Return the model ids the endpoint currently serves."""
    config = config if config is not None else load_config()
    url = models_url(base_url, config)
    fetch = get or requests.get
    try:
        response = fetch(url, timeout=timeout)
    except Exception as exc:
        raise ModelError(f"GET {url} failed: {exc}") from exc
    status = getattr(response, "status_code", 200)
    if status >= 400:
        raise ModelError(f"GET {url} returned HTTP {status}")
    try:
        data = response.json().get("data") or []
    except Exception as exc:
        raise ModelError(f"GET {url} returned non-JSON: {exc}") from exc
    return [m.get("id") for m in data if isinstance(m, dict) and m.get("id")]
