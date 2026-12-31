"""Load a public TypeScript file from a GitHub file URL."""

from __future__ import annotations

import asyncio
from urllib.parse import quote, unquote, urlsplit, urlunsplit

import httpx
from fastapi import HTTPException

MAX_BYTES = 50 * 1024
HTTP_TIMEOUT_SECONDS = 10.0


def github_urls(value: str) -> tuple[str, str, str]:
    """Return the canonical source URL, raw URL and filename."""
    try:
        parts = urlsplit(value.strip())
        host = parts.hostname
        if (parts.scheme != "https" or host not in {"github.com", "raw.githubusercontent.com"}
                or parts.username is not None or parts.password is not None or parts.port is not None):
            raise ValueError
        path = unquote(parts.path, errors="strict")
        segments = path.split("/")[1:]
        if (not path.startswith("/") or any(not s or s in {".", ".."} for s in segments)
                or any(ord(c) < 32 or c == "\\" for c in path)):
            raise ValueError
        if host == "github.com":
            if len(segments) < 5 or segments[2] != "blob":
                raise ValueError
            raw_segments = segments[:2] + segments[3:]
        else:
            if len(segments) < 4:
                raise ValueError
            raw_segments = segments
        filename = raw_segments[-1]
        if not filename.endswith(".ts"):
            raise HTTPException(400, "The GitHub URL must point to a .ts file.")
        raw_path = "/" + "/".join(quote(s, safe="") for s in raw_segments)
        source_path = "/" + "/".join(quote(s, safe="") for s in segments)
        return (urlunsplit(("https", host, source_path, "", "")),
                "https://raw.githubusercontent.com" + raw_path, filename)
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(400, "Enter a GitHub file URL or a raw.githubusercontent.com URL.") from exc


def github_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS, follow_redirects=False)


async def fetch_github_file(url: str) -> dict[str, str | int]:
    source_url, raw_url, filename = github_urls(url)
    try:
        async with asyncio.timeout(HTTP_TIMEOUT_SECONDS):
            async with github_client() as client:
                async with client.stream("GET", raw_url) as response:
                    if response.status_code == 404:
                        raise HTTPException(404, "GitHub file not found. Check the repository, ref and path.")
                    if response.status_code != 200:
                        raise HTTPException(502, f"GitHub returned HTTP {response.status_code}.")
                    data = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        data.extend(chunk)
                        if len(data) > MAX_BYTES:
                            raise HTTPException(413, "GitHub file exceeds 50 KiB.")
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise HTTPException(504, "GitHub request timed out after 10 seconds.") from exc
    except httpx.RequestError as exc:
        raise HTTPException(502, "Could not download the GitHub file. Please try again.") from exc
    try:
        code = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(400, "GitHub file must be UTF-8 text.") from exc
    if not code.strip():
        raise HTTPException(422, "GitHub file is empty.")
    return {"code": code, "filename": filename, "source_url": source_url,
            "raw_url": raw_url, "size_bytes": len(data)}
