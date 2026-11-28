"""Checks for the model client and the AI entry points.

The transport is the one place every model call goes through, and the
response rule is the single most breakable thing in the pipeline: the
endpoint returns the answer in `content` and its chain of thought in
`reasoning_content`, so a client that concatenates them hands the parser the
answer twice, once buried in its own working-out (notes row 10).

Everything here runs without a network call except the opt-in live smoke
test at the bottom, which needs `TI_AI_LIVE=1`.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.ai import client  # noqa: E402  (needs the path insert above)

# A response captured from the live endpoint (notes row 30): both fields
# present, `content` holding the answer and `reasoning_content` holding ~112
# characters of working-out.
LIVE_SHAPED_RESPONSE = {
    "id": "chatcmpl-1",
    "object": "chat.completion",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": '{"ok":true}',
                "reasoning_content": (
                    "We need to output a JSON object with ok true. "
                ),
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {
        "prompt_tokens": 61,
        "completion_tokens": 38,
        "total_tokens": 99,
    },
}


class FakeResponse:
    def __init__(self, payload=None, status_code: int = 200, text: str = ""):
        self._payload = payload
        self.status_code = status_code
        self.text = text or ""

    def json(self):
        if self._payload is None:
            raise ValueError("no json body")
        return self._payload


class Recorder:
    """Stands in for requests.post/get and records what it was given."""

    def __init__(self, response):
        self.response = response
        self.calls: list[dict] = []

    def __call__(self, url, **kwargs):
        self.calls.append({"url": url, **kwargs})
        return self.response


@pytest.mark.parametrize(
    "given, expected",
    [
        ("https://host", "https://host/v1/chat/completions"),
        ("https://host/v1", "https://host/v1/chat/completions"),
        ("https://host/", "https://host/v1/chat/completions"),
        (
            "https://host/v1/chat/completions",
            "https://host/v1/chat/completions",
        ),
    ],
)
def test_chat_url_accepts_host_root_or_full_url(given, expected, monkeypatch):
    """Three URL forms people actually type must all resolve to one endpoint.

    The old client appended `/api/generate` to whatever it was handed, which
    produced a 404 against an OpenAI-compatible server (notes row 11).
    """
    monkeypatch.delenv(client.ENV_BASE_URL, raising=False)
    assert client.chat_url(given, config={}) == expected


def test_chat_sends_the_openai_shape(monkeypatch):
    """The request body must be the OpenAI chat-completions shape."""
    monkeypatch.delenv(client.ENV_BASE_URL, raising=False)
    monkeypatch.delenv(client.ENV_MODEL, raising=False)
    monkeypatch.delenv(client.ENV_API_KEY, raising=False)
    recorder = Recorder(FakeResponse(LIVE_SHAPED_RESPONSE))

    text = client.chat(
        "hello",
        base_url="https://host",
        model="some-model",
        temperature=0.25,
        max_tokens=64,
        config={},
        post=recorder,
    )

    assert text == '{"ok":true}'
    call = recorder.calls[0]
    assert call["url"] == "https://host/v1/chat/completions"
    assert "api/generate" not in call["url"]
    assert call["json"] == {
        "model": "some-model",
        "messages": [{"role": "user", "content": "hello"}],
        "temperature": 0.25,
        "max_tokens": 64,
    }
    assert "Authorization" not in call["headers"]


def test_chat_reads_content_and_ignores_reasoning_content():
    """The answer is `content`; `reasoning_content` is never a fallback.

    This is the whole reason the client exists as one module (notes row 10).
    """
    text = client.extract_content(LIVE_SHAPED_RESPONSE)
    assert text == '{"ok":true}'
    assert "We need to output" not in text


def test_chat_refuses_a_reasoning_only_response():
    """Empty `content` is an error, not an invitation to use the reasoning.

    A parser that falls back here would hand the JSON extractor the model's
    working-out and, sooner or later, extract the wrong object from it.
    """
    payload = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "",
                    "reasoning_content": "let me think about it",
                }
            }
        ]
    }
    with pytest.raises(client.ModelError) as err:
        client.extract_content(payload)
    message = str(err.value)
    assert "empty" in message
    assert "reasoning_content" in message


def test_chat_reports_http_errors_with_status():
    """A 4xx/5xx must name the endpoint and the status, not fail silently."""
    recorder = Recorder(
        FakeResponse(None, status_code=500, text="boom")
    )
    with pytest.raises(client.ModelError) as err:
        client.chat("x", base_url="https://host", config={}, post=recorder)
    assert "HTTP 500" in str(err.value)
    assert "https://host/v1/chat/completions" in str(err.value)


def test_list_models_returns_ids():
    recorder = Recorder(
        FakeResponse(
            {"object": "list", "data": [{"id": "a"}, {"id": "b"}]}
        )
    )
    models = client.list_models(
        "https://host", config={}, get=recorder
    )
    assert models == ["a", "b"]
    assert recorder.calls[0]["url"] == "https://host/v1/models"


def test_config_precedence_argument_then_env_then_file(tmp_path, monkeypatch):
    """Most specific wins: argument, environment, config file, default.

    `llm-config.yml` was never read by anything before v1.5.0, so it could
    (and did) name a model that does not exist. Making it a real rung of the
    chain is only useful if the order is fixed and tested.
    """
    cfg_file = tmp_path / "llm-config.yml"
    cfg_file.write_text(
        "base_url: https://from-file\nmodel: model-from-file\n",
        encoding="utf-8",
    )
    config = client.load_config(str(cfg_file))
    assert config["model"] == "model-from-file"

    monkeypatch.setenv(client.ENV_MODEL, "model-from-env")
    assert client.resolve_model(None, config) == "model-from-env"
    assert client.resolve_model("model-explicit", config) == "model-explicit"

    monkeypatch.delenv(client.ENV_MODEL)
    assert client.resolve_model(None, config) == "model-from-file"
    assert client.resolve_model(None, {}) == client.DEFAULT_MODEL

    monkeypatch.setenv(client.ENV_BASE_URL, "https://from-env")
    assert client.resolve_base_url(None, config) == "https://from-env"
    assert client.resolve_base_url("https://explicit", config) == (
        "https://explicit"
    )


def test_repo_config_names_the_live_endpoint():
    """`llm-config.yml` must name the endpoint and model this project uses.

    Guards the drift this phase fixed: the file sat for years naming
    `gemma2:2b` on a local Ollama that has no models pulled, so anyone
    reading it was told to target a model that cannot answer (notes row 11).
    """
    config = client.load_config()
    assert config, "scripts/ai/llm-config.yml is missing or unreadable"
    assert client.resolve_base_url(None, config) == client.DEFAULT_BASE_URL
    assert client.resolve_model(None, config) == client.DEFAULT_MODEL


def test_the_default_model_has_a_profile():
    """A default without a profile runs a 16K model on 24K/xhigh settings.

    The two models differ by 16x in context; falling back to the generic
    defaults because the id has no `profiles:` entry truncates Inkling's
    output rather than raising anything (notes rows 50, 55).
    """
    config = client.load_config()
    assert config["model"] in config["profiles"], \
        "the default model must carry measured settings"


@pytest.mark.parametrize("script", ["worker.py", "swarm.py"])
def test_ai_entry_points_start(script):
    """The AI scripts must at least import and parse their own flags.

    `tiv ai` runs `python scripts/ai/worker.py`, which puts scripts/ai on
    sys.path; the package import then failed with `No module named
    'scripts'` and the relative-import fallback failed too, so the whole
    pipeline died on line 29 before v1.5.0. A `--help` exit code is the
    cheapest proof that the bootstrap still works.
    """
    proc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "ai" / script), "--help"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert "--base-url" in proc.stdout


def test_ai_runner_imports():
    """`runner.py` is dispatched by `worker.py`, so it must import cleanly."""
    proc = subprocess.run(
        [sys.executable, "-c", "import scripts.ai.runner"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]


@pytest.mark.requires_llm
def test_live_endpoint_answers_with_content():
    """Opt-in: one real call, to prove the wiring against the real server.

    Skipped unless `TI_AI_LIVE=1`, because the suite must stay runnable
    offline; the unit checks above already pin the request and parse rules.
    """
    if os.environ.get("TI_AI_LIVE") != "1":
        pytest.skip("set TI_AI_LIVE=1 to run the live endpoint check")
    models = client.list_models(timeout=20)
    assert client.DEFAULT_MODEL in models, (
        f"{client.DEFAULT_MODEL} is not served; endpoint has {models}"
    )
    text = client.chat(
        'Reply with exactly: {"ok":true}',
        temperature=0.1,
        max_tokens=64,
        timeout=180,
    )
    assert "ok" in text
    assert "api/generate" not in client.chat_url()
