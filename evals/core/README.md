# Router checks

From the repository root, install dependencies with `python -m pip install -r requirements.txt`.

- `python -m evals.core.run_evals --smoke` runs the real router's stub path offline, even if your shell is configured for a live provider. GitHub PR checks run this command without spending tokens. It checks the router contract, not answer quality.
- `ROUTER=openai python -m evals.core.run_evals` runs the live golden cases. Set `OPENAI_API_KEY` securely in your environment first (and optionally `MODEL`). This makes paid API calls. Missing configuration, a provider error, any failed case, or a stub result returns a nonzero exit status.

Both modes emit JSON Lines, including a final summary on completed runs.
