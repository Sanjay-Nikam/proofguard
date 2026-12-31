# ProofGuard

ProofGuard is a planned verifier for pure TypeScript business logic. This repository currently contains the initial monorepo layout and report schemas.

## Planned verification pipeline

1. Parse the TypeScript and identify the supported function structure.
2. Model the business invariants with Z3.
3. Confirm candidate counterexamples using concrete execution.
4. Evaluate a proposed patch against the invariants and liveness examples.

The executable verification pipeline is not implemented yet. The schemas and their tests do not establish that a program has been verified.

## Local setup

Use Python 3.11 or later. Deno is also required for the planned concrete execution stage.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pytest.exe -v
```

## Layout

- `services/verifier_api/` contains the report schemas.
- `services/sandbox_runner/`, `services/mcp_server/`, and `apps/web/` reserve space for later work.
- `benchmarks/`, `tests/`, and `scripts/` hold examples, tests, and tooling as development progresses.
- `EVIDENCE_PACK/daily_ledger.md` records completed milestones and test results.
