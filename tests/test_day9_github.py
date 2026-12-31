"""GitHub URL loader tests with a local HTTP transport and real verification."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from services.verifier_api.app import github_loader
from services.verifier_api.app.main import app, run_custom_with_deadline, VerificationDeadlineExceeded
from upload_fixtures import SAFE_WALLET

SHARED = "https://github.com/example/project/blob/main/src/wallet.ts"
RAW = "https://raw.githubusercontent.com/example/project/main/src/wallet.ts"


@pytest.fixture
def client():
    with TestClient(app) as instance:
        yield instance


def upstream(monkeypatch, response):
    requests = []

    def handler(request):
        requests.append(str(request.url))
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(github_loader, "github_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    return requests


@pytest.mark.parametrize("url", [SHARED + "?plain=1#L2", RAW])
def test_fetch_normalizes_blob_and_raw(client, monkeypatch, url):
    content = b"\xef\xbb\xbfexport function f() {\r\n return 1;\r\n}\r\n"
    requests = upstream(monkeypatch, httpx.Response(200, content=content))
    response = client.post("/api/github/fetch", json={"url": url})
    assert response.status_code == 200
    data = response.json()
    assert requests == [RAW]
    assert data == {"code": content.decode("utf-8-sig"), "filename": "wallet.ts",
                    "source_url": SHARED if url.startswith(SHARED) else RAW,
                    "raw_url": RAW, "size_bytes": len(content)}


@pytest.mark.parametrize("url", ["https://example.com/a/b/main/file.ts", "https://github.com.example.com/a/b/blob/main/file.ts",
                                 "http://github.com/a/b/blob/main/file.ts", "https://github.com/a/b/tree/main/file.ts",
                                 "https://github.com/a/b/blob/main/file.js"])
def test_invalid_urls_do_not_fetch(client, monkeypatch, url):
    requests = upstream(monkeypatch, httpx.Response(200, content=b"unused"))
    response = client.post("/api/github/fetch", json={"url": url})
    assert response.status_code == 400 and response.json()["detail"]
    assert requests == []


@pytest.mark.parametrize(("response", "status", "message"), [
    (httpx.Response(200, content=b"x" * (50 * 1024 + 1)), 413, "50 KiB"),
    (httpx.Response(404), 404, "not found"),
    (httpx.Response(200, content=b"  \r\n"), 422, "empty"),
    (httpx.Response(200, content=b"\xff"), 400, "UTF-8"),
    (httpx.ReadTimeout("timed out"), 504, "timed out"),
])
def test_upstream_errors(client, monkeypatch, response, status, message):
    upstream(monkeypatch, response)
    result = client.post("/api/github/fetch", json={"url": SHARED})
    assert result.status_code == status
    assert message in result.json()["detail"]


def test_fetched_crlf_annotations_verify_as_multipart(client, monkeypatch):
    source = b"\xef\xbb\xbf" + SAFE_WALLET.replace("\n", "\r\n").encode("utf-8")
    upstream(monkeypatch, httpx.Response(200, content=source))
    fetched = client.post("/api/github/fetch", json={"url": SHARED}).json()
    response = client.post("/api/verify/custom", files={"file": (fetched["filename"], fetched["code"].encode("utf-8"))},
                           data={"invariant": "", "language": "typescript"})
    assert response.status_code == 200
    assert response.json()["verdict"] == "VERIFIED_BOUNDED", response.text


def test_custom_deadline_returns_504(client, monkeypatch):
    monkeypatch.setenv("VERIFIER_TIMEOUT_SECONDS", "0.0001")
    response = client.post("/api/verify/custom", json={"code": SAFE_WALLET})
    assert response.status_code == 504
    assert "timed out" in response.json()["detail"]


def test_custom_stream_deadline_reports_stopped_pipeline(client, monkeypatch):
    monkeypatch.setenv("VERIFIER_TIMEOUT_SECONDS", "0.0001")
    response = client.post("/api/verify/custom", json={"code": SAFE_WALLET},
                           headers={"Accept": "text/event-stream"})
    frames = [frame.splitlines() for frame in response.text.strip().split("\n\n")]
    report = json.loads(frames[-1][1][6:])["report"]
    assert report["verdict"] == "INCONCLUSIVE_SOLVER_UNKNOWN"
    assert "timed out" in report["reason"]
    assert "error" in report["pipeline"].values() and report["pipeline"]["complete"] != "passed"


def test_expired_queued_verification_is_removed(monkeypatch):
    monkeypatch.setenv("VERIFIER_TIMEOUT_SECONDS", "0.001")

    async def check():
        state = SimpleNamespace(slots=asyncio.Semaphore(0), custom_tasks=set())
        request = SimpleNamespace(app=SimpleNamespace(state=state))
        with pytest.raises(VerificationDeadlineExceeded):
            await run_custom_with_deadline(request, SAFE_WALLET, "", None)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert not state.custom_tasks

    asyncio.run(check())


@pytest.mark.parametrize(("filename", "rule"), [
    ("finance_01_negative_transfer.ts", "result.receiverBalance >= input.receiverBalance"),
    ("subscription_01_expired_plan.ts", "currentDay <= planExpiresDay"),
])
def test_workspace_examples_are_verifiable(client, monkeypatch, filename, rule):
    source = (Path(__file__).resolve().parents[1] / "benchmarks" / "dev" / filename).read_bytes()
    upstream(monkeypatch, httpx.Response(200, content=source))
    fetched = client.post("/api/github/fetch", json={"url":
        f"https://github.com/Sanjay-Nikam/proofguard/blob/main/benchmarks/dev/{filename}"}).json()
    response = client.post("/api/verify/custom", files={"file": (filename, fetched["code"].encode())},
                           data={"invariant": rule})
    assert response.status_code == 200
    assert response.json()["verdict"] == "COUNTEREXAMPLE_PROVEN", response.text
