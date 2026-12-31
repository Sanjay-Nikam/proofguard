# Daily ledger

## 2026-12-31 — Day 1, initial scaffold

- **Model and reasoning effort** — Codex; reasoning effort was not reported.
- **Understand** — Read the supplied engineering constitution and Day 1 request. The starting folder contained an unrelated pizza project and no Git repository.
- **Plan** — Create a separate `ProofGuard` repository and retain the requested Layer 1 directory layout.
- **Architect** — Define report schemas and document the planned four-stage pipeline. The executable verification pipeline remains outstanding.
- **Implement** — Created the repository, virtual environment, pinned dependencies, layout, ignore rules, schemas, and schema tests.
- **Test** — Windows preflight found Git 2.56.0, Python 3.12.10, and Deno 2.9.10. The installed `tree-sitter` and `tree-sitter-typescript` initialized a TypeScript parser using `Parser(Language(ts.language_typescript()))` and parsed a sample without errors. Deno's help lists the requested flags; runtime behavior with those flags was not verified.

Exact `pytest -v` summary

```text
============================== 5 passed in 0.31s ==============================
```

The five tests cover report schemas only. The Day 1 proof-of-life demo, concrete confirmation, patch synthesis, and associated tests have not been implemented or verified. No commit or push was made.

## 2026-12-31 — Day 1 finance arithmetic

- Model — Codex; reasoning effort was not reported.
- Architect — Added a bounded arithmetic model for positional transfer functions and separated parsing, solving, concrete examples, and reporting.
- Implement — Added the finance benchmark, spawned Z3 worker, Deno example probe, guard proposal, report CLI, and tagged JSON codec.
- Test — The CLI confirmed the example with inputs (10, 5, -1), observed balances (11, 4), and rechecked the proposed guard with two positive examples. The bounded recheck returned UNSAT_SAFE.
- Findings — Z3 uses exact real arithmetic rather than JavaScript IEEE-754 rounding. Deno checks are ordinary local examples. The codec test captures a separate console line; a hardened harness and general purity gate are not implemented.

Exact pytest output

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.6.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
collecting ... collected 13 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  7%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [ 15%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [ 23%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [ 30%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [ 38%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 46%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                  [ 53%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                   [ 61%]
tests/test_models.py::test_report_round_trip PASSED                     [ 69%]
tests/test_models.py::test_proven_requires_confirmation PASSED          [ 76%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 84%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 92%]
tests/test_models.py::test_metrics_reject_negative_values PASSED        [100%]

============================= 13 passed in 4.57s ==============================
```

No commit or push was made.
