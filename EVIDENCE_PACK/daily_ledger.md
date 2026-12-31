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

## 2026-12-31 — Day 2 partial business-logic checks

- Model — Codex; reasoning effort was not reported.
- Architect — Kept finance, subscription quota/expiration, and order transition checks in separate bounded models.
- Implement — Added quota and order examples, Z3 checks, concrete Deno confirmation, proposed guards, CLI domain selection, and 15 independent validation files.
- Test — All 45 tests passed. Both the quota and order examples returned confirmed counterexamples, and proposed guards passed bounded rechecks and two concrete positive examples each. TypeScript syntax check passed for 15/15 validation files. No solver was run against the validation set.
- Scope — Workspace matching and a generic Mini-SSA compiler remain unimplemented. The subscription example is named `subscription_01_expired_plan.ts`. The Deno probes are ordinary local examples.

Exact pytest output

~~~text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
collecting ... collected 45 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  2%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  4%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  6%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  8%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [ 11%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [ 15%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [ 17%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [ 20%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [ 22%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [ 24%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 26%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 28%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 31%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 33%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 35%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 37%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 40%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 42%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 44%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 46%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 48%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 51%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 53%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 55%]
tests/test_models.py::test_report_round_trip PASSED                      [ 57%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 60%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 62%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 64%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 66%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 68%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 71%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 73%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 75%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 77%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 80%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 82%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 84%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 86%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 88%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 91%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 93%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 95%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 97%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================= 45 passed in 28.87s =============================
~~~

No commit or push was made.
