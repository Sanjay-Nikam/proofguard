"""Tests for the evaluation harness and container deployment files."""

from collections import Counter
import json
from pathlib import Path

from benchmarks.run_eval import aggregate, evaluate_suite, load_manifest

ROOT = Path(__file__).resolve().parents[1]


def test_manifest_covers_both_suites():
    cases = load_manifest()
    assert Counter(case["suite"] for case in cases) == {"dev": 3, "validation": 15}
    for suite in ("dev", "validation"):
        listed = {case["path"] for case in cases if case["suite"] == suite}
        on_disk = {path.relative_to(ROOT).as_posix() for path in (ROOT / "benchmarks" / suite).glob("*.ts")}
        assert listed == on_disk
    assert len({case["id"] for case in cases}) == len(cases)


def test_development_defects_are_confirmed():
    results = evaluate_suite("dev")
    metrics = aggregate(results)
    assert metrics["total_cases"] == 3
    assert metrics["false_positives"] == 0
    assert metrics["defects_proven"] == 3
    assert metrics["evaluation_errors"] == 0
    assert all(case["verdict"] == "COUNTEREXAMPLE_PROVEN" and case["sandbox_confirmed"] for case in results)


def test_container_and_render_configuration():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    ignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
    render = (ROOT / "render.yaml").read_text(encoding="utf-8")
    assert "FROM node:22-slim" in dockerfile
    assert "FROM python:3.12-slim" in dockerfile
    assert "uvicorn services.verifier_api.app.main:app" in dockerfile
    assert "${PORT:-8000}" in dockerfile
    assert "apps/web/dist" in ignore and ".venv" in ignore and "node_modules" in ignore
    assert "runtime: docker" in render
    assert "healthCheckPath: /api/health" in render


def test_false_positive_rate_uses_valid_cases_as_denominator():
    rows = [
        {"expected_category": "VALID", "verdict": "COUNTEREXAMPLE_PROVEN", "sandbox_confirmed": True, "elapsed_ms": 2},
        {"expected_category": "VALID", "verdict": "UNSUPPORTED_CONSTRUCT", "sandbox_confirmed": False, "elapsed_ms": 4},
        {"expected_category": "DEFECTIVE", "verdict": "COUNTEREXAMPLE_PROVEN", "sandbox_confirmed": True, "elapsed_ms": 6},
    ]
    metrics = aggregate(rows)
    assert metrics["false_positives"] == 1
    assert metrics["false_positive_rate"] == 0.5
    assert metrics["defects_proven"] == 1
    assert metrics["honest_unsupported_or_inconclusive"] == 1
