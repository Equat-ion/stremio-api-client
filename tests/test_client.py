"""Tests for AddonClient (sync and async)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from pytest_httpx import HTTPXMock

from stremio_addon_client import AddonClient
from stremio_addon_client.models.manifest import AddonManifest
from stremio_addon_client.models.meta import Meta, MetaPreview
from stremio_addon_client.models.stream import Stream

FIXTURES = Path(__file__).parent / "fixtures"
BASE = "https://v3-cinemeta.strem.io"
MANIFEST_URL = f"{BASE}/manifest.json"


def _fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


# ── Sync tests ──────────────────────────────────────────────────────────────

class TestAddonClientSync:
    def test_base_url_derived(self) -> None:
        client = AddonClient(MANIFEST_URL)
        assert client.base_url == BASE

    def test_base_url_no_manifest_suffix(self) -> None:
        client = AddonClient(BASE + "/")
        assert client.base_url == BASE

    def test_fetch_manifest(self, httpx_mock: HTTPXMock, manifest_data: dict) -> None:
        httpx_mock.add_response(
            url=MANIFEST_URL,
            content=json.dumps(manifest_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            m = client.fetch_manifest()

        assert isinstance(m, AddonManifest)
        assert m.addon_id == "com.linvo.cinemeta"
        assert client.addon_id == "com.linvo.cinemeta"
        assert client.addon_name == "Cinemeta"

    def test_fetch_manifest_cached(self, httpx_mock: HTTPXMock, manifest_data: dict) -> None:
        httpx_mock.add_response(
            url=MANIFEST_URL,
            content=json.dumps(manifest_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            m1 = client.fetch_manifest()
            m2 = client.fetch_manifest()  # should hit cache — only one HTTP call

        assert m1 is m2  # same object from cache

    def test_fetch_catalog(self, httpx_mock: HTTPXMock, catalog_data: dict) -> None:
        url = f"{BASE}/catalog/movie/top.json"
        httpx_mock.add_response(
            url=url,
            content=json.dumps(catalog_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            result = client.fetch_catalog("movie", "top")

        assert len(result) == 2
        assert all(isinstance(m, MetaPreview) for m in result)
        assert result[0].meta_id == "tt0120338"
        assert result[1].meta_id == "tt0816692"

    def test_fetch_catalog_with_extra(self, httpx_mock: HTTPXMock, catalog_data: dict) -> None:
        from urllib.parse import quote, urlencode
        extra = {"genre": "Drama", "skip": "0"}
        encoded = "/" + quote(urlencode(extra), safe="")
        url = f"{BASE}/catalog/movie/top{encoded}.json"
        httpx_mock.add_response(
            url=url,
            content=json.dumps(catalog_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            result = client.fetch_catalog("movie", "top", extra=extra)

        assert len(result) == 2

    def test_fetch_meta_movie(self, httpx_mock: HTTPXMock, meta_movie_data: dict) -> None:
        url = f"{BASE}/meta/movie/tt0120338.json"
        httpx_mock.add_response(
            url=url,
            content=json.dumps(meta_movie_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            m = client.fetch_meta("movie", "tt0120338")

        assert isinstance(m, Meta)
        assert m.meta_id == "tt0120338"
        assert "Leonardo DiCaprio" in m.cast

    def test_fetch_meta_missing(self, httpx_mock: HTTPXMock) -> None:
        url = f"{BASE}/meta/movie/tt9999999.json"
        httpx_mock.add_response(
            url=url,
            content=b'{"meta": null}',
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            result = client.fetch_meta("movie", "tt9999999")

        assert result is None

    def test_fetch_streams(self, httpx_mock: HTTPXMock, streams_data: dict) -> None:
        url = f"{BASE}/stream/movie/tt0120338.json"
        httpx_mock.add_response(
            url=url,
            content=json.dumps(streams_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            result = client.fetch_streams("movie", "tt0120338")

        assert len(result) == 4
        assert all(isinstance(s, Stream) for s in result)

    def test_fetch_subtitles(self, httpx_mock: HTTPXMock) -> None:
        url = f"{BASE}/subtitles/movie/tt0120338.json"
        payload = {"subtitles": [{"url": "https://example.com/sub.srt", "lang": "en"}]}
        httpx_mock.add_response(
            url=url,
            content=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            result = client.fetch_subtitles("movie", "tt0120338")

        assert len(result) == 1
        assert result[0]["lang"] == "en"

    def test_fetch_streams_empty(self, httpx_mock: HTTPXMock) -> None:
        url = f"{BASE}/stream/movie/tt9999999.json"
        httpx_mock.add_response(
            url=url,
            content=b'{"streams": []}',
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            result = client.fetch_streams("movie", "tt9999999")

        assert result == []

    def test_http_error_raises(self, httpx_mock: HTTPXMock) -> None:
        httpx_mock.add_response(url=MANIFEST_URL, status_code=404)
        with AddonClient(MANIFEST_URL) as client:
            with pytest.raises(httpx.HTTPStatusError):
                client.fetch_manifest()

    def test_invalidate_cache_prefix(self, httpx_mock: HTTPXMock, catalog_data: dict) -> None:
        url = f"{BASE}/catalog/movie/top.json"
        httpx_mock.add_response(
            url=url,
            content=json.dumps(catalog_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        httpx_mock.add_response(
            url=url,
            content=json.dumps(catalog_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            client.fetch_catalog("movie", "top")
            client.invalidate_cache("catalog")
            client.fetch_catalog("movie", "top")  # must re-fetch

    def test_invalidate_cache_all(self, httpx_mock: HTTPXMock, manifest_data: dict) -> None:
        httpx_mock.add_response(
            url=MANIFEST_URL,
            content=json.dumps(manifest_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        httpx_mock.add_response(
            url=MANIFEST_URL,
            content=json.dumps(manifest_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        with AddonClient(MANIFEST_URL) as client:
            client.fetch_manifest()
            client.invalidate_cache()
            client.fetch_manifest()  # must re-fetch

    def test_repr(self) -> None:
        client = AddonClient(MANIFEST_URL)
        assert "AddonClient" in repr(client)


# ── Async tests ─────────────────────────────────────────────────────────────

class TestAddonClientAsync:
    async def test_async_fetch_manifest(
        self, httpx_mock: HTTPXMock, manifest_data: dict
    ) -> None:
        httpx_mock.add_response(
            url=MANIFEST_URL,
            content=json.dumps(manifest_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        async with AddonClient(MANIFEST_URL) as client:
            m = await client.async_fetch_manifest()

        assert isinstance(m, AddonManifest)
        assert m.addon_id == "com.linvo.cinemeta"

    async def test_async_fetch_catalog(
        self, httpx_mock: HTTPXMock, catalog_data: dict
    ) -> None:
        url = f"{BASE}/catalog/movie/top.json"
        httpx_mock.add_response(
            url=url,
            content=json.dumps(catalog_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        async with AddonClient(MANIFEST_URL) as client:
            result = await client.async_fetch_catalog("movie", "top")

        assert len(result) == 2

    async def test_async_fetch_meta(
        self, httpx_mock: HTTPXMock, meta_movie_data: dict
    ) -> None:
        url = f"{BASE}/meta/movie/tt0120338.json"
        httpx_mock.add_response(
            url=url,
            content=json.dumps(meta_movie_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        async with AddonClient(MANIFEST_URL) as client:
            m = await client.async_fetch_meta("movie", "tt0120338")

        assert isinstance(m, Meta)
        assert m.name == "Titanic"

    async def test_async_fetch_streams(
        self, httpx_mock: HTTPXMock, streams_data: dict
    ) -> None:
        url = f"{BASE}/stream/movie/tt0120338.json"
        httpx_mock.add_response(
            url=url,
            content=json.dumps(streams_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        async with AddonClient(MANIFEST_URL) as client:
            result = await client.async_fetch_streams("movie", "tt0120338")

        assert len(result) == 4

    async def test_async_fetch_subtitles(self, httpx_mock: HTTPXMock) -> None:
        url = f"{BASE}/subtitles/movie/tt0120338.json"
        payload = {"subtitles": [{"url": "https://example.com/sub.vtt", "lang": "fr"}]}
        httpx_mock.add_response(
            url=url,
            content=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        async with AddonClient(MANIFEST_URL) as client:
            result = await client.async_fetch_subtitles("movie", "tt0120338")

        assert result[0]["lang"] == "fr"

    async def test_async_without_context_manager_raises(self) -> None:
        client = AddonClient(MANIFEST_URL)
        with pytest.raises(RuntimeError, match="async context manager"):
            await client.async_fetch_manifest()

    async def test_async_cached(
        self, httpx_mock: HTTPXMock, manifest_data: dict
    ) -> None:
        httpx_mock.add_response(
            url=MANIFEST_URL,
            content=json.dumps(manifest_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        async with AddonClient(MANIFEST_URL) as client:
            m1 = await client.async_fetch_manifest()
            m2 = await client.async_fetch_manifest()

        assert m1 is m2
