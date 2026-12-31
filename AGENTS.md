# AGENTS.md — ProofGuard v2.4 Engineering Constitution

## 1. Mission & Product Identity
**ProofGuard** is a deterministic-first neuro-symbolic bug verifier and auto-repair engine for Pure TypeScript business logic. It combines AST analysis, Z3 SMT formal verification, and an isolated Deno sandbox to prove bugs with **0% false positives**, synthesize minimal fixes, and re-verify safety and liveness.

**Strict v1 Target Domains (3 Only):**
1. **Finance:** Transfer conservation, no negative amounts, no overdraft, discount bounds.
2. **RBAC / Auth:** Strict tenant isolation, default deny on unknown/empty roles, no privilege escalation, token expiry enforcement.
3. **API State Machines:** Terminal state immutability (`CANCELLED`, `FAILED`, `REFUNDED`), valid transition graphs, idempotency.

---

## 2. Locked Tech Stack & Monorepo Structure
Do NOT introduce alternative runtimes (no Node.js backend, no Docker-in-Docker, no `node:vm`, no WASM Z3).

- **Backend, AST & Formal Solver:** Python 3.11+, `FastAPI`, `pydantic`, `z3-solver` (Z3Py), `tree-sitter`, `tree-sitter-typescript`
- **Concrete Sandbox:** `Deno` (single binary, zero permissions by default)
- **Live Demo UI (Layer 2):** React + Vite + Tailwind CSS + Monaco Editor (`apps/web/`)
- **Codex Integration (Layer 2):** `proofguard-mcp` via official Python `mcp` SDK (`services/mcp_server/`)

```text
proofguard/
├── AGENTS.md
├── README.md
├── EVIDENCE_PACK/
│   └── daily_ledger.md        # Updated at every milestone (8 Codex lifecycle stages)
├── services/
│   ├── verifier_api/          # FastAPI, AST gate, Mini-SSA IR, Z3 engine, CEGAR loop
│   ├── sandbox_runner/        # Hardened Deno harness + Python subprocess bridge
│   └── mcp_server/            # proofguard-mcp stdio bridge for Codex
├── apps/web/                  # Live Web Demo UI (Layer 2)
├── benchmarks/
│   ├── dev/                   # 20 golden dev cases (Finance, RBAC, State Machine)
│   ├── holdout/               # 15 blind adversarial holdout cases (DO NOT OVERFIT)
│   └── run_eval.py            # Automated benchmark & monotonic gate runner
├── tests/                     # Pytest unit, integration, and v2.4 defense tests
└── scripts/                   # Setup, smoke test, and evidence logging scripts
```

---

## 3. Layered Build Order (Strict Execution Discipline)
Never jump ahead or over-engineer early layers. Complete and test each layer before starting the next:
- **Layer 1 (Core Proof-of-Life & 3 Domains):** Repo setup, AST purity gate, Mini-SSA/Z3 translation for Finance/RBAC/State Machine, Hardened Deno runner, basic patch + re-verify.
- **Layer 2 (Live Web UI + Codex MCP + Deploy):** FastAPI SSE endpoints, React/Monaco UI with 3 one-click presets, `proofguard-mcp` bridge, cloud deploy with warm-up ping.
- **Layer 3 (v2.4 Hardening & Benchmarks):** Differential Conformance Gate (Stage 3.5), Safety + Liveness CEGAR, AST-whitelisted JSDoc `@requires`/`@ensures`, JS Boundary Fuzzer, 20 Dev + 15 Holdout benchmarks.
- **Layer 4 (Craft & Submission):** Adversarial red-teaming, complete `EVIDENCE_PACK`, README with verified benchmark numbers, cold-start judge simulation.

---

## 4. Truthfulness & Verdict Contract (Zero-Hallucination Rules)
1. **Honest 4-Verdict Matrix:** Every verification MUST return exactly one of:
   - `COUNTEREXAMPLE_PROVEN` — Bug found AND `sandbox_confirmed == True` in Deno.
   - `VERIFIED_BOUNDED` — Z3 returned `unsat`, preconditions are `sat`, conformance passed, and boundary fuzzing is clean.
   - `INCONCLUSIVE_SOLVER_UNKNOWN` — Z3 returned `unknown` or timed out. **NEVER report `unknown` as safe.**
   - `UNSUPPORTED_CONSTRUCT` — Impure code (`fetch`, `fs`, `Date.now`, `Math.random`, `process.env`, global `let`/`var`, `import`), recursion, unbounded loops, or unsupported aliasing.
2. **Zero-False-Positive Concrete Gate:** Never emit `COUNTEREXAMPLE_PROVEN` unless Deno confirms the exact counterexample violates the invariant on the real TypeScript code.
3. **Unified Outcome Model:** Treat `throw Error`, `return false`, `return null`, and `return { ok: false }` uniformly as `REJECTED(reason)`; all valid outputs as `ACCEPTED(value)`.
4. **Precondition SAT Check:** Always verify preconditions are satisfiable (`sat`) before checking invariant violations to prevent vacuous truth (`INVALID_PRECONDITION`).

