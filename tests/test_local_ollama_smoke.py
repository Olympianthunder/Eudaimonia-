import io
import json
from http.client import HTTPException

import pytest

from evals.core import local_ollama_smoke as smoke

MODEL = "llama3.2:latest"
VALID = {"done": True, "model": MODEL, "response": "EUDAIMONIA_OK",
         "eval_count": 6, "eval_duration": 200_000_000}


def mock_response(monkeypatch, payload, status=200, metadata=None):
    if metadata is None:
        metadata = {"model_info": {"general.architecture": "llama"}}
    calls = []

    class Response(io.BytesIO):
        pass

    class Connection:
        def __init__(self, host, port, timeout):
            calls.append((host, port, timeout))

        def request(self, method, path, body, headers):
            self.path = path
            calls.append((method, path, json.loads(body)))

        def getresponse(self):
            if self.path == "/api/show":
                response = Response(json.dumps(metadata).encode())
                response.status = 200
            else:
                response = Response(payload)
                response.status = status
            return response

        def close(self):
            calls.append("closed")

    monkeypatch.setattr(smoke.http.client, "HTTPConnection", Connection)
    return calls


def test_success_is_loopback_only_and_reports_generation(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "example.invalid")
    monkeypatch.setenv("HTTP_PROXY", "http://example.invalid")
    calls = mock_response(monkeypatch, json.dumps(VALID).encode())
    report, code = smoke.check(MODEL, 12)
    assert code == 0 and report["ok"]
    assert report["generated_tokens"] == 6
    assert report["decode_tokens_per_second"] == 30
    assert calls[0] == ("127.0.0.1", 11434, 12)
    assert calls[1] == ("POST", "/api/show", {"model": MODEL})
    assert calls[4][:2] == ("POST", "/api/generate")
    assert calls[4][2]["keep_alive"] == 0
    assert calls[-1] == "closed"
    assert "response" not in report


@pytest.mark.parametrize("payload,status,error", [
    (b"", 307, "http_status"),
    (b"x", 200, "unavailable_or_invalid_response"),
    (b"x" * (smoke.MAX_BODY + 1), 200, "response_too_large"),
    (b"{}", 200, "incomplete_response"),
    (json.dumps({**VALID, "model": "stub"}).encode(), 200, "unexpected_model"),
    (json.dumps({**VALID, "eval_count": 0}).encode(), 200, "missing_generation_evidence"),
    (json.dumps({**VALID, "response": "almost"}).encode(), 200, "marker_mismatch"),
])
def test_failures_are_nonzero_and_never_echo_response(monkeypatch, payload, status, error):
    calls = mock_response(monkeypatch, payload, status)
    report, code = smoke.check(MODEL, 12)
    assert code == (1 if error == "marker_mismatch" else 2)
    assert report["error"] == error
    assert len(calls) == 6


def test_missing_server_fails_closed(monkeypatch):
    def fail(*args, **kwargs):
        raise HTTPException("test")
    mock_response(monkeypatch, b"")
    monkeypatch.setattr(smoke.http.client.HTTPConnection, "getresponse", fail)
    report, code = smoke.check(MODEL, 12)
    assert code == 2 and not report["ok"]


@pytest.mark.parametrize("model", ["llama3.2", "qwen:32b-cloud", "ollama.com/test:latest"])
def test_cli_rejects_nonlocal_or_ambiguous_tags(monkeypatch, model):
    monkeypatch.setattr("sys.argv", ["local_ollama_smoke", model])
    with pytest.raises(SystemExit) as exc:
        smoke.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("metadata", [
    {"remote_host": "https://example.invalid", "model_info": {"general.architecture": "llama"}},
    {"remote_model": "hosted:latest"},
    {},
])
def test_cloud_alias_or_missing_local_metadata_never_generates(monkeypatch, metadata):
    calls = mock_response(monkeypatch, b"", metadata=metadata)
    report, code = smoke.check(MODEL, 12)
    assert code == 2 and not report["ok"]
    assert len(calls) == 3
