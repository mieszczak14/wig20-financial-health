"""Shared helpers for the offline ingestion tests."""

from collections.abc import Callable
from pathlib import Path

import httpx

from wig20_analytics.ingestion.http import HttpClient

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "ingestion"

Handler = Callable[[httpx.Request], httpx.Response]


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def client_for(tmp_path: Path, handler: Handler) -> HttpClient:
    """Client wired to a mock transport, a throw-away cache and no backoff delay."""
    return HttpClient(transport=httpx.MockTransport(handler), cache_dir=tmp_path / "cache", backoff=0)


def serve(name: str) -> Handler:
    """Handler answering every request with the named fixture."""
    return lambda request: httpx.Response(200, content=fixture_bytes(name))
