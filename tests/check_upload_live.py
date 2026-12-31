"""Run real multipart uploads against a temporary local Uvicorn instance.

Run with the project interpreter using `python tests/check_upload_live.py`.
"""

import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import httpx

from upload_fixtures import write_upload_fixtures

ROOT = Path(__file__).resolve().parents[1]


def upload(client: httpx.Client, path: Path) -> httpx.Response:
    with path.open("rb") as file:
        return client.post("/api/verify/custom", files={"file": (path.name, file, "text/plain")},
                           data={"invariant": "", "language": "typescript"},
                           headers={"Accept": "text/event-stream"})


def report(response: httpx.Response) -> dict:
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    frames = [frame.splitlines() for frame in response.text.strip().split("\n\n")]
    assert frames[-1][0] == "event: complete", response.text
    return json.loads(frames[-1][1][6:])["report"]


def main() -> None:
    with TemporaryDirectory(prefix="proofguard-uploads-") as temp:
        directory = Path(temp)
        files = write_upload_fixtures(directory)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        env = os.environ.copy()
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
        flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        with (directory / "uvicorn.log").open("w", encoding="utf-8") as log:
            server = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "services.verifier_api.app.main:app",
                 "--host", "127.0.0.1", "--port", str(port)],
                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, creationflags=flags,
            )
            try:
                with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30, trust_env=False) as client:
                    deadline = time.monotonic() + 20
                    while time.monotonic() < deadline and server.poll() is None:
                        try:
                            if client.get("/api/health", timeout=1).status_code == 200:
                                break
                        except httpx.TransportError:
                            pass
                        time.sleep(0.1)
                    else:
                        raise RuntimeError("Uvicorn did not become ready")

                    buggy = report(upload(client, files["buggy_wallet.ts"]))
                    assert buggy["verdict"] == "COUNTEREXAMPLE_PROVEN" and buggy["counterexample"]["sandbox_confirmed"]
                    assert buggy["pipeline"]["complete"] != "passed" and buggy["fix_available"]
                    print("buggy_wallet.ts: 200 SSE, counterexample, verified fix available")
                    fixed = directory / "fixed_wallet.ts"
                    fixed.write_bytes(buggy["suggested_fix"]["source"].encode("utf-8"))
                    verified = report(upload(client, fixed))
                    assert verified["verdict"] == "VERIFIED_BOUNDED" and set(verified["pipeline"].values()) == {"passed"}
                    print("fixed_wallet.ts: 200 SSE, VERIFIED_BOUNDED, all stages passed")
                    for name in ("safe_wallet.ts", "bom_crlf.ts"):
                        safe = report(upload(client, files[name]))
                        assert safe["verdict"] == "VERIFIED_BOUNDED" and set(safe["pipeline"].values()) == {"passed"}
                        print(f"{name}: 200 SSE, VERIFIED_BOUNDED, all stages passed")
                    unsupported = report(upload(client, files["unsupported_loop.ts"]))
                    assert unsupported["verdict"] == "UNSUPPORTED_CONSTRUCT" and not unsupported["fix_available"]
                    assert unsupported["pipeline"]["ast_parse"] == "error" and unsupported["fix_unavailable_reason"]
                    print("unsupported_loop.ts: 200 SSE, AST error, fix unavailable")
                    for name, status, message in (("oversized.ts", 413, "50 KiB"), ("invalid_ext.txt", 400, ".ts"),
                                                  ("empty.ts", 422, "Code is required"), ("invalid_utf8.ts", 400, "UTF-8")):
                        response = upload(client, files[name])
                        assert response.status_code == status and message in response.json()["detail"]
                        print(f"{name}: {status}, {response.json()['detail']}")
            finally:
                if server.poll() is None:
                    if os.name == "nt":
                        try:
                            server.send_signal(signal.CTRL_BREAK_EVENT)
                        except OSError:
                            server.terminate()
                    else:
                        server.terminate()
                    try:
                        server.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait()
        print("Uvicorn stopped; temporary files removed on exit.")


if __name__ == "__main__":
    main()
