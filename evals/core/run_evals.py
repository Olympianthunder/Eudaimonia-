"""Run offline router smoke checks or an explicitly configured live golden eval."""

import argparse
import json
import os
import sys
from pathlib import Path
from time import perf_counter

from svc.providers.router import call_model

GOLDEN = Path(__file__).with_name("golden.jsonl")


def run(*, smoke: bool) -> int:
    if not smoke and (
        os.getenv("ROUTER", "").lower() != "openai" or not os.getenv("OPENAI_API_KEY")
    ):
        print(
            "Live eval requires ROUTER=openai and OPENAI_API_KEY; "
            "use --smoke for the offline router contract.",
            file=sys.stderr,
        )
        return 2

    cases = [json.loads(line) for line in GOLDEN.read_text().splitlines() if line.strip()]
    if not cases:
        print("No golden cases found.", file=sys.stderr)
        return 2

    passed = 0
    for case in cases:
        start = perf_counter()
        result = call_model(case["input"], mode=case.get("mode"))
        output = result["text"]
        model = result["usage"]["model"]
        if smoke:
            ok = model == "stub" and output == f"[stubbed router] {case['input']}"
        elif model == "stub" or not model:
            ok = False
        elif "expected" in case:
            ok = output.strip() == case["expected"]
        else:
            ok = case["expected_contains"].casefold() in output.casefold()
        passed += int(ok)
        print(json.dumps({
            "id": case["id"], "ok": ok, "model": model, "output": output,
            "latency_ms": round((perf_counter() - start) * 1000),
        }))
    print(json.dumps({
        "check": "router_smoke" if smoke else "live_golden",
        "passed": passed, "total": len(cases),
    }))
    return int(passed != len(cases))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="Test the real router's offline stub path.")
    args = parser.parse_args()
    if args.smoke:
        # Set this before routing so a developer's live environment cannot incur charges.
        os.environ["ROUTER"] = "stub"
    return run(smoke=args.smoke)


if __name__ == "__main__":
    raise SystemExit(main())
