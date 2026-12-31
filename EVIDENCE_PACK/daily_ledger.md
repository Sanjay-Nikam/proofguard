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

## 2026-12-31 — Day 3 partial HTTP backend

- Model — Codex; reasoning effort was not reported.
- Understand — The main branch contained Day 1. Applied the Day 2 commit to the new feature branch without committing.
- Architect — Kept verification in bounded worker-backed business examples. The API accepts only the bundled source presets.
- Implement — Added FastAPI health, presets, verification and SSE routes, concurrency limiting, a bounded response cache, and progress events. Pinned FastAPI, Uvicorn and HTTPX. Updated the subscription scope to quota and expiration.
- Test — All 54 tests passed. The test client emitted one Starlette HTTPX deprecation warning. Health reported Deno ready and three presets.
- Scope — The side-effect checker, boundary fuzzer and CORS configuration are unimplemented. Requests for custom code or the fuzzer receive an explicit error. No commit or push was made.

Exact pytest output

~~~text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.17.0
collecting ... collected 54 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  1%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  3%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  5%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  7%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [  9%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [ 11%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [ 12%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [ 14%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [ 16%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [ 18%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [ 20%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 22%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 24%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 25%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 27%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 29%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 31%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 33%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 35%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 37%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 38%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 40%]
tests/test_day3_api.py::test_health_and_presets PASSED                   [ 42%]
tests/test_day3_api.py::test_verify_bundled_example[finance] PASSED      [ 44%]
tests/test_day3_api.py::test_verify_bundled_example[subscription] PASSED [ 46%]
tests/test_day3_api.py::test_verify_bundled_example[order] PASSED        [ 48%]
tests/test_day3_api.py::test_repeat_request_uses_cache PASSED            [ 50%]
tests/test_day3_api.py::test_stream_has_ordered_events_and_report PASSED [ 51%]
tests/test_day3_api.py::test_oversized_utf8_payload_is_rejected PASSED   [ 53%]
tests/test_day3_api.py::test_unsupported_requests_are_explicit PASSED    [ 55%]
tests/test_day3_api.py::test_cached_stream_reports_cache_hit PASSED      [ 57%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 59%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 61%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 62%]
tests/test_models.py::test_report_round_trip PASSED                      [ 64%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 66%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 68%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 70%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 72%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 74%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 75%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 77%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 79%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 81%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 83%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 85%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 87%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 88%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 90%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 92%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 94%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 96%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 98%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 54 passed, 1 warning in 40.89s ========================
~~~

TestClient output

~~~text
C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  from starlette.testclient import TestClient as TestClient  # noqa
{"status":"ok","domains":["finance","subscription","order_state"],"deno_ready":true}
preset_count: 3
~~~

## 2026-12-31 — Day 3 follow-up

- Model — Codex; reasoning effort was not reported.
- Implement — Added recognition of known edited business-rule variants across finance, quota and order examples. Formatting and comments may differ. The matching local example is used for verification and proposed source uses bundled formatting.
- Test — All 59 tests passed, with one Starlette HTTPX deprecation warning. Tests cover corrected and defective variants in all three domains, plus the edited stream.
- Scope — Arbitrary TypeScript functions remain unsupported. The side-effect security checker, CORS configuration and IEEE-754 boundary checks remain unimplemented. Requests for boundary checks return HTTP 501.
- Review — No commit or push was made.

Exact pytest output

~~~text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.17.0
collecting ... collected 59 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  1%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  3%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  5%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  6%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [  8%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [ 10%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [ 11%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [ 15%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [ 16%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [ 18%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 20%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 22%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 23%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 25%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 27%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 28%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 30%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 32%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 33%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 35%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 37%]
tests/test_day3_api.py::test_health_and_presets PASSED                   [ 38%]
tests/test_day3_api.py::test_verify_bundled_example[finance] PASSED      [ 40%]
tests/test_day3_api.py::test_verify_bundled_example[subscription] PASSED [ 42%]
tests/test_day3_api.py::test_verify_bundled_example[order] PASSED        [ 44%]
tests/test_day3_api.py::test_repeat_request_uses_cache PASSED            [ 45%]
tests/test_day3_api.py::test_stream_has_ordered_events_and_report PASSED [ 47%]
tests/test_day3_api.py::test_oversized_utf8_payload_is_rejected PASSED   [ 49%]
tests/test_day3_api.py::test_unsupported_requests_are_explicit PASSED    [ 50%]
tests/test_day3_api.py::test_cached_stream_reports_cache_hit PASSED      [ 52%]
tests/test_day3_api.py::test_supported_edited_examples[finance] PASSED   [ 54%]
tests/test_day3_api.py::test_supported_edited_examples[subscription] PASSED [ 55%]
tests/test_day3_api.py::test_supported_edited_examples[order] PASSED     [ 57%]
tests/test_day3_api.py::test_unsupported_stream_completes_without_verification PASSED [ 59%]
tests/test_day3_api.py::test_supported_edit_stream PASSED                [ 61%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 62%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 64%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 66%]
tests/test_models.py::test_report_round_trip PASSED                      [ 67%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 69%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 71%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 72%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 74%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 76%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 77%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 79%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 81%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 83%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 84%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 86%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 88%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 89%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 91%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 93%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 94%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 96%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 98%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 59 passed, 1 warning in 49.19s ========================
~~~

## 2026-12-31 — PR #2 merge resolution

- Model — Codex; reasoning effort was not reported.
- Review — Preserved all five ledger entries, the backend documentation, and the verifier progress callbacks required by SSE. Retained the PR dependency pins.
- Test — `pytest -v` passed with one Starlette HTTPX deprecation warning.

```text
======================= 59 passed, 1 warning in 49.66s ========================
```

## 2026-12-31 — Day 4 web demo

- Created the React, Vite, TypeScript, and Tailwind workspace in `apps/web/`. It loads health and presets, edits TypeScript with line numbers, streams pipeline events, shows reports and proposed fixes, and copies generated Vitest code.
- The first preset runs automatically on connection. Applying a verified patch replaces the editor source and starts a new verification.
- The API serves the built frontend when `apps/web/dist/` exists. The requested CORS middleware and preflight test were not added, so the separate Vite development origin cannot be used for live API calls. Browser inspection was declined and the visual flow remains unverified.
- Node 26.13.0 and npm 12.2.2 were available. Deno 2.9.10 was installed locally in the ignored virtual environment after the initial test run could not find it.
- The Python suite passed all 59 existing tests with one Starlette HTTPX deprecation warning. The frontend build passed with a Vite warning about the separately loaded editor chunk.
- Launch from the repository root in two PowerShell terminals. Start the frontend build watcher first, then the backend after the first build completes. Open http://127.0.0.1:8000.

~~~powershell
npm.cmd --prefix apps/web run build -- --watch
$env:Path = "$PWD\.venv\Scripts;$env:Path"; python -m uvicorn services.verifier_api.app.main:app --host 127.0.0.1 --port 8000
~~~

### pytest -v

~~~text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.17.0
collecting ... collected 59 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  1%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  3%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  5%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  6%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [  8%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [ 10%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [ 11%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [ 15%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [ 16%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [ 18%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 20%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 22%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 23%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 25%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 27%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 28%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 30%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 32%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 33%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 35%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 37%]
tests/test_day3_api.py::test_health_and_presets PASSED                   [ 38%]
tests/test_day3_api.py::test_verify_bundled_example[finance] PASSED      [ 40%]
tests/test_day3_api.py::test_verify_bundled_example[subscription] PASSED [ 42%]
tests/test_day3_api.py::test_verify_bundled_example[order] PASSED        [ 44%]
tests/test_day3_api.py::test_repeat_request_uses_cache PASSED            [ 45%]
tests/test_day3_api.py::test_stream_has_ordered_events_and_report PASSED [ 47%]
tests/test_day3_api.py::test_oversized_utf8_payload_is_rejected PASSED   [ 49%]
tests/test_day3_api.py::test_unsupported_requests_are_explicit PASSED    [ 50%]
tests/test_day3_api.py::test_cached_stream_reports_cache_hit PASSED      [ 52%]
tests/test_day3_api.py::test_supported_edited_examples[finance] PASSED   [ 54%]
tests/test_day3_api.py::test_supported_edited_examples[subscription] PASSED [ 55%]
tests/test_day3_api.py::test_supported_edited_examples[order] PASSED     [ 57%]
tests/test_day3_api.py::test_unsupported_stream_completes_without_verification PASSED [ 59%]
tests/test_day3_api.py::test_supported_edit_stream PASSED                [ 61%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 62%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 64%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 66%]
tests/test_models.py::test_report_round_trip PASSED                      [ 67%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 69%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 71%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 72%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 74%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 76%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 77%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 79%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 81%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 83%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 84%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 86%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 88%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 89%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 91%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 93%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 94%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 96%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 98%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 59 passed, 1 warning in 52.69s ========================

~~~

### npm run build

~~~text
npm notice run proofguard-web@0.1.0 build
npm notice run tsc --noEmit && vite build
vite v8.4.6 building client environment for production...
transforming...
✓ 2288 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                       0.53 kB │ gzip:   0.34 kB
dist/assets/index-B59w3PP0.css       16.45 kB │ gzip:   4.98 kB
dist/assets/index-BkQE-c5U.js       241.75 kB │ gzip:  76.79 kB
dist/assets/CodeEditor-Dl92rZ1A.js  515.33 kB │ gzip: 172.55 kB

[plugin builtin:vite-reporter]
(!) Some chunks are larger than 500 kB after minification. Consider:
- Using dynamic import() to code-split the application
- Use build.rolldownOptions.output.codeSplitting to improve chunking: https://rolldown.rs/reference/OutputOptions.codeSplitting
- Adjust chunk size limit for this warning via build.chunkSizeWarningLimit.
✓ built in 865ms

~~~

## 2026-12-31 — Day 5 Codex MCP server

- Added the official Python MCP SDK 1.30.0 and a stdio server exposing verification, presets, and health. FastAPI and MCP share the supported-example preparation and verification code.
- The entrypoint resolves the repository from its file path and directs diagnostics to stderr. Windows solver workers use the virtual environment's windowless Python when available.
- Added the Codex TOML example and README setup steps. The example's local Python and server paths were checked.
- Six real stdio tests cover initialization, tool listing, health, presets, confirmed finance defects and verified patches, safe and unsupported snippets, UTF-8 size limits, and JSON-RPC-only stdout.
- The full suite passed 65 tests with one Starlette HTTPX deprecation warning. The web app was unchanged.

### pytest -v

~~~text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.17.0
collecting ... collected 65 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  1%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  3%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  4%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  6%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [  7%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [  9%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [ 10%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [ 12%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [ 15%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [ 16%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 18%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 20%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 21%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 23%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 24%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 26%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 27%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 29%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 30%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 32%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 33%]
tests/test_day3_api.py::test_health_and_presets PASSED                   [ 35%]
tests/test_day3_api.py::test_verify_bundled_example[finance] PASSED      [ 36%]
tests/test_day3_api.py::test_verify_bundled_example[subscription] PASSED [ 38%]
tests/test_day3_api.py::test_verify_bundled_example[order] PASSED        [ 40%]
tests/test_day3_api.py::test_repeat_request_uses_cache PASSED            [ 41%]
tests/test_day3_api.py::test_stream_has_ordered_events_and_report PASSED [ 43%]
tests/test_day3_api.py::test_oversized_utf8_payload_is_rejected PASSED   [ 44%]
tests/test_day3_api.py::test_unsupported_requests_are_explicit PASSED    [ 46%]
tests/test_day3_api.py::test_cached_stream_reports_cache_hit PASSED      [ 47%]
tests/test_day3_api.py::test_supported_edited_examples[finance] PASSED   [ 49%]
tests/test_day3_api.py::test_supported_edited_examples[subscription] PASSED [ 50%]
tests/test_day3_api.py::test_supported_edited_examples[order] PASSED     [ 52%]
tests/test_day3_api.py::test_unsupported_stream_completes_without_verification PASSED [ 53%]
tests/test_day3_api.py::test_supported_edit_stream PASSED                [ 55%]
tests/test_day5_mcp.py::test_mcp_initializes_and_lists_tools PASSED      [ 56%]
tests/test_day5_mcp.py::test_mcp_health_and_presets PASSED               [ 58%]
tests/test_day5_mcp.py::test_mcp_confirms_finance_and_returns_verified_patch PASSED [ 60%]
tests/test_day5_mcp.py::test_mcp_verifies_fixed_and_rejects_unsupported PASSED [ 61%]
tests/test_day5_mcp.py::test_mcp_enforces_utf8_payload_limit PASSED      [ 63%]
tests/test_day5_mcp.py::test_mcp_stdout_contains_only_json_rpc PASSED    [ 64%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 66%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 67%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 69%]
tests/test_models.py::test_report_round_trip PASSED                      [ 70%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 72%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 73%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 75%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 76%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 78%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 80%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 81%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 83%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 84%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 86%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 87%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 89%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 90%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 92%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 93%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 95%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 96%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 98%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 65 passed, 1 warning in 45.87s ========================

~~~

### MCP configuration check

~~~text
Config exists: True
Python exists: True
Server exists: True
~~~

## Day 6 — Automated benchmark and container deployment

- Added the 18-case specification-labeled manifest and a runner that calls the existing domain verifiers without changing their logic. Results and summary are in `benchmark_results.json` and `benchmark_summary.md`.
- The development suite confirmed all 3 defects. All 15 independent validation cases were unsupported, including all 6 valid cases. The observed 0.0% false-positive rate therefore provides no evidence of successful validation coverage.
- Added the multi-stage Dockerfile, build exclusions, and Render blueprint. The production UI now uses the serving origin for API requests by default.
- The frontend build passed with the existing editor chunk-size warning. Docker was unavailable locally, so the image was not built or run.
- Four new tests passed alongside the existing 65. The full suite emitted one Starlette HTTPX deprecation warning.

### pytest -v

~~~text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.17.0
collecting ... collected 69 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  1%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  2%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  4%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  5%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [  7%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [  8%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [ 10%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [ 11%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [ 14%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [ 15%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 17%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 18%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 20%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 21%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 23%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 24%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 26%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 27%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 28%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 30%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 31%]
tests/test_day3_api.py::test_health_and_presets PASSED                   [ 33%]
tests/test_day3_api.py::test_verify_bundled_example[finance] PASSED      [ 34%]
tests/test_day3_api.py::test_verify_bundled_example[subscription] PASSED [ 36%]
tests/test_day3_api.py::test_verify_bundled_example[order] PASSED        [ 37%]
tests/test_day3_api.py::test_repeat_request_uses_cache PASSED            [ 39%]
tests/test_day3_api.py::test_stream_has_ordered_events_and_report PASSED [ 40%]
tests/test_day3_api.py::test_oversized_utf8_payload_is_rejected PASSED   [ 42%]
tests/test_day3_api.py::test_unsupported_requests_are_explicit PASSED    [ 43%]
tests/test_day3_api.py::test_cached_stream_reports_cache_hit PASSED      [ 44%]
tests/test_day3_api.py::test_supported_edited_examples[finance] PASSED   [ 46%]
tests/test_day3_api.py::test_supported_edited_examples[subscription] PASSED [ 47%]
tests/test_day3_api.py::test_supported_edited_examples[order] PASSED     [ 49%]
tests/test_day3_api.py::test_unsupported_stream_completes_without_verification PASSED [ 50%]
tests/test_day3_api.py::test_supported_edit_stream PASSED                [ 52%]
tests/test_day5_mcp.py::test_mcp_initializes_and_lists_tools PASSED      [ 53%]
tests/test_day5_mcp.py::test_mcp_health_and_presets PASSED               [ 55%]
tests/test_day5_mcp.py::test_mcp_confirms_finance_and_returns_verified_patch PASSED [ 56%]
tests/test_day5_mcp.py::test_mcp_verifies_fixed_and_rejects_unsupported PASSED [ 57%]
tests/test_day5_mcp.py::test_mcp_enforces_utf8_payload_limit PASSED      [ 59%]
tests/test_day5_mcp.py::test_mcp_stdout_contains_only_json_rpc PASSED    [ 60%]
tests/test_day6_eval_harness.py::test_manifest_covers_both_suites PASSED [ 62%]
tests/test_day6_eval_harness.py::test_development_defects_are_confirmed PASSED [ 63%]
tests/test_day6_eval_harness.py::test_container_and_render_configuration PASSED [ 65%]
tests/test_day6_eval_harness.py::test_false_positive_rate_uses_valid_cases_as_denominator PASSED [ 66%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 68%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 69%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 71%]
tests/test_models.py::test_report_round_trip PASSED                      [ 72%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 73%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 75%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 76%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 78%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 79%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 81%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 82%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 84%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 85%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 86%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 88%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 89%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 91%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 92%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 94%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 95%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 97%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 98%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 69 passed, 1 warning in 50.68s ========================

~~~

### python benchmarks/run_eval.py

~~~text
# ProofGuard benchmark baseline

| Suite | Cases | Valid cases | False positives | FP rate | Defects proven | Valid bounded | Unsupported / inconclusive | Errors | Avg ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dev | 3 | 0 | 0 | 0.0% | 3 | 0 | 0 | 0 | 1742.93 |
| validation | 15 | 6 | 0 | 0.0% | 0 | 0 | 15 | 0 | 431.39 |
| overall | 18 | 6 | 0 | 0.0% | 3 | 0 | 15 | 0 | 649.98 |

False-positive rate uses all ground-truth VALID cases as the denominator. A suite with no VALID cases is displayed as 0.0% and provides no false-positive-rate evidence.

Unsupported and inconclusive cases are abstentions. A defect counts as proven only when Deno confirms its counterexample. Elapsed time includes worker startup.

~~~

## Day 7 — General TypeScript and Mini-SSA

- Branch `feat/day7-general-ts-mini-ssa`.
- Added a bounded pure-TypeScript interpreter with branch-local bindings, object arguments and destructuring, switch fallthrough, membership checks, ternaries, and explicit return/throw state.
- Added semantic business contracts for transfers, pricing, quota eligibility and order transitions. The verifier checks a satisfiable precondition, uses a spawned Z3 worker with a five-second limit, and confirms results in Deno.
- Rejected side effects and unmodeled syntax by name where available. Generic reports do not generate patches. Existing bundled example patch behavior remains available through the legacy path.
- Baseline validation coverage was 0/15. Day 7 supported 15/15, with 9 confirmed defects and 6 bounded valid cases. The observed false-positive rate was 0/6 (0.0%). Dev remained 3/3 confirmed.
- `pytest -v` passed 93 tests, including 69 existing tests and 24 new Day 7 cases. One existing Starlette deprecation warning remains.
- The symbolic model uses bounded exact arithmetic and equality classes for strings. It does not establish correctness for all JavaScript floating-point behavior.

### pytest -v

~~~text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.17.0
collecting ... collected 93 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  1%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  2%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  3%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  4%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [  5%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [  6%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [  7%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [  8%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [  9%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [ 10%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [ 11%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 12%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 15%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 16%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 17%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 18%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 19%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 20%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 21%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 22%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 23%]
tests/test_day3_api.py::test_health_and_presets PASSED                   [ 24%]
tests/test_day3_api.py::test_verify_bundled_example[finance] PASSED      [ 25%]
tests/test_day3_api.py::test_verify_bundled_example[subscription] PASSED [ 26%]
tests/test_day3_api.py::test_verify_bundled_example[order] PASSED        [ 27%]
tests/test_day3_api.py::test_repeat_request_uses_cache PASSED            [ 29%]
tests/test_day3_api.py::test_stream_has_ordered_events_and_report PASSED [ 30%]
tests/test_day3_api.py::test_oversized_utf8_payload_is_rejected PASSED   [ 31%]
tests/test_day3_api.py::test_unsupported_requests_are_explicit PASSED    [ 32%]
tests/test_day3_api.py::test_cached_stream_reports_cache_hit PASSED      [ 33%]
tests/test_day3_api.py::test_supported_edited_examples[finance] PASSED   [ 34%]
tests/test_day3_api.py::test_supported_edited_examples[subscription] PASSED [ 35%]
tests/test_day3_api.py::test_supported_edited_examples[order] PASSED     [ 36%]
tests/test_day3_api.py::test_unsupported_stream_completes_without_verification PASSED [ 37%]
tests/test_day3_api.py::test_supported_edit_stream PASSED                [ 38%]
tests/test_day5_mcp.py::test_mcp_initializes_and_lists_tools PASSED      [ 39%]
tests/test_day5_mcp.py::test_mcp_health_and_presets PASSED               [ 40%]
tests/test_day5_mcp.py::test_mcp_confirms_finance_and_returns_verified_patch PASSED [ 41%]
tests/test_day5_mcp.py::test_mcp_verifies_fixed_and_rejects_unsupported PASSED [ 43%]
tests/test_day5_mcp.py::test_mcp_enforces_utf8_payload_limit PASSED      [ 44%]
tests/test_day5_mcp.py::test_mcp_stdout_contains_only_json_rpc PASSED    [ 45%]
tests/test_day6_eval_harness.py::test_manifest_covers_both_suites PASSED [ 46%]
tests/test_day6_eval_harness.py::test_development_defects_are_confirmed PASSED [ 47%]
tests/test_day6_eval_harness.py::test_container_and_render_configuration PASSED [ 48%]
tests/test_day6_eval_harness.py::test_false_positive_rate_uses_valid_cases_as_denominator PASSED [ 49%]
tests/test_day7_general_ts.py::test_destructured_transfer_finds_confirmed_defect PASSED [ 50%]
tests/test_day7_general_ts.py::test_switch_missing_terminal_guard PASSED [ 51%]
tests/test_day7_general_ts.py::test_throw_is_a_rejection PASSED          [ 52%]
tests/test_day7_general_ts.py::test_null_rejection_and_single_object_parameter PASSED [ 53%]
tests/test_day7_general_ts.py::test_local_bindings_and_membership PASSED [ 54%]
tests/test_day7_general_ts.py::test_set_membership_and_ternary PASSED    [ 55%]
tests/test_day7_general_ts.py::test_switch_fallthrough_and_assignment PASSED [ 56%]
tests/test_day7_general_ts.py::test_impure_construct_is_named[fetch('x')-fetch] PASSED [ 58%]
tests/test_day7_general_ts.py::test_impure_construct_is_named[Date.now()-Date.now] PASSED [ 59%]
tests/test_day7_general_ts.py::test_custom_api_and_stream_use_general_verifier PASSED [ 60%]
tests/test_day7_general_ts.py::test_local_object_destructuring_with_aliases PASSED [ 61%]
tests/test_day7_general_ts.py::test_usage_and_quota_bounds PASSED        [ 62%]
tests/test_day7_general_ts.py::test_plan_eligibility_as_quota_rule PASSED [ 63%]
tests/test_day7_general_ts.py::test_discount_bounds_and_calculation PASSED [ 64%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return new Date(); }-new Date] PASSED [ 65%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return Math.random(); }-Math.random] PASSED [ 66%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return process.env; }-process.env] PASSED [ 67%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return fs.readFile('x'); }-fs] PASSED [ 68%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[import { x } from './x.ts'; export function f() { return x; }-import] PASSED [ 69%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export async function f() { return true; }-async] PASSED [ 70%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { while (true) { break; } return false; }-while] PASSED [ 72%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[let state = 1; export function f() { return state; }-let] PASSED [ 73%]
tests/test_day7_general_ts.py::test_uninitialized_local_reassignment PASSED [ 74%]
tests/test_day7_general_ts.py::test_scalar_success_and_null_rejection PASSED [ 75%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 76%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 77%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 78%]
tests/test_models.py::test_report_round_trip PASSED                      [ 79%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 80%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 81%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 82%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 83%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 84%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 86%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 87%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 88%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 89%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 90%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 91%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 92%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 93%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 94%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 95%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 96%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 97%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 98%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 93 passed, 1 warning in 49.70s ========================
~~~

### python benchmarks/run_eval.py

~~~text
# ProofGuard benchmark baseline

| Suite | Cases | Valid cases | False positives | FP rate | Defects proven | Valid bounded | Unsupported / inconclusive | Errors | Avg ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dev | 3 | 0 | 0 | 0.0% | 3 | 0 | 0 | 0 | 485.43 |
| validation | 15 | 6 | 0 | 0.0% | 9 | 6 | 0 | 0 | 502.53 |
| overall | 18 | 6 | 0 | 0.0% | 12 | 6 | 0 | 0 | 499.68 |

False-positive rate uses all ground-truth VALID cases as the denominator. A suite with no VALID cases is displayed as 0.0% and provides no false-positive-rate evidence.

Unsupported and inconclusive cases are abstentions. A defect counts as proven only when Deno confirms its counterexample. Elapsed time includes worker startup.
~~~

## Day 8 — Custom TypeScript workspace

- Added JSON and multipart custom verification with editable business invariants and SSE output.
- Added workspace mode tabs, TypeScript file selection and drag-and-drop, and a rule editor.
- Custom rules apply to accepted outcomes in the bounded pure-TypeScript model. Simple guard proposals are returned after re-verification and concrete checks.
- Only TypeScript is supported. Existing execution timeouts remain in place. Security-focused sandbox hardening was not performed.
- Full regression suite passed 101 tests, including 8 new cases. The execution-failure test simulates a timeout exception.
- The frontend production build passed with a Vite chunk-size warning. Interactive browser verification was blocked by the browser approval gate.

### pytest -v

~~~text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.17.0
collecting ... collected 101 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  0%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  1%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  2%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  3%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [  4%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [  5%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [  6%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [  7%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [  8%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [  9%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [ 10%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 11%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 12%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 14%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 15%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 16%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 17%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 18%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 19%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 20%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 21%]
tests/test_day3_api.py::test_health_and_presets PASSED                   [ 22%]
tests/test_day3_api.py::test_verify_bundled_example[finance] PASSED      [ 23%]
tests/test_day3_api.py::test_verify_bundled_example[subscription] PASSED [ 24%]
tests/test_day3_api.py::test_verify_bundled_example[order] PASSED        [ 25%]
tests/test_day3_api.py::test_repeat_request_uses_cache PASSED            [ 26%]
tests/test_day3_api.py::test_stream_has_ordered_events_and_report PASSED [ 27%]
tests/test_day3_api.py::test_oversized_utf8_payload_is_rejected PASSED   [ 28%]
tests/test_day3_api.py::test_unsupported_requests_are_explicit PASSED    [ 29%]
tests/test_day3_api.py::test_cached_stream_reports_cache_hit PASSED      [ 30%]
tests/test_day3_api.py::test_supported_edited_examples[finance] PASSED   [ 31%]
tests/test_day3_api.py::test_supported_edited_examples[subscription] PASSED [ 32%]
tests/test_day3_api.py::test_supported_edited_examples[order] PASSED     [ 33%]
tests/test_day3_api.py::test_unsupported_stream_completes_without_verification PASSED [ 34%]
tests/test_day3_api.py::test_supported_edit_stream PASSED                [ 35%]
tests/test_day5_mcp.py::test_mcp_initializes_and_lists_tools PASSED      [ 36%]
tests/test_day5_mcp.py::test_mcp_health_and_presets PASSED               [ 37%]
tests/test_day5_mcp.py::test_mcp_confirms_finance_and_returns_verified_patch PASSED [ 38%]
tests/test_day5_mcp.py::test_mcp_verifies_fixed_and_rejects_unsupported PASSED [ 39%]
tests/test_day5_mcp.py::test_mcp_enforces_utf8_payload_limit PASSED      [ 40%]
tests/test_day5_mcp.py::test_mcp_stdout_contains_only_json_rpc PASSED    [ 41%]
tests/test_day6_eval_harness.py::test_manifest_covers_both_suites PASSED [ 42%]
tests/test_day6_eval_harness.py::test_development_defects_are_confirmed PASSED [ 43%]
tests/test_day6_eval_harness.py::test_container_and_render_configuration PASSED [ 44%]
tests/test_day6_eval_harness.py::test_false_positive_rate_uses_valid_cases_as_denominator PASSED [ 45%]
tests/test_day7_general_ts.py::test_destructured_transfer_finds_confirmed_defect PASSED [ 46%]
tests/test_day7_general_ts.py::test_switch_missing_terminal_guard PASSED [ 47%]
tests/test_day7_general_ts.py::test_throw_is_a_rejection PASSED          [ 48%]
tests/test_day7_general_ts.py::test_null_rejection_and_single_object_parameter PASSED [ 49%]
tests/test_day7_general_ts.py::test_local_bindings_and_membership PASSED [ 50%]
tests/test_day7_general_ts.py::test_set_membership_and_ternary PASSED    [ 51%]
tests/test_day7_general_ts.py::test_switch_fallthrough_and_assignment PASSED [ 52%]
tests/test_day7_general_ts.py::test_impure_construct_is_named[fetch('x')-fetch] PASSED [ 53%]
tests/test_day7_general_ts.py::test_impure_construct_is_named[Date.now()-Date.now] PASSED [ 54%]
tests/test_day7_general_ts.py::test_custom_api_and_stream_use_general_verifier PASSED [ 55%]
tests/test_day7_general_ts.py::test_local_object_destructuring_with_aliases PASSED [ 56%]
tests/test_day7_general_ts.py::test_usage_and_quota_bounds PASSED        [ 57%]
tests/test_day7_general_ts.py::test_plan_eligibility_as_quota_rule PASSED [ 58%]
tests/test_day7_general_ts.py::test_discount_bounds_and_calculation PASSED [ 59%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return new Date(); }-new Date] PASSED [ 60%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return Math.random(); }-Math.random] PASSED [ 61%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return process.env; }-process.env] PASSED [ 62%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return fs.readFile('x'); }-fs] PASSED [ 63%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[import { x } from './x.ts'; export function f() { return x; }-import] PASSED [ 64%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export async function f() { return true; }-async] PASSED [ 65%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { while (true) { break; } return false; }-while] PASSED [ 66%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[let state = 1; export function f() { return state; }-let] PASSED [ 67%]
tests/test_day7_general_ts.py::test_uninitialized_local_reassignment PASSED [ 68%]
tests/test_day7_general_ts.py::test_scalar_success_and_null_rejection PASSED [ 69%]
tests/test_day8_custom.py::test_custom_verified_and_confirmed_fix PASSED [ 70%]
tests/test_day8_custom.py::test_multipart_and_stream PASSED              [ 71%]
tests/test_day8_custom.py::test_custom_file_size_and_extension PASSED    [ 72%]
tests/test_day8_custom.py::test_custom_object_rule PASSED                [ 73%]
tests/test_day8_custom.py::test_invalid_rule_is_reported PASSED          [ 74%]
tests/test_day8_custom.py::test_custom_object_fix_is_reverified PASSED   [ 75%]
tests/test_day8_custom.py::test_execution_failure_returns_inconclusive PASSED [ 76%]
tests/test_day8_custom.py::test_language_and_rule_are_explicit PASSED    [ 77%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 78%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 79%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 80%]
tests/test_models.py::test_report_round_trip PASSED                      [ 81%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 82%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 83%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 84%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 85%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 86%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 87%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 88%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 89%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 90%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 91%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 92%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 93%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 94%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 95%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 96%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 97%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 98%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 99%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 101 passed, 1 warning in 57.42s =======================
~~~

## Day 8 — Custom fix generation follow-up

- The original generator required an existing literal rejection return and only handled a limited set of return expressions. It did not read multiple `@ensures` annotations.
- Custom reports now include `fix_available`, `suggested_fix`, and `fix_unavailable_reason` in JSON and SSE. Guarded results retain their original value when the postcondition holds.
- The reconstructed withdrawal regression confirms a counterexample, a re-verified patch, and the valid tier-2 withdrawal from 500 to 400. Its other tier fees are illustrative because the original uploaded file was not supplied.
- A live SSE request through the local Vite proxy returned `COUNTEREXAMPLE_PROVEN` with a fix. Submitting the proposed source returned `VERIFIED_BOUNDED` with two concrete witnesses.
- The frontend build passed with the existing large-chunk warning.

### pytest -v

~~~text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.17.0
collecting ... collected 103 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  0%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  1%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  2%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  3%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [  4%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [  5%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [  6%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [  7%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [  8%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [  9%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [ 10%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 11%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 12%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 14%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 15%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 16%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 17%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 18%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 19%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 20%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 21%]
tests/test_day3_api.py::test_health_and_presets PASSED                   [ 22%]
tests/test_day3_api.py::test_verify_bundled_example[finance] PASSED      [ 23%]
tests/test_day3_api.py::test_verify_bundled_example[subscription] PASSED [ 24%]
tests/test_day3_api.py::test_verify_bundled_example[order] PASSED        [ 25%]
tests/test_day3_api.py::test_repeat_request_uses_cache PASSED            [ 26%]
tests/test_day3_api.py::test_stream_has_ordered_events_and_report PASSED [ 27%]
tests/test_day3_api.py::test_oversized_utf8_payload_is_rejected PASSED   [ 28%]
tests/test_day3_api.py::test_unsupported_requests_are_explicit PASSED    [ 29%]
tests/test_day3_api.py::test_cached_stream_reports_cache_hit PASSED      [ 30%]
tests/test_day3_api.py::test_supported_edited_examples[finance] PASSED   [ 31%]
tests/test_day3_api.py::test_supported_edited_examples[subscription] PASSED [ 32%]
tests/test_day3_api.py::test_supported_edited_examples[order] PASSED     [ 33%]
tests/test_day3_api.py::test_unsupported_stream_completes_without_verification PASSED [ 33%]
tests/test_day3_api.py::test_supported_edit_stream PASSED                [ 34%]
tests/test_day5_mcp.py::test_mcp_initializes_and_lists_tools PASSED      [ 35%]
tests/test_day5_mcp.py::test_mcp_health_and_presets PASSED               [ 36%]
tests/test_day5_mcp.py::test_mcp_confirms_finance_and_returns_verified_patch PASSED [ 37%]
tests/test_day5_mcp.py::test_mcp_verifies_fixed_and_rejects_unsupported PASSED [ 38%]
tests/test_day5_mcp.py::test_mcp_enforces_utf8_payload_limit PASSED      [ 39%]
tests/test_day5_mcp.py::test_mcp_stdout_contains_only_json_rpc PASSED    [ 40%]
tests/test_day6_eval_harness.py::test_manifest_covers_both_suites PASSED [ 41%]
tests/test_day6_eval_harness.py::test_development_defects_are_confirmed PASSED [ 42%]
tests/test_day6_eval_harness.py::test_container_and_render_configuration PASSED [ 43%]
tests/test_day6_eval_harness.py::test_false_positive_rate_uses_valid_cases_as_denominator PASSED [ 44%]
tests/test_day7_general_ts.py::test_destructured_transfer_finds_confirmed_defect PASSED [ 45%]
tests/test_day7_general_ts.py::test_switch_missing_terminal_guard PASSED [ 46%]
tests/test_day7_general_ts.py::test_throw_is_a_rejection PASSED          [ 47%]
tests/test_day7_general_ts.py::test_null_rejection_and_single_object_parameter PASSED [ 48%]
tests/test_day7_general_ts.py::test_local_bindings_and_membership PASSED [ 49%]
tests/test_day7_general_ts.py::test_set_membership_and_ternary PASSED    [ 50%]
tests/test_day7_general_ts.py::test_switch_fallthrough_and_assignment PASSED [ 51%]
tests/test_day7_general_ts.py::test_impure_construct_is_named[fetch('x')-fetch] PASSED [ 52%]
tests/test_day7_general_ts.py::test_impure_construct_is_named[Date.now()-Date.now] PASSED [ 53%]
tests/test_day7_general_ts.py::test_custom_api_and_stream_use_general_verifier PASSED [ 54%]
tests/test_day7_general_ts.py::test_local_object_destructuring_with_aliases PASSED [ 55%]
tests/test_day7_general_ts.py::test_usage_and_quota_bounds PASSED        [ 56%]
tests/test_day7_general_ts.py::test_plan_eligibility_as_quota_rule PASSED [ 57%]
tests/test_day7_general_ts.py::test_discount_bounds_and_calculation PASSED [ 58%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return new Date(); }-new Date] PASSED [ 59%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return Math.random(); }-Math.random] PASSED [ 60%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return process.env; }-process.env] PASSED [ 61%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return fs.readFile('x'); }-fs] PASSED [ 62%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[import { x } from './x.ts'; export function f() { return x; }-import] PASSED [ 63%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export async function f() { return true; }-async] PASSED [ 64%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { while (true) { break; } return false; }-while] PASSED [ 65%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[let state = 1; export function f() { return state; }-let] PASSED [ 66%]
tests/test_day7_general_ts.py::test_uninitialized_local_reassignment PASSED [ 66%]
tests/test_day7_general_ts.py::test_scalar_success_and_null_rejection PASSED [ 67%]
tests/test_day8_custom.py::test_custom_verified_and_confirmed_fix PASSED [ 68%]
tests/test_day8_custom.py::test_multipart_and_stream PASSED              [ 69%]
tests/test_day8_custom.py::test_custom_file_size_and_extension PASSED    [ 70%]
tests/test_day8_custom.py::test_custom_object_rule PASSED                [ 71%]
tests/test_day8_custom.py::test_invalid_rule_is_reported PASSED          [ 72%]
tests/test_day8_custom.py::test_custom_object_fix_is_reverified PASSED   [ 73%]
tests/test_day8_custom.py::test_execution_failure_returns_inconclusive PASSED [ 74%]
tests/test_day8_custom.py::test_language_and_rule_are_explicit PASSED    [ 75%]
tests/test_day8_custom.py::test_wallet_withdrawal_annotations_and_verified_fix PASSED [ 76%]
tests/test_day8_custom.py::test_custom_fix_status_in_stream_and_unavailable_reason PASSED [ 77%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 78%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 79%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 80%]
tests/test_models.py::test_report_round_trip PASSED                      [ 81%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 82%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 83%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 84%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 85%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 86%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 87%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 88%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 89%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 90%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 91%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 92%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 93%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 94%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 95%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 96%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 97%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 98%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 99%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
================= 103 passed, 1 warning in 102.72s (0:01:42) ==================
~~~

## Day 8 follow-up — Custom fix and pipeline status

- Custom SSE now reports explicit stage outcomes. Counterexamples leave the proof stage skipped, errors stop at the failing stage, and bounded verification marks all stages passed.
- The custom result panel enables the action only for a returned verified patch and shows the reason beneath the disabled action when no fix is available.
- Live SSE check through the Vite proxy confirmed the wallet counterexample returned a fix, the patched source returned `VERIFIED_BOUNDED`, and an unsupported loop stopped at AST parsing. The wallet regression also checked that a valid withdrawal returns 400.
- `python -m pytest -v` — 106 passed, 1 warning in 92.21s. The warning is the Starlette TestClient HTTPX deprecation.
- `npm run build` — TypeScript and Vite build passed. Vite reported a chunk-size warning.

## Day 8 follow-up — Multipart upload verification

- Real temporary files covered buggy and safe wallets, verified patch re-upload, unsupported loops, oversized files, invalid extensions, UTF-8 BOM, CRLF, empty files and invalid UTF-8.
- Fixed CRLF annotation extraction and added satisfiability-checked `@requires` input constraints. The UI clears previous results before validating a new selection and submits edited uploaded files as multipart.
- The temporary Uvicorn process stopped after the live multipart check. `node --test tests/test_web_upload.mjs` passed 3 tests. `npm run build` passed with a bundle-size warning.
- Full test output follows.

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.6.0 -- C:\Users\Rohit\Downloads\ProofGuard\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Rohit\Downloads\ProofGuard
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.17.0
collecting ... collected 115 items

tests/test_day1_spike.py::test_buggy_example_is_confirmed_and_patch_reverified PASSED [  0%]
tests/test_day1_spike.py::test_safe_example_is_bounded_verified PASSED   [  1%]
tests/test_day1_spike.py::test_unmodeled_loop_is_reported PASSED         [  2%]
tests/test_day1_spike.py::test_tagged_json_round_trips_in_deno PASSED    [  3%]
tests/test_day1_spike.py::test_stalled_worker_is_terminated PASSED       [  4%]
tests/test_day2_domains_and_ir.py::test_order_counterexample_and_patch PASSED [  5%]
tests/test_day2_domains_and_ir.py::test_safe_order_is_bounded_verified PASSED [  6%]
tests/test_day2_domains_and_ir.py::test_early_return_overrides_later_branch PASSED [  6%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[] PASSED [  7%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[UNLISTED] PASSED [  8%]
tests/test_day2_domains_and_ir.py::test_unlisted_state_is_not_ignored[__PG_OTHER_STR__] PASSED [  9%]
tests/test_day2_domains_and_ir.py::test_order_loop_is_unmodeled PASSED   [ 10%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[finance] PASSED [ 11%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[order] PASSED [ 12%]
tests/test_day2_domains_and_ir.py::test_cli_on_development_examples[quota] PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-1-10-10-True] PASSED [ 13%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[0-5-10-10-False] PASSED [ 14%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[6-5-10-10-False] PASSED [ 15%]
tests/test_day2_domains_and_ir.py::test_subscription_quota_boundaries[1-5-11-10-False] PASSED [ 16%]
tests/test_day2_domains_and_ir.py::test_quota_counterexample_and_patch PASSED [ 17%]
tests/test_day2_domains_and_ir.py::test_safe_quota_is_bounded_verified PASSED [ 18%]
tests/test_day2_domains_and_ir.py::test_quota_other_string_is_distinct_from_literal PASSED [ 19%]
tests/test_day3_api.py::test_health_and_presets PASSED                   [ 20%]
tests/test_day3_api.py::test_verify_bundled_example[finance] PASSED      [ 20%]
tests/test_day3_api.py::test_verify_bundled_example[subscription] PASSED [ 21%]
tests/test_day3_api.py::test_verify_bundled_example[order] PASSED        [ 22%]
tests/test_day3_api.py::test_repeat_request_uses_cache PASSED            [ 23%]
tests/test_day3_api.py::test_stream_has_ordered_events_and_report PASSED [ 24%]
tests/test_day3_api.py::test_oversized_utf8_payload_is_rejected PASSED   [ 25%]
tests/test_day3_api.py::test_unsupported_requests_are_explicit PASSED    [ 26%]
tests/test_day3_api.py::test_cached_stream_reports_cache_hit PASSED      [ 26%]
tests/test_day3_api.py::test_supported_edited_examples[finance] PASSED   [ 27%]
tests/test_day3_api.py::test_supported_edited_examples[subscription] PASSED [ 28%]
tests/test_day3_api.py::test_supported_edited_examples[order] PASSED     [ 29%]
tests/test_day3_api.py::test_unsupported_stream_completes_without_verification PASSED [ 30%]
tests/test_day3_api.py::test_supported_edit_stream PASSED                [ 31%]
tests/test_day5_mcp.py::test_mcp_initializes_and_lists_tools PASSED      [ 32%]
tests/test_day5_mcp.py::test_mcp_health_and_presets PASSED               [ 33%]
tests/test_day5_mcp.py::test_mcp_confirms_finance_and_returns_verified_patch PASSED [ 33%]
tests/test_day5_mcp.py::test_mcp_verifies_fixed_and_rejects_unsupported PASSED [ 34%]
tests/test_day5_mcp.py::test_mcp_enforces_utf8_payload_limit PASSED      [ 35%]
tests/test_day5_mcp.py::test_mcp_stdout_contains_only_json_rpc PASSED    [ 36%]
tests/test_day6_eval_harness.py::test_manifest_covers_both_suites PASSED [ 37%]
tests/test_day6_eval_harness.py::test_development_defects_are_confirmed PASSED [ 38%]
tests/test_day6_eval_harness.py::test_container_and_render_configuration PASSED [ 39%]
tests/test_day6_eval_harness.py::test_false_positive_rate_uses_valid_cases_as_denominator PASSED [ 40%]
tests/test_day7_general_ts.py::test_destructured_transfer_finds_confirmed_defect PASSED [ 40%]
tests/test_day7_general_ts.py::test_switch_missing_terminal_guard PASSED [ 41%]
tests/test_day7_general_ts.py::test_throw_is_a_rejection PASSED          [ 42%]
tests/test_day7_general_ts.py::test_null_rejection_and_single_object_parameter PASSED [ 43%]
tests/test_day7_general_ts.py::test_local_bindings_and_membership PASSED [ 44%]
tests/test_day7_general_ts.py::test_set_membership_and_ternary PASSED    [ 45%]
tests/test_day7_general_ts.py::test_switch_fallthrough_and_assignment PASSED [ 46%]
tests/test_day7_general_ts.py::test_impure_construct_is_named[fetch('x')-fetch] PASSED [ 46%]
tests/test_day7_general_ts.py::test_impure_construct_is_named[Date.now()-Date.now] PASSED [ 47%]
tests/test_day7_general_ts.py::test_custom_api_and_stream_use_general_verifier PASSED [ 48%]
tests/test_day7_general_ts.py::test_local_object_destructuring_with_aliases PASSED [ 49%]
tests/test_day7_general_ts.py::test_usage_and_quota_bounds PASSED        [ 50%]
tests/test_day7_general_ts.py::test_plan_eligibility_as_quota_rule PASSED [ 51%]
tests/test_day7_general_ts.py::test_discount_bounds_and_calculation PASSED [ 52%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return new Date(); }-new Date] PASSED [ 53%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return Math.random(); }-Math.random] PASSED [ 53%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return process.env; }-process.env] PASSED [ 54%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { return fs.readFile('x'); }-fs] PASSED [ 55%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[import { x } from './x.ts'; export function f() { return x; }-import] PASSED [ 56%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export async function f() { return true; }-async] PASSED [ 57%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[export function f() { while (true) { break; } return false; }-while] PASSED [ 58%]
tests/test_day7_general_ts.py::test_rejected_language_constructs_are_named[let state = 1; export function f() { return state; }-let] PASSED [ 59%]
tests/test_day7_general_ts.py::test_uninitialized_local_reassignment PASSED [ 60%]
tests/test_day7_general_ts.py::test_scalar_success_and_null_rejection PASSED [ 60%]
tests/test_day8_custom.py::test_custom_verified_and_confirmed_fix PASSED [ 61%]
tests/test_day8_custom.py::test_multipart_and_stream PASSED              [ 62%]
tests/test_day8_custom.py::test_custom_file_size_and_extension PASSED    [ 63%]
tests/test_day8_custom.py::test_custom_object_rule PASSED                [ 64%]
tests/test_day8_custom.py::test_invalid_rule_is_reported PASSED          [ 65%]
tests/test_day8_custom.py::test_custom_object_fix_is_reverified PASSED   [ 66%]
tests/test_day8_custom.py::test_execution_failure_returns_inconclusive PASSED [ 66%]
tests/test_day8_custom.py::test_language_and_rule_are_explicit PASSED    [ 67%]
tests/test_day8_custom.py::test_wallet_withdrawal_annotations_and_verified_fix PASSED [ 68%]
tests/test_day8_custom.py::test_custom_fix_status_in_stream_and_unavailable_reason PASSED [ 69%]
tests/test_day8_custom.py::test_wallet_stream_fix_and_reverification_status PASSED [ 70%]
tests/test_day8_custom.py::test_custom_stream_error_stops_pipeline[export function f(x: number) { for (let i = 0; i < x; i++) {} return x; }] PASSED [ 71%]
tests/test_day8_custom.py::test_custom_stream_error_stops_pipeline[export function f(x: number) { return (x; }] PASSED [ 72%]
tests/test_day8_custom.py::TestMultipartUploads::test_buggy_wallet_fix_round_trip PASSED [ 73%]
tests/test_day8_custom.py::TestMultipartUploads::test_safe_wallet_bom_and_crlf[True] PASSED [ 73%]
tests/test_day8_custom.py::TestMultipartUploads::test_safe_wallet_bom_and_crlf[False] PASSED [ 74%]
tests/test_day8_custom.py::TestMultipartUploads::test_unsupported_loop PASSED [ 75%]
tests/test_day8_custom.py::TestMultipartUploads::test_invalid_files[oversized.ts-413-50 KiB] PASSED [ 76%]
tests/test_day8_custom.py::TestMultipartUploads::test_invalid_files[invalid_ext.txt-400-.ts] PASSED [ 77%]
tests/test_day8_custom.py::TestMultipartUploads::test_invalid_files[empty.ts-422-Code is required] PASSED [ 78%]
tests/test_day8_custom.py::TestMultipartUploads::test_invalid_files[invalid_utf8.ts-400-UTF-8] PASSED [ 79%]
tests/test_day8_custom.py::TestMultipartUploads::test_requires_is_enforced_and_must_be_satisfiable PASSED [ 80%]
tests/test_finance_ir.py::test_source_size_limit PASSED                  [ 80%]
tests/test_finance_ir.py::test_tree_depth_limit PASSED                   [ 81%]
tests/test_finance_ir.py::test_tree_node_limit PASSED                    [ 82%]
tests/test_models.py::test_report_round_trip PASSED                      [ 83%]
tests/test_models.py::test_proven_requires_confirmation PASSED           [ 84%]
tests/test_models.py::test_confirmed_report_is_serializable PASSED       [ 85%]
tests/test_models.py::test_unknown_is_distinct_from_verified PASSED      [ 86%]
tests/test_models.py::test_metrics_reject_negative_values PASSED         [ 86%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-PAID] PASSED [ 87%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-SHIPPED] PASSED [ 88%]
tests/test_order_lifecycle.py::test_valid_transitions[SHIPPED-DELIVERED] PASSED [ 89%]
tests/test_order_lifecycle.py::test_valid_transitions[CREATED-CANCELLED] PASSED [ 90%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-CANCELLED] PASSED [ 91%]
tests/test_order_lifecycle.py::test_valid_transitions[PAID-REFUNDED] PASSED [ 92%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[CANCELLED] PASSED [ 93%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[FAILED] PASSED [ 93%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[REFUNDED] PASSED [ 94%]
tests/test_order_lifecycle.py::test_terminal_states_have_no_outgoing_transitions[DELIVERED] PASSED [ 95%]
tests/test_order_lifecycle.py::test_unknown_and_skipped_states_are_rejected PASSED [ 96%]
tests/test_order_lifecycle.py::test_order_example_runs_in_deno PASSED    [ 97%]
tests/test_subscription_quota.py::test_quota_and_expiration_boundaries PASSED [ 98%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[] PASSED [ 99%]
tests/test_subscription_quota.py::test_unknown_tiers_are_ineligible[unknown] PASSED [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Rohit\Downloads\ProofGuard\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
================= 115 passed, 1 warning in 208.75s (0:03:28) ==================
```

## Day 9 — Public GitHub URL loader

- Added GitHub blob/raw TypeScript loading, source badges and example URLs. Loaded files use the existing multipart verification flow.
- Added a 50 KiB download limit and a ten-second download timeout. `VERIFIER_TIMEOUT_SECONDS` controls the custom verification deadline, defaulting to 10 seconds. Expired queued work is removed.
- Verified both example URLs against GitHub and the Finance URL through the local frontend proxy. The example rules also passed multipart verification tests.
- Full pytest output is in [day9_pytest.txt](day9_pytest.txt). Result `133 passed, 1 warning in 190.65s (0:03:10)`.
- Frontend tests passed 6/6. The TypeScript/Vite production build passed without a chunk-size warning.
