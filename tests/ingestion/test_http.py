from pathlib import Path

import httpx
import pytest

from wig20_analytics.config import USER_AGENT

from .helpers import client_for


def test_get_json_sends_user_agent_and_params(tmp_path: Path) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"ok": True})

    with client_for(tmp_path, handler) as client:
        assert client.get_json("https://x.test/api", params={"b": 2, "a": "x"}) == {"ok": True}
    assert seen[0].headers["user-agent"] == USER_AGENT
    assert dict(seen[0].url.params) == {"a": "x", "b": "2"}


def test_cache_hit_ignores_param_order(tmp_path: Path) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, text="payload")

    client = client_for(tmp_path, handler)
    assert client.get_text("https://x.test", params={"a": 1, "b": 2}, cache=True) == "payload"
    assert client.get_text("https://x.test", params={"b": 2, "a": 1}, cache=True) == "payload"
    assert calls == 1
    client.get_text("https://x.test", params={"a": 1, "b": 2})  # cache=False always goes to the network
    assert calls == 2


def test_get_bytes_caches_by_default(tmp_path: Path) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, content=b"\x00\x01")

    client = client_for(tmp_path, handler)
    assert client.get_bytes("https://x.test/f.zip") == b"\x00\x01"
    assert client.get_bytes("https://x.test/f.zip") == b"\x00\x01"
    assert calls == 1


def test_get_text_strips_bom(tmp_path: Path) -> None:
    client = client_for(tmp_path, lambda r: httpx.Response(200, content=b"\xef\xbb\xbf<a/>"))
    assert client.get_text("https://x.test") == "<a/>"


def test_retries_on_5xx_and_timeout_then_succeeds(tmp_path: Path) -> None:
    outcomes = iter([503, "timeout", 500, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        outcome = next(outcomes)
        if outcome == "timeout":
            raise httpx.ReadTimeout("slow", request=request)
        assert isinstance(outcome, int)
        return httpx.Response(outcome, text="done")

    assert client_for(tmp_path, handler).get_text("https://x.test") == "done"


def test_gives_up_after_three_retries(tmp_path: Path) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(502)

    with pytest.raises(httpx.HTTPStatusError):
        client_for(tmp_path, handler).get_text("https://x.test")
    assert calls == 4


def test_timeout_is_raised_after_retries(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("down", request=request)

    with pytest.raises(httpx.TimeoutException):
        client_for(tmp_path, handler).get_text("https://x.test")


def test_4xx_raises_without_retry(tmp_path: Path) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(404)

    with pytest.raises(httpx.HTTPStatusError) as err:
        client_for(tmp_path, handler).get_json("https://x.test")
    assert err.value.response.status_code == 404
    assert calls == 1
