# ProofGuard

ProofGuard checks bounded business-logic examples using Z3 and concrete Deno execution. It supports specific function shapes for finance transfers, subscription quotas and expiration, and order transitions.

## Setup

Install Python 3.11 or later and Deno. From the repository root in PowerShell, run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pytest.exe -v
```

## Examples

```powershell
.\.venv\Scripts\python.exe -m services.verifier_api.app.spike_cli benchmarks/dev/finance_01_negative_transfer.ts
.\.venv\Scripts\python.exe -m services.verifier_api.app.spike_cli benchmarks/dev/subscription_01_expired_plan.ts
.\.venv\Scripts\python.exe -m services.verifier_api.app.spike_cli benchmarks/dev/order_01_cancelled_to_refunded.ts
```

The CLI detects the supported function shape. An optional `--domain finance|subscription|order_state` selects a checker explicitly. Reports include proposed source and a Vitest string when a bounded recheck and two concrete positive examples pass. The command does not modify the example.

## Limits

The checkers model a small subset of TypeScript expressions and conditionals. They do not implement a generic SSA compiler. Subscription checks cover integer quotas, plan tiers, and expiration days. Workspace matching is outside the implemented model.

Finance uses exact real arithmetic in Z3 and does not model JavaScript floating-point rounding. Quota and day values are bounded integers. Deno checks ordinary local examples; the runner is not a hardened sandbox.

The independent validation cases in `benchmarks/validation/` received syntax checks only. Do not tune against them before the designated evaluation milestone.

See `EVIDENCE_PACK/daily_ledger.md` for recorded results.


## HTTP backend

Run the API from the repository root

```powershell
.\.venv\Scripts\python.exe -m uvicorn services.verifier_api.app.main:app --host 127.0.0.1 --port 8000
```

- `GET /api/health` reports the available domains and Deno readiness.
- `GET /api/presets` returns the three bundled examples and their source.
- `POST /api/verify` accepts `code` and an optional `domain`. Successful reports include an `X-Cache` header.
- `POST /api/verify/stream` returns server-sent events for parsing, solving, concrete confirmation, patch verification, and completion. Cache hits and shared in-flight requests use their own events.

The API accepts the bundled examples and a small set of known business-rule edits, including their corrected variants. Formatting and comments may differ. It runs the matching local example and returns its proposed source in the bundled formatting. Other snippets receive an `UNSUPPORTED_CONSTRUCT` report.

Boundary checks are unavailable. Setting `include_fuzzer` or `include_edge_checks` to true returns HTTP 501. The API limits concurrent verification jobs to two, rejects code over 15 KiB, and caches successful reports in memory.

## Using ProofGuard inside Codex (MCP)

The stdio server exposes the same bounded verifier used by the HTTP API. It accepts the bundled examples and the supported business-rule variants described above.

1. Install Python 3.11+, Deno, and the repository dependencies using the setup commands above. Ensure `deno` is on PATH or alongside the virtual environment's Python executable.
2. Open `scripts/mcp_config_example.toml` and replace both absolute paths with the paths on your machine.
3. Copy its `[mcp_servers.proofguard]` table into `~/.codex/config.toml`. Keep any existing configuration tables.
4. Restart Codex and use `codex mcp list` to confirm the server is configured. Ask Codex to call `check_proofguard_health` and `list_proofguard_presets`.

The server launches directly from its absolute script path and works from any working directory. Diagnostics go to stderr. Its stdout carries MCP JSON-RPC messages.

## Benchmark baseline

Run from the repository root with the virtual environment active and Deno available on PATH.

~~~powershell
python benchmarks/run_eval.py
~~~

The runner evaluates the existing domain verifiers against the labels in [benchmarks/manifest.json](benchmarks/manifest.json). It writes [the per-case results](EVIDENCE_PACK/benchmark_results.json) and [the summary](EVIDENCE_PACK/benchmark_summary.md). It exits nonzero for false positives or evaluation errors. Unsupported and inconclusive cases are reported as abstentions. A zero false-positive rate does not establish coverage when valid cases were unsupported.

## Container deployment

Build and run the single-service image locally.

~~~powershell
docker build -t proofguard .
docker run --rm -p 8000:8000 proofguard
~~~

Open http://localhost:8000. The production UI uses the API's origin by default. Render can use the repository's `render.yaml` blueprint and `/api/health` health check.
