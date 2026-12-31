# AGENTS.md — ProofGuard Engineering Guide

## 1. Project Overview

**ProofGuard** is a formal property verifier and automated unit-test generator for pure TypeScript business logic. It combines AST parsing, mathematical constraints, and concrete TypeScript execution to examine business rules, confirm observed results, and evaluate proposed validation changes.

### Target business logic domains

1. **Accounting & Pricing Math** — Balance conservation, positive transfer amounts, non-negative balances, and discount bounds.
2. **Subscription & Quota Eligibility** — Plan tier rules, seat and usage limits, and plan expiration dates. Workspace matching is outside the project scope.
3. **Order Lifecycle Transitions** — Immutable terminal states and valid state progression.

## 2. Stack and Structure

Use Python 3.11+, Pydantic, Z3, tree-sitter, tree-sitter-typescript, pytest, and Deno. Keep the verifier in `services/verifier_api/`, TypeScript execution helpers in `services/sandbox_runner/`, examples in `benchmarks/dev/`, and independent validation cases in `benchmarks/validation/`.

Reserve `apps/web/` and `services/mcp_server/` for later milestones. Record evidence in `EVIDENCE_PACK/daily_ledger.md`.

## 3. Engineering Standards

- Use `COUNTEREXAMPLE_PROVEN` only when Deno confirms the modeled failing input.
- Use `VERIFIED_BOUNDED` only when preconditions are satisfiable, the violation query is unsatisfiable, and concrete reference checks pass.
- Report solver timeouts or unknown results as `INCONCLUSIVE_SOLVER_UNKNOWN`.
- Report unmodeled syntax as `UNSUPPORTED_CONSTRUCT`.
- Run Z3 in a spawned worker with a fresh context and a five-second timeout. Use top-level picklable targets and guarded entrypoints.
- Bound numeric inputs and document the treatment of fractional values and JavaScript number semantics.
- Use UTF-8 for file and subprocess I/O. Close temporary files before invoking Deno and clean them up after execution.
- Record the failing input, proposed change, recheck result, and valid reference examples.

## 4. Testing and Evidence

Run `pytest -v` before committing. Record exact output and relevant findings in the daily ledger. Keep the independent validation suite separate from development examples and leave it unexamined until its evaluation milestone.


## Day 8 progress

- Added a custom TypeScript workspace with file selection, editable invariants, and streamed verification results.
- Custom rules use bounded boolean expressions over `input`, `result`, and `accepted`. Rules apply to accepted results.
- The custom API supports JSON and multipart TypeScript files. Other languages remain unsupported.
- Simple proposed guards are returned only after bounded re-verification and concrete checks.

## Day 9 progress

- Added public GitHub TypeScript URL loading to the custom workspace and reused multipart verification for loaded files.
- GitHub loads accept blob and raw URLs, UTF-8 files up to 50 KiB, and a ten-second download deadline.
- Custom verification uses `VERIFIER_TIMEOUT_SECONDS` with a default of ten seconds. Streamed timeouts report an inconclusive result.
