from pathlib import Path
import os
import subprocess
import sys

from evals.core import run_evals

ROOT = Path(__file__).resolve().parents[1]


def test_smoke_command_uses_offline_router_even_when_openai_is_selected():
    result = subprocess.run(
        [sys.executable, "-m", "evals.core.run_evals", "--smoke"],
        cwd=ROOT, env={**os.environ, "ROUTER": "openai", "OPENAI_API_KEY": ""},
        capture_output=True, text=True, check=True,
    )
    assert '"check": "router_smoke"' in result.stdout
    assert '"passed": 2' in result.stdout


def test_live_command_fails_without_provider_configuration():
    result = subprocess.run(
        [sys.executable, "-m", "evals.core.run_evals"],
        cwd=ROOT, env={**os.environ, "ROUTER": "openai", "OPENAI_API_KEY": ""},
        capture_output=True, text=True,
    )
    assert result.returncode == 2
    assert "Live eval requires" in result.stderr


def test_live_eval_routes_to_openai_provider_and_fails_wrong_answers(monkeypatch):
    monkeypatch.setenv("ROUTER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "unused-by-test")
    received = []

    def wrong_answer(prompt, model=None):
        received.append(prompt)
        return {"text": "wrong answer", "usage": {"model": "fake-test-model"}}

    monkeypatch.setattr("svc.providers.openai_provider.chat_complete", wrong_answer)
    assert run_evals.run(smoke=False) == 1
    assert len(received) == 2


def test_live_eval_rejects_stub_even_if_answer_matches(monkeypatch):
    monkeypatch.setenv("ROUTER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "unused-by-test")
    monkeypatch.setattr(
        run_evals, "call_model",
        lambda *args, **kwargs: {"text": "221", "usage": {"model": "stub"}},
    )
    assert run_evals.run(smoke=False) == 1
