# Router checks

From the repository root, install dependencies with `python -m pip install -r requirements.txt`.

- `python -m evals.core.run_evals --smoke` runs the real router's stub path offline, even if your shell is configured for a live provider. GitHub PR checks run this command without spending tokens. It checks the router contract, not answer quality.
- `ROUTER=openai python -m evals.core.run_evals` runs the live golden cases. Set `OPENAI_API_KEY` securely in your environment first (and optionally `MODEL`). This makes paid API calls. Missing configuration, a provider error, any failed case, or a stub result returns a nonzero exit status.

Both modes emit JSON Lines, including a final summary on completed runs.

## Apple Silicon or other local Ollama host

On a machine already running Ollama, select a model that is installed locally and is not in use by another workload:

```sh
python -m evals.core.local_ollama_smoke llama3.2:latest
```

This makes one bounded synthetic inference request to `127.0.0.1:11434`. It reports
the model, generated-token count, wall time, and decode rate if available. The
request does not install a model, read user data, or use the cloud router. It asks
Ollama to unload the model after the request, so don't run it against a model
serving another workload. Exit status 0 requires the expected marker and evidence
of generation; 1 indicates the model returned a different answer, and 2 indicates
a configuration, service, or response error. This checks that a model can
generate locally, not production routing, sustained throughput, or model quality.
