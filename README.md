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
