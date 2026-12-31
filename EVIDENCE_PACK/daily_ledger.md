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