---

## 5. Mandatory v2.4 Runtime, Math & Security Defenses
All code written for ProofGuard MUST obey these non-negotiable engineering boundaries:

### A. AST & Compiler Rules
- Enforce strict input limits before parsing: max `15 KB` source size, max AST depth `25`, max `1,500` AST nodes.
- Verify the installed `tree-sitter` / `tree-sitter-typescript` Python API at runtime (handle v0.22+ `Language(...)` / `Parser(lang)` signatures cleanly).
- Track calling convention (`POSITIONAL` vs `OBJECT_DESTRUCTURED`) explicitly for Deno execution.
- Use explicit `__returned` and `__threw` boolean flags in control-flow translation so early returns never leak state.
- For JSDoc `@requires`/`@ensures` (Layer 3): **NEVER** use Python `eval()` or `exec()`. Parse strictly via an AST node whitelist.

### B. Z3 Solver Rules
- **Process Isolation (Mandatory):** NEVER invoke Z3 inside the main FastAPI thread. Run every solve inside an isolated `multiprocessing` worker with a fresh `z3.Context()` and a hard OS-level `process.kill()` timeout of **5.0 seconds**.
- **Windows `spawn` Compatibility:** All `multiprocessing` worker targets MUST be top-level picklable functions, and CLI entrypoints MUST use `if __name__ == "__main__":`.
- **Open-World Enum Sentinels:** For every string/enum domain, always inject `__PG_OTHER_STR__` and `__PG_EMPTY_STR__` sentinel values.
- **Numeric Precision Alignment:** Bound numeric variables (`-1e9 <= x <= 1e9`, `epsilon >= 1e-6`). Use `Real` for fractional/percentage math and explicit JS-equivalent truncation rules.

### C. Hardened Deno Sandbox Rules
- Run Deno with strict zero-permission flags:
  `deno run --no-check --no-remote --no-npm --cached-only --no-config --no-prompt --v8-flags=--max-old-space-size=64 --allow-read=<single_temp_file>`
  *(If `--cached-only` errors on a local-only script in the installed Deno version, verify and document the exact supported strict flags in tests.)*
- Hard subprocess wall-clock timeout: **2.5 seconds**.
- Inside `harness.ts`: lock references to `Deno.stdout.writeSync` and `JSON.stringify` before importing user code, silence `console.*` to prevent stdout corruption, freeze `Object.prototype`, wrap every test case in `try/catch`, and use a **Tagged JSON Serializer** (`NaN`, `Infinity`, `-Infinity`, `-0`, `undefined`).
- Batch multi-input conformance/fuzz checks into a single Deno invocation with per-case `performance.now()` budgets; fall back to single-input execution if a batch times out.

### D. Windows & Cross-Platform Safety
- Never pass an open `NamedTemporaryFile` handle to Deno on Windows. Write, explicitly `.close()`, run Deno with `subprocess.run(args_list, shell=False)` using `Path.resolve().as_posix()`, and delete in `finally`.
- Always pass `encoding="utf-8"` on all file/subprocess I/O and set `PYTHONUTF8=1` for child processes.

### E. CEGAR Repair, API & MCP Rules
- **Safety + Liveness Gate:** A patch is `VERIFIED_PATCH` only if it blocks all accumulated counterexamples, passes Z3 safety (`unsat`), passes Z3-synthesized valid Liveness Witnesses, stays within a **15-line unified diff budget**, and passes purity re-check.
- **API Guardrails:** Enforce `asyncio.Semaphore(2)` max concurrent solves, rate limiting, and SSE headers `X-Accel-Buffering: no` + `Cache-Control: no-cache` + `: ping\n\n` heartbeats.
- **MCP Discipline:** Resolve all paths via `Path(__file__).resolve().parent` (never rely on `cwd`). Route 100% of logs/warnings to `sys.stderr` so `stdout` stays pure JSON-RPC.
- **Zero Secrets:** Never hardcode API keys or tokens. Use `.env` only.

---

## 6. Verification, Testing & Evidence Protocol
- **Standard Test Commands:**
  - Unit & Defense Tests: `pytest -v`
  - Benchmark Suite (Layer 3+): `python benchmarks/run_eval.py`
- **Monotonic Improvement Gate:** Never commit or merge changes if `pytest` fails, if False Positive Rate is above `0.0%`, or if benchmark recall/fidelity drops compared to the previous run.
- **Blind Holdout Rule:** Do NOT inspect or tune heuristics against `benchmarks/holdout/` until Layer 3 evaluation.
- **Git & Evidence Hygiene:**
  - Work in small, clean commits (`feat:`, `fix:`, `test:`, `docs:`).
  - After every meaningful milestone, append an entry to `EVIDENCE_PACK/daily_ledger.md` recording: date, lifecycle stage (Understand/Plan/Architect/Implement/Test/Audit/Review/Automate), model/reasoning effort used, exact test pass output, and any new rule learned.