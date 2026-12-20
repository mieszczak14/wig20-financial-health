"""HTTP client with an on-disk response cache and retries on transient failures."""

import hashlib
import json
import time
from pathlib import Path
from types import TracebackType
from typing import Any
from urllib.parse import urlencode

import httpx

from wig20_analytics.config import RAW_DIR, USER_AGENT

Params = dict[str, str | int]


class HttpClient:
    """Thin wrapper over `httpx.Client`.

    Retries `retries` times (exponential backoff) on 5xx responses and transport errors
    (timeouts included); any 4xx is raised immediately via `httpx.HTTPStatusError`.
    """

    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        cache_dir: Path | None = None,
        retries: int = 3,
        backoff: float = 1.0,
    ) -> None:
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True, transport=transport
        )
        self._cache_dir = cache_dir if cache_dir is not None else RAW_DIR / "http_cache"
        self._retries = retries
        self._backoff = backoff

    def __enter__(self) -> "HttpClient":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def get_bytes(self, url: str, *, params: Params | None = None, cache: bool = True) -> bytes:
        path = self._cache_dir / (_cache_key(url, params) + ".bin")
        if cache and path.exists():
            return path.read_bytes()
        content = self._send(url, params).content
        if cache:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            tmp.write_bytes(content)
            tmp.replace(path)  # atomic: an interrupted download never leaves a truncated cache entry
        return content

    def get_text(self, url: str, *, params: Params | None = None, cache: bool = False) -> str:
        # utf-8-sig drops a leading BOM (NBP XML files have one).
        return self.get_bytes(url, params=params, cache=cache).decode("utf-8-sig")

    def get_json(self, url: str, *, params: Params | None = None, cache: bool = False) -> Any:
        return json.loads(self.get_bytes(url, params=params, cache=cache))

    def _send(self, url: str, params: Params | None) -> httpx.Response:
        attempt = 0
        while True:
            try:
                resp = self._client.get(url, params=params)
                if resp.status_code < 500 or attempt >= self._retries:
                    return resp.raise_for_status()
            except httpx.TransportError:
                if attempt >= self._retries:
                    raise
            time.sleep(self._backoff * 2**attempt)
            attempt += 1


def _cache_key(url: str, params: Params | None) -> str:
    return hashlib.sha256((url + "?" + urlencode(sorted((params or {}).items()))).encode()).hexdigest()
