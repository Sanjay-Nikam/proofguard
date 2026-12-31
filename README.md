# ProofGuard

ProofGuard models bounded TypeScript business arithmetic and checks the model with Z3 and concrete Deno examples. The current implementation supports a small subset of positional `transferFunds` functions with numeric parameters, arithmetic expressions, conditionals, and object returns.

## Run the finance example

From the repository root in PowerShell

```powershell
.\.venv\Scripts\python.exe -m services.verifier_api.app.spike_cli benchmarks/dev/finance_01_negative_transfer.ts
```

The report includes the concrete counterexample, proposed positive-amount guard, bounded recheck, reference examples, and a Vitest test string. The command prints the proposed source without modifying the benchmark.

## Setup and tests

Install Python 3.11 or later and Deno, then run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pytest.exe -v
```

## Model limits

Balances range from 0 to 1e9 and amounts from -1e9 to 1e9. Nonzero amounts have magnitude at least 1e-6. Z3 uses exact real arithmetic, which does not model JavaScript IEEE-754 rounding. The bounded verdict applies to that mathematical model, with concrete confirmation of the selected examples.

The Deno probe runs local modeled examples as ordinary tests. It is not a hardened runner for arbitrary TypeScript. The standalone tagged JSON codec supports special numeric values and undefined values. A general-purpose purity gate and hardened execution harness remain unimplemented.

See `EVIDENCE_PACK/daily_ledger.md` for the recorded test results.
