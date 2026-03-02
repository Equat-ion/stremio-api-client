"""
HTTP client for a single Stremio addon endpoint.

Synchronous example::

    from stremio_addon_client import AddonClient

    client = AddonClient("https://v3-cinemeta.strem.io/manifest.json")
    manifest = client.fetch_manifest()
    metas    = client.fetch_catalog("movie", "top")
    meta     = client.fetch_meta("movie", "tt0120338")
    streams  = client.fetch_streams("movie", "tt0120338")

Asynchronous example::

    import asyncio
    from stremio_addon_client import AddonClient

    async def main():
        async with AddonClient("https://v3-cinemeta.strem.io/manifest.json") as client:
            manifest = await client.async_fetch_manifest()
            metas    = await client.async_fetch_catalog("movie", "top")

    asyncio.run(main())

Cache TTL policy (configurable at construction time):

- catalogs  : 10 minutes
- meta      : 6 hours
- streams   : 1 minute
- manifest  : 24 hours

Documentation:
    https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/README.md
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any
from urllib.parse import quote, urlencode

import httpx

from .models.manifest import AddonManifest
from .models.meta import Meta, MetaPreview
from .models.stream import Stream

log = logging.getLogger(__name__)

# ── Default TTL constants (seconds) ────────────────────────────────────────
_TTL_MANIFEST: float = 86_400  # 24 h
_TTL_CATALOG: float = 600  # 10 min
_TTL_META: float = 21_600  # 6 h
_TTL_STREAMS: float = 60  # 1 min
_TTL_SUBTITLES: float = 600  # 10 min

_DEFAULT_TIMEOUT: float = 15.0
_DEFAULT_HEADERS: dict[str, str] = {
    "Accept": "application/json",
    "User-Agent": "stremio-addon-client/0.1 (Python)",
}


class _CacheEntry:
    """Simple TTL cache entry."""

    __slots__ = ("value", "expires_at")

    def __init__(self, value: Any, ttl: float) -> None:
        self.value = value
        self.expires_at = time.monotonic() + ttl

    def is_valid(self) -> bool:
        return time.monotonic() < self.expires_at


class AddonClient:
    """HTTP client for a single Stremio addon.

    Supports both synchronous and asynchronous usage.  The async methods
    require the client to be used as an async context manager::

        async with AddonClient(url) as client:
            manifest = await client.async_fetch_manifest()

    For sync-only usage, no context manager is needed.

    Thread safety: the internal cache is protected by a :class:`threading.Lock`
    so the same instance may be shared across threads safely.

    Args:
        manifest_url: Full URL to the addon's ``manifest.json``.
        timeout: HTTP request timeout in seconds (default ``15``).
        ttl_manifest: Cache TTL for the manifest response.
        ttl_catalog: Cache TTL for catalog responses.
        ttl_meta: Cache TTL for meta responses.
        ttl_streams: Cache TTL for stream responses.
        ttl_subtitles: Cache TTL for subtitle responses.
    """

    def __init__(
        self,
        manifest_url: str,
        *,
        timeout: float = _DEFAULT_TIMEOUT,
        ttl_manifest: float = _TTL_MANIFEST,
        ttl_catalog: float = _TTL_CATALOG,
        ttl_meta: float = _TTL_META,
        ttl_streams: float = _TTL_STREAMS,
        ttl_subtitles: float = _TTL_SUBTITLES,
    ) -> None:
        self.manifest_url: str = manifest_url.strip()
        #: Base URL derived by stripping ``/manifest.json`` from :attr:`manifest_url`.
        self.base_url: str = (
            self.manifest_url[: -len("/manifest.json")]
            if self.manifest_url.endswith("/manifest.json")
            else self.manifest_url.rstrip("/")
        )
        #: ``id`` field from the manifest (populated after :meth:`fetch_manifest`).
        self.addon_id: str = ""
        #: ``name`` field from the manifest (populated after :meth:`fetch_manifest`).
        self.addon_name: str = ""

        self._timeout = timeout
        self._ttl: dict[str, float] = {
            "manifest": ttl_manifest,
            "catalog": ttl_catalog,
            "meta": ttl_meta,
            "streams": ttl_streams,
            "subtitles": ttl_subtitles,
        }
        self._cache: dict[str, _CacheEntry] = {}
        self._lock = threading.Lock()
        self._sync_client = httpx.Client(
            headers=_DEFAULT_HEADERS, timeout=timeout, follow_redirects=True
        )
        self._async_client: httpx.AsyncClient | None = None

    # ------------------------------------------------------------------
    # Context-manager support (async)
    # ------------------------------------------------------------------
    async def __aenter__(self) -> AddonClient:
        self._async_client = httpx.AsyncClient(
            headers=_DEFAULT_HEADERS, timeout=self._timeout, follow_redirects=True
        )
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._async_client is not None:
            await self._async_client.aclose()
            self._async_client = None

    def close(self) -> None:
        """Close the underlying synchronous HTTP client."""
        self._sync_client.close()

    def __enter__(self) -> AddonClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _get_cached(self, key: str) -> Any | None:
        with self._lock:
            entry = self._cache.get(key)
        if entry and entry.is_valid():
            log.debug("[AddonClient] cache hit: %s", key)
            return entry.value
        return None

    def _set_cached(self, key: str, value: Any, ttl: float) -> None:
        with self._lock:
            self._cache[key] = _CacheEntry(value, ttl)

    def _get(self, url: str) -> dict[str, Any]:
        """Perform a synchronous GET and return parsed JSON."""
        log.debug("[AddonClient] GET %s", url)
        resp = self._sync_client.get(url)
        resp.raise_for_status()
        return resp.json()  # type: ignore[no-any-return]

    async def _aget(self, url: str) -> dict[str, Any]:
        """Perform an asynchronous GET and return parsed JSON."""
        log.debug("[AddonClient] async GET %s", url)
        if self._async_client is None:
            raise RuntimeError(
                "AddonClient must be used as an async context manager for async methods."
            )
        resp = await self._async_client.get(url)
        resp.raise_for_status()
        return resp.json()  # type: ignore[no-any-return]

    @staticmethod
    def _encode_extra(extra: dict[str, Any]) -> str:
        """Encode extra args into a URL path segment per the Stremio spec."""
        if not extra:
            return ""
        return "/" + quote(urlencode(extra), safe="")

    # ------------------------------------------------------------------
    # Synchronous API
    # ------------------------------------------------------------------
    def fetch_manifest(self) -> AddonManifest:
        """Fetch and return the addon manifest.

        Results are cached for :attr:`ttl_manifest` seconds.

        Returns:
            An :class:`~stremio_addon_client.models.AddonManifest` instance.

        Raises:
            httpx.HTTPStatusError: On HTTP 4xx / 5xx responses.
            httpx.RequestError: On network / timeout errors.
        """
        cache_key = f"manifest:{self.manifest_url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = self._get(self.manifest_url)
        manifest = AddonManifest.from_dict(data, manifest_url=self.manifest_url)
        self._set_cached(cache_key, manifest, self._ttl["manifest"])
        self.addon_id = manifest.addon_id
        self.addon_name = manifest.name
        return manifest

    def fetch_catalog(
        self,
        type_: str,
        catalog_id: str,
        extra: dict[str, Any] | None = None,
    ) -> list[MetaPreview]:
        """Fetch catalog items from the addon.

        Args:
            type_: Content type, e.g. ``"movie"``, ``"series"``.
            catalog_id: The catalog's ``id`` from the manifest.
            extra: Optional extra arguments (``search``, ``genre``, ``skip``, …).

        Returns:
            A list of :class:`~stremio_addon_client.models.MetaPreview` objects.

        Raises:
            httpx.HTTPStatusError: On HTTP 4xx / 5xx responses.
        """
        extra_seg = self._encode_extra(extra or {})
        url = f"{self.base_url}/catalog/{type_}/{catalog_id}{extra_seg}.json"
        cache_key = f"catalog:{url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = self._get(url)
        result = [
            MetaPreview.from_dict(m, addon_id=self.addon_id)
            for m in (data.get("metas", []) or [])
        ]
        self._set_cached(cache_key, result, self._ttl["catalog"])
        return result

    def fetch_meta(self, type_: str, id_: str) -> Meta | None:
        """Fetch full metadata for a single item.

        Args:
            type_: Content type, e.g. ``"movie"``, ``"series"``.
            id_: Content identifier, e.g. ``"tt0120338"``.

        Returns:
            A :class:`~stremio_addon_client.models.Meta` instance, or
            ``None`` if the addon did not provide a ``meta`` key.

        Raises:
            httpx.HTTPStatusError: On HTTP 4xx / 5xx responses.
        """
        url = f"{self.base_url}/meta/{type_}/{id_}.json"
        cache_key = f"meta:{url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = self._get(url)
        raw_meta = data.get("meta")
        if not raw_meta:
            return None
        result = Meta.from_dict(raw_meta, addon_id=self.addon_id)
        self._set_cached(cache_key, result, self._ttl["meta"])
        return result

    def fetch_streams(self, type_: str, video_id: str) -> list[Stream]:
        """Fetch playable streams for a video.

        Args:
            type_: Content type, e.g. ``"movie"``, ``"series"``.
            video_id: Video identifier, e.g. ``"tt0120338"`` or ``"tt1234:1:1"``.

        Returns:
            A list of :class:`~stremio_addon_client.models.Stream` objects.

        Raises:
            httpx.HTTPStatusError: On HTTP 4xx / 5xx responses.
        """
        url = f"{self.base_url}/stream/{type_}/{video_id}.json"
        cache_key = f"streams:{url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = self._get(url)
        result = [
            Stream.from_dict(s, addon_id=self.addon_id, addon_name=self.addon_name)
            for s in (data.get("streams", []) or [])
        ]
        self._set_cached(cache_key, result, self._ttl["streams"])
        return result

    def fetch_subtitles(
        self,
        type_: str,
        id_: str,
        extra: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch subtitle tracks for a video.

        Args:
            type_: Content type.
            id_: Video identifier.
            extra: Optional extra arguments (``videoHash``, ``videoSize``, …).

        Returns:
            A list of raw subtitle track dicts.

        Raises:
            httpx.HTTPStatusError: On HTTP 4xx / 5xx responses.
        """
        extra_seg = self._encode_extra(extra or {})
        url = f"{self.base_url}/subtitles/{type_}/{id_}{extra_seg}.json"
        cache_key = f"subtitles:{url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = self._get(url)
        result: list[dict[str, Any]] = list(data.get("subtitles", []) or [])
        self._set_cached(cache_key, result, self._ttl["subtitles"])
        return result

    # ------------------------------------------------------------------
    # Asynchronous API
    # ------------------------------------------------------------------
    async def async_fetch_manifest(self) -> AddonManifest:
        """Async version of :meth:`fetch_manifest`.

        Returns:
            An :class:`~stremio_addon_client.models.AddonManifest` instance.
        """
        cache_key = f"manifest:{self.manifest_url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = await self._aget(self.manifest_url)
        manifest = AddonManifest.from_dict(data, manifest_url=self.manifest_url)
        self._set_cached(cache_key, manifest, self._ttl["manifest"])
        self.addon_id = manifest.addon_id
        self.addon_name = manifest.name
        return manifest

    async def async_fetch_catalog(
        self,
        type_: str,
        catalog_id: str,
        extra: dict[str, Any] | None = None,
    ) -> list[MetaPreview]:
        """Async version of :meth:`fetch_catalog`."""
        extra_seg = self._encode_extra(extra or {})
        url = f"{self.base_url}/catalog/{type_}/{catalog_id}{extra_seg}.json"
        cache_key = f"catalog:{url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = await self._aget(url)
        result = [
            MetaPreview.from_dict(m, addon_id=self.addon_id)
            for m in (data.get("metas", []) or [])
        ]
        self._set_cached(cache_key, result, self._ttl["catalog"])
        return result

    async def async_fetch_meta(self, type_: str, id_: str) -> Meta | None:
        """Async version of :meth:`fetch_meta`."""
        url = f"{self.base_url}/meta/{type_}/{id_}.json"
        cache_key = f"meta:{url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = await self._aget(url)
        raw_meta = data.get("meta")
        if not raw_meta:
            return None
        result = Meta.from_dict(raw_meta, addon_id=self.addon_id)
        self._set_cached(cache_key, result, self._ttl["meta"])
        return result

    async def async_fetch_streams(self, type_: str, video_id: str) -> list[Stream]:
        """Async version of :meth:`fetch_streams`."""
        url = f"{self.base_url}/stream/{type_}/{video_id}.json"
        cache_key = f"streams:{url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = await self._aget(url)
        result = [
            Stream.from_dict(s, addon_id=self.addon_id, addon_name=self.addon_name)
            for s in (data.get("streams", []) or [])
        ]
        self._set_cached(cache_key, result, self._ttl["streams"])
        return result

    async def async_fetch_subtitles(
        self,
        type_: str,
        id_: str,
        extra: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Async version of :meth:`fetch_subtitles`."""
        extra_seg = self._encode_extra(extra or {})
        url = f"{self.base_url}/subtitles/{type_}/{id_}{extra_seg}.json"
        cache_key = f"subtitles:{url}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        data = await self._aget(url)
        result: list[dict[str, Any]] = list(data.get("subtitles", []) or [])
        self._set_cached(cache_key, result, self._ttl["subtitles"])
        return result

    # ------------------------------------------------------------------
    # Cache management
    # ------------------------------------------------------------------
    def invalidate_cache(self, prefix: str | None = None) -> None:
        """Clear cached entries.

        Args:
            prefix: If given, only entries whose key starts with this prefix
                are removed (e.g. ``"catalog"``, ``"meta"``).  Pass ``None``
                to clear the entire cache.
        """
        with self._lock:
            if prefix is None:
                self._cache.clear()
            else:
                keys = [k for k in self._cache if k.startswith(prefix)]
                for k in keys:
                    del self._cache[k]

    def __repr__(self) -> str:
        return (
            f"<AddonClient id={self.addon_id!r} "
            f"name={self.addon_name!r} base={self.base_url!r}>"
        )
