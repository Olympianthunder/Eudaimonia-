"""Run one synthetic, zero-cloud inference check against loopback Ollama."""

import argparse
import http.client
import json
import re
from time import perf_counter
from typing import Any, Dict, Tuple

MARKER = "EUDAIMONIA_OK"
PROMPT = "Reply with exactly EUDAIMONIA_OK and nothing else."
MAX_BODY = 64 * 1024


def _request(path: str, body: Dict[str, Any], timeout: float) -> Tuple[Any, Dict[str, Any]]:
    # No proxy/env URL, redirect handling, alternate host, or cloud fallback.
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        connection.request("POST", path, json.dumps(body),
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            return None, {"error": "http_status", "status": response.status}
        payload = response.read(MAX_BODY + 1)
        if len(payload) > MAX_BODY:
            return None, {"error": "response_too_large"}
        return json.loads(payload), {}
    except (OSError, http.client.HTTPException, ValueError):
        return None, {"error": "unavailable_or_invalid_response"}
    finally:
        connection.close()


def check(model: str, timeout: float) -> Tuple[Dict[str, Any], int]:
    report: Dict[str, Any] = {"check": "local_ollama_smoke", "model": model, "ok": False}
    request = {
        "model": model,
        "prompt": PROMPT,
        "stream": False,
        "keep_alive": 0,
        "options": {"temperature": 0, "num_predict": 16, "num_ctx": 1024},
    }
    metadata, error = _request("/api/show", {"model": model}, timeout)
    if error:
        return {**report, **error, "stage": "inspect_model"}, 2
    if not isinstance(metadata, dict) or metadata.get("remote_host") or metadata.get("remote_model"):
        return {**report, "error": "not_a_verified_local_model"}, 2
    model_info = metadata.get("model_info")
    if not isinstance(model_info, dict) or not model_info.get("general.architecture"):
        return {**report, "error": "missing_local_model_metadata"}, 2

    start = perf_counter()
    result, error = _request("/api/generate", request, timeout)
    if error:
        return {**report, **error, "stage": "generate"}, 2
    if not isinstance(result, dict) or result.get("done") is not True:
        return {**report, "error": "incomplete_response"}, 2
    if result.get("model") != model:
        return {**report, "error": "unexpected_model"}, 2
    answer = result.get("response")
    tokens = result.get("eval_count")
    if not isinstance(answer, str) or type(tokens) is not int or tokens < 1:
        return {**report, "error": "missing_generation_evidence"}, 2
    ok = answer.strip() == MARKER
    report.update(ok=ok, generated_tokens=tokens,
                  elapsed_ms=round((perf_counter() - start) * 1000))
    duration = result.get("eval_duration")
    if type(duration) is int and duration > 0:
        report["decode_tokens_per_second"] = round(tokens * 1e9 / duration, 2)
    if not ok:
        report["error"] = "marker_mismatch"
    return report, 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", help="Explicit installed local model tag, e.g. llama3.2:latest")
    parser.add_argument("--timeout", type=float, default=30.0, help="Socket timeout in seconds")
    args = parser.parse_args()
    # Restrict to simple local names, not remote namespaces or Ollama cloud tags.
    if (not re.fullmatch(r"[a-zA-Z0-9_.-]+:[a-zA-Z0-9_.-]+", args.model)
            or args.model.lower().endswith(("-cloud", ":cloud"))):
        parser.error("specify a simple local model with an explicit tag (name:tag)")
    if not 0 < args.timeout <= 60:
        parser.error("timeout must be greater than 0 and at most 60 seconds")
    result, exit_code = check(args.model, args.timeout)
    print(json.dumps(result, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
