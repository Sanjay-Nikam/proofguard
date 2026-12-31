"""End-to-end HTTP checks for the bundled business examples."""

import json

import pytest
from fastapi.testclient import TestClient

from services.verifier_api.app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_presets(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "domains": ["finance", "subscription", "order_state"],
                             "deno_ready": True}
    response = client.get("/api/presets")
    assert response.status_code == 200
    presets = response.json()
    assert [preset["domain"] for preset in presets] == ["finance", "subscription", "order_state"]
    assert all(set(preset) == {"id", "title", "domain", "description", "code"} for preset in presets)


@pytest.mark.parametrize("index", [0, 1, 2], ids=["finance", "subscription", "order"])
def test_verify_bundled_example(client: TestClient, index: int) -> None:
    preset = client.get("/api/presets").json()[index]
    response = client.post("/api/verify", json={"code": preset["code"], "domain": preset["domain"]})
    assert response.status_code == 200
    report = response.json()
    assert report["verdict"] == "COUNTEREXAMPLE_PROVEN"
    assert report["counterexample"]["sandbox_confirmed"] is True
    assert report["patch"]["liveness_witnesses_passed"] == 2


def test_repeat_request_uses_cache(client: TestClient) -> None:
    preset = client.get("/api/presets").json()[1]
    payload = {"code": preset["code"], "domain": "subscription"}
    first = client.post("/api/verify", json=payload)
    second = client.post("/api/verify", json=payload)
    assert first.status_code == second.status_code == 200
    assert first.headers["x-cache"] == "MISS"
    assert second.headers["x-cache"] == "HIT"
    assert first.json() == second.json()


def test_stream_has_ordered_events_and_report(client: TestClient) -> None:
    preset = client.get("/api/presets").json()[2]
    response = client.post("/api/verify/stream", json={"code": preset["code"]})
    assert response.status_code == 200
    assert response.headers["x-accel-buffering"] == "no"
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["content-type"].startswith("text/event-stream")
    blocks = [block.splitlines() for block in response.text.strip().split("\n\n")]
    assert [block[0] for block in blocks] == [
        "event: ast_parse", "event: z3_solve", "event: deno_confirm",
        "event: patch_verify", "event: complete",
    ]
    complete = json.loads(blocks[-1][1].removeprefix("data: "))
    assert complete["report"]["verdict"] == "COUNTEREXAMPLE_PROVEN"


def test_oversized_utf8_payload_is_rejected(client: TestClient) -> None:
    response = client.post("/api/verify", json={"code": "é" * 8000})
    assert response.status_code == 413
    assert client.post("/api/verify/stream", json={"code": "x" * 15361}).status_code == 413


def test_unsupported_requests_are_explicit(client: TestClient) -> None:
    preset = client.get("/api/presets").json()[0]
    unsupported = client.post("/api/verify", json={"code": "export const x = 1;"})
    assert unsupported.status_code == 200
    assert unsupported.json()["verdict"] == "UNSUPPORTED_CONSTRUCT"
    assert unsupported.json()["reason"]
    assert client.post("/api/verify", json={"code": preset["code"], "domain": "subscription"}).status_code == 422
    assert client.post("/api/verify", json={"code": preset["code"], "include_fuzzer": True}).status_code == 501
    assert client.post("/api/verify", json={"code": preset["code"], "include_edge_checks": True}).status_code == 501

def test_cached_stream_reports_cache_hit(client: TestClient) -> None:
    preset = client.get("/api/presets").json()[0]
    payload = {"code": preset["code"]}
    assert client.post("/api/verify", json=payload).status_code == 200
    response = client.post("/api/verify/stream", json=payload)
    blocks = [block.splitlines() for block in response.text.strip().split("\n\n")]
    assert [block[0] for block in blocks] == ["event: ast_parse", "event: cache_hit", "event: complete"]
    assert json.loads(blocks[-1][1].removeprefix("data: "))["cache"] == "HIT"

@pytest.mark.parametrize("index", [0, 1, 2], ids=["finance", "subscription", "order"])
def test_supported_edited_examples(client: TestClient, index: int) -> None:
    preset = client.get("/api/presets").json()[index]
    original = preset["code"]
    if index == 0:
        marker = "  if (amount > senderBalance) {"
        buggy = original.replace(marker, "  if (amount < 0) return { ok: false, senderBalance, receiverBalance };\n" + marker)
        fixed = original.replace(marker, "  if (amount <= 0) return { ok: false, senderBalance, receiverBalance };\n" + marker)
    elif index == 1:
        marker = "  if (tier !== "
        buggy = original.replace(marker, "  if (currentDay >= planExpiresDay) return false;\n" + marker)
        fixed = original.replace(marker, "  if (currentDay > planExpiresDay) return false;\n" + marker)
    else:
        marker = '  if (currentStatus === "CANCELLED" && nextStatus === "REFUNDED") return true;'
        buggy = original.replace(marker, marker.replace('"REFUNDED"', '"PAID"'))
        fixed = original.replace(marker, '  if (currentStatus === "CANCELLED" || currentStatus === "FAILED" || '
                                 'currentStatus === "REFUNDED" || currentStatus === "DELIVERED") return false;\n' + marker)
    for code, verdict in ((buggy, "COUNTEREXAMPLE_PROVEN"), (fixed, "VERIFIED_BOUNDED")):
        edited = "// Local edit\n" + code.replace("\n  ", "\n    ")
        assert edited != original
        response = client.post("/api/verify", json={"code": edited, "domain": preset["domain"]})
        assert response.status_code == 200, response.text
        assert response.json()["verdict"] == verdict, response.text


def test_unsupported_stream_completes_without_verification(client: TestClient) -> None:
    response = client.post("/api/verify/stream", json={"code": "export function example() { return 1; }"})
    blocks = [block.splitlines() for block in response.text.strip().split("\n\n")]
    assert [block[0] for block in blocks] == ["event: complete"]
    result = json.loads(blocks[0][1].removeprefix("data: "))
    assert result["report"]["verdict"] == "UNSUPPORTED_CONSTRUCT"

def test_supported_edit_stream(client: TestClient) -> None:
    preset = client.get("/api/presets").json()[0]
    marker = "  if (amount > senderBalance) {"
    code = preset["code"].replace(marker, "  if (amount <= 0) return { ok: false, senderBalance, receiverBalance };\n" + marker)
    response = client.post("/api/verify/stream", json={"code": "// Edited\n" + code})
    assert response.status_code == 200
    blocks = [block.splitlines() for block in response.text.strip().split("\n\n")]
    assert [block[0] for block in blocks] == [
        "event: ast_parse", "event: z3_solve", "event: deno_confirm", "event: complete",
    ]
    report = json.loads(blocks[-1][1].removeprefix("data: "))["report"]
    assert report["verdict"] == "VERIFIED_BOUNDED"
