"""Evaluate the current bounded verifiers against the labeled benchmark suites."""

from __future__ import annotations

import json
import multiprocessing
import os
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.verifier_api.app.models import Verdict
from services.verifier_api.app.order_verifier import verify_order
from services.verifier_api.app.quota_verifier import verify_quota
from services.verifier_api.app.spike_cli import verify_finance

MANIFEST = ROOT / "benchmarks" / "manifest.json"
EVIDENCE = ROOT / "EVIDENCE_PACK"
VERIFIERS = {
    "finance": verify_finance,
    "subscription": verify_quota,
    "order_state": verify_order,
}
ABSTENTIONS = {Verdict.UNSUPPORTED_CONSTRUCT.value, Verdict.INCONCLUSIVE_SOLVER_UNKNOWN.value}


def load_manifest(path: Path = MANIFEST) -> list[dict[str, str]]:
    """Load and validate labels and repository-relative source paths."""
    cases = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("Manifest must contain a nonempty list of cases")
    ids: set[str] = set()
    paths: set[Path] = set()
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("Manifest entries must be objects")
        for field in ("id", "path", "suite", "domain", "expected_category"):
            if not isinstance(case.get(field), str) or not case[field]:
                raise ValueError(f"Missing or invalid manifest field {field}")
        if case["id"] in ids or case["suite"] not in {"dev", "validation"}:
            raise ValueError(f"Duplicate ID or invalid suite: {case['id']}")
        if case["domain"] not in VERIFIERS or case["expected_category"] not in {"DEFECTIVE", "VALID"}:
            raise ValueError(f"Invalid domain or category: {case['id']}")
        source = (ROOT / case["path"]).resolve()
        suite_dir = ROOT / "benchmarks" / case["suite"]
        if not source.is_relative_to(suite_dir) or source.suffix != ".ts" or not source.is_file():
            raise ValueError(f"Invalid benchmark path: {case['path']}")
        if source in paths:
            raise ValueError(f"Duplicate benchmark path: {case['path']}")
        ids.add(case["id"])
        paths.add(source)
    return cases


def evaluate_case(case: dict[str, str]) -> dict[str, Any]:
    """Call the same domain verifier used by the CLI, including its real workers."""
    started = time.perf_counter()
    result: dict[str, Any] = {
        key: case[key] for key in ("id", "path", "suite", "domain", "expected_category")
    }
    try:
        path = ROOT / case["path"]
        source = path.read_text(encoding="utf-8")
        report = VERIFIERS[case["domain"]](source, path.name)
        result.update(
            verdict=report.verdict.value,
            sandbox_confirmed=bool(report.counterexample and report.counterexample.sandbox_confirmed),
            patch_verified=report.patch is not None,
            reason=report.reason,
        )
    except Exception as exc:
        # Unexpected failures remain visible and fail the evaluation gate.
        result.update(
            verdict="EVALUATION_ERROR",
            sandbox_confirmed=False,
            patch_verified=False,
            reason=f"{type(exc).__name__}: {exc}",
        )
    result["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
    return result


def aggregate(results: list[dict[str, Any]]) -> dict[str, int | float]:
    """Compute the false-positive rate over ground-truth VALID cases."""
    valid = [case for case in results if case["expected_category"] == "VALID"]
    false_positives = sum(case["verdict"] == Verdict.COUNTEREXAMPLE_PROVEN.value for case in valid)
    return {
        "total_cases": len(results),
        "valid_cases": len(valid),
        "false_positives": false_positives,
        "false_positive_rate": false_positives / len(valid) if valid else 0.0,
        "defects_proven": sum(
            case["expected_category"] == "DEFECTIVE"
            and case["verdict"] == Verdict.COUNTEREXAMPLE_PROVEN.value
            and case["sandbox_confirmed"]
            for case in results
        ),
        "valid_verified_bounded": sum(case["verdict"] == Verdict.VERIFIED_BOUNDED.value for case in valid),
        "honest_unsupported_or_inconclusive": sum(case["verdict"] in ABSTENTIONS for case in results),
        "evaluation_errors": sum(case["verdict"] == "EVALUATION_ERROR" for case in results),
        "avg_elapsed_ms": round(sum(case["elapsed_ms"] for case in results) / len(results), 2) if results else 0.0,
    }


def evaluate_suite(suite: str = "all") -> list[dict[str, Any]]:
    """Evaluate development, independent validation, or both suites."""
    if suite not in {"all", "dev", "validation"}:
        raise ValueError(f"Unknown suite: {suite}")
    return [evaluate_case(case) for case in load_manifest() if suite == "all" or case["suite"] == suite]


def summary_markdown(metrics: dict[str, dict[str, int | float]]) -> str:
    lines = [
        "# ProofGuard benchmark baseline",
        "",
        "| Suite | Cases | Valid cases | False positives | FP rate | Defects proven | Valid bounded | Unsupported / inconclusive | Errors | Avg ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for suite, row in metrics.items():
        lines.append(
            f"| {suite} | {row['total_cases']} | {row['valid_cases']} | {row['false_positives']} "
            f"| {row['false_positive_rate']:.1%} | {row['defects_proven']} "
            f"| {row['valid_verified_bounded']} | {row['honest_unsupported_or_inconclusive']} "
            f"| {row['evaluation_errors']} | {row['avg_elapsed_ms']:.2f} |"
        )
    lines.extend([
        "",
        "False-positive rate uses all ground-truth VALID cases as the denominator. "
        "A suite with no VALID cases is displayed as 0.0% and provides no false-positive-rate evidence.",
        "",
        "Unsupported and inconclusive cases are abstentions. A defect counts as proven only "
        "when Deno confirms its counterexample. Elapsed time includes worker startup.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    # Match the MCP entrypoint's Windows worker behavior when launched without a console.
    if os.name == "nt":
        worker_python = Path(sys.executable).with_name("pythonw.exe")
        if worker_python.is_file():
            multiprocessing.set_executable(str(worker_python))
    results = evaluate_suite()
    metrics = {
        suite: aggregate(results if suite == "overall" else [r for r in results if r["suite"] == suite])
        for suite in ("dev", "validation", "overall")
    }
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "benchmark_results.json").write_text(
        json.dumps({"metrics": metrics, "cases": results}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    summary = summary_markdown(metrics)
    (EVIDENCE / "benchmark_summary.md").write_text(summary, encoding="utf-8")
    print(summary, end="")
    return 1 if metrics["overall"]["false_positives"] or metrics["overall"]["evaluation_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
