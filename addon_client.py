# Copyright (C) 2024 Episodes Contributors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
HTTP client for a single Stremio addon endpoint.

Usage (synchronous)::

    client = AddonClient('https://v3-cinemeta.strem.io/manifest.json')
    manifest = client.fetch_manifest()
    metas = client.fetch_catalog('movie', 'top')
    meta   = client.fetch_meta('movie', 'tt0120338')
    streams = client.fetch_streams('movie', 'tt0120338')

Usage (asynchronous, Gio.Task based)::

    def on_done(client, result, _user_data):
        streams = client.async_finish(result)
        # runs on the main GLib thread

    client.async_fetch_streams('movie', 'tt0120338', on_done)

Cache TTL policy (configurable at construction time):
  • catalogs  : 10 minutes
  • meta       : 6 hours
  • streams    : 1 minute
  • manifest   : 24 hours

Documentation:
  https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/README.md
"""

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any, Callable
from urllib.parse import urljoin, urlencode, quote

import requests
from gi.repository import Gio, GLib, GObject

log = logging.getLogger(__name__)

# Default TTL constants (seconds)
_TTL_MANIFEST = 86_400      # 24 h
_TTL_CATALOG  = 600          # 10 min
_TTL_META     = 21_600       # 6 h
_TTL_STREAMS  = 60           # 1 min
_TTL_SUBTITLES = 600         # 10 min

# Request defaults
_DEFAULT_TIMEOUT = 15        # seconds
_DEFAULT_HEADERS = {
    'Accept': 'application/json',
    'User-Agent': 'Episodes/0.1 (GNOME; Linux)',
}


class _CacheEntry:
    """Simple TTL cache entry."""
    __slots__ = ('value', 'expires_at')

    def __init__(self, value: Any, ttl: float) -> None:
        self.value = value
        self.expires_at = time.monotonic() + ttl

    def is_valid(self) -> bool:
        return time.monotonic() < self.expires_at


class AddonClient(GObject.GObject):
    """
    HTTP client for a single Stremio addon.

    Thread safety: the cache dict is protected by a threading.Lock so the
    same AddonClient instance can safely be called from background threads
    spawned by Gio.Task.

    Properties:
        manifest_url (str) : the URL this client was created from
        base_url (str)     : derived base URL (everything before /manifest.json)
        addon_id (str)     : manifest 'id' field (populated after fetch_manifest)
        addon_name (str)   : manifest 'name' field (populated after fetch_manifest)

    Signals:
        None
    """

    __gtype_name__ = 'AddonClient'

    manifest_url = GObject.Property(type=str, default='')
    base_url = GObject.Property(type=str, default='')
    addon_id = GObject.Property(type=str, default='')
    addon_name = GObject.Property(type=str, default='')

    def __init__(
        self,
        manifest_url: str,
        timeout: int = _DEFAULT_TIMEOUT,
        ttl_manifest: float = _TTL_MANIFEST,
        ttl_catalog: float  = _TTL_CATALOG,
        ttl_meta: float     = _TTL_META,
        ttl_streams: float  = _TTL_STREAMS,
        ttl_subtitles: float = _TTL_SUBTITLES,
    ) -> None:
        super().__init__()
        self.manifest_url = manifest_url.strip()
        # Derive base URL: strip trailing /manifest.json
        if self.manifest_url.endswith('/manifest.json'):
            self.base_url = self.manifest_url[:-len('/manifest.json')]
        else:
            self.base_url = self.manifest_url.rstrip('/')

        self._timeout = timeout
        self._ttl = {
            'manifest':  ttl_manifest,
            'catalog':   ttl_catalog,
            'meta':      ttl_meta,
            'streams':   ttl_streams,
            'subtitles': ttl_subtitles,
        }
        self._cache: dict[str, _CacheEntry] = {}
        self._lock = threading.Lock()
        self._session = requests.Session()
        self._session.headers.update(_DEFAULT_HEADERS)

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #
    def _get_cached(self, key: str) -> Any | None:
        with self._lock:
            entry = self._cache.get(key)
        if entry and entry.is_valid():
            log.debug('[AddonClient] cache hit: %s', key)
            return entry.value
        return None

    def _set_cached(self, key: str, value: Any, ttl: float) -> None:
        with self._lock:
            self._cache[key] = _CacheEntry(value, ttl)

    def _get(self, url: str) -> dict:
        """Perform a GET request and return parsed JSON. Raises on error."""
        log.debug('[AddonClient] GET %s', url)
        try:
            resp = self._session.get(url, timeout=self._timeout)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.Timeout:
            log.warning('[AddonClient] timeout fetching %s', url)
            raise
        except requests.exceptions.ConnectionError as exc:
            log.warning('[AddonClient] connection error fetching %s: %s', url, exc)
            raise
        except requests.exceptions.HTTPError as exc:
            log.warning('[AddonClient] HTTP %s for %s', exc.response.status_code, url)
            raise
        except (ValueError, json.JSONDecodeError) as exc:
            log.warning('[AddonClient] invalid JSON from %s: %s', url, exc)
            raise

    @staticmethod
    def _encode_extra(extra: dict) -> str:
        """Encode extra args into a path segment per the Stremio spec.

        Stremio uses the format:  key=value&key2=value2
        encoded as a single path component.
        """
        if not extra:
            return ''
        # URL-encode the whole query string and use it as a path segment
        return '/' + quote(urlencode(extra), safe='')

    # ------------------------------------------------------------------ #
    # Synchronous API
    # ------------------------------------------------------------------ #
    def fetch_manifest(self) -> dict:
        """
        Fetch and return the addon manifest as a plain dict.

        Returns:
            dict – the parsed manifest JSON
        Raises:
            requests.RequestException on network / HTTP errors
        """
        cache_key = f'manifest:{self.manifest_url}'
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        data = self._get(self.manifest_url)
        self._set_cached(cache_key, data, self._ttl['manifest'])

        # Populate convenience properties
        self.addon_id = str(data.get('id', ''))
        self.addon_name = str(data.get('name', ''))
        return data

    def fetch_catalog(
        self,
        type_: str,
        catalog_id: str,
        extra: dict | None = None,
    ) -> list[dict]:
        """
        Fetch catalog items (MetaPreview list) from the addon.

        Args:
            type_:      content type e.g. "movie", "series"
            catalog_id: the catalog's id field from the manifest
            extra:      optional extra arguments (search, genre, skip, etc.)

        Returns:
            list[dict] – list of meta-preview dicts
        """
        extra = extra or {}
        extra_seg = self._encode_extra(extra)
        url = f'{self.base_url}/catalog/{type_}/{catalog_id}{extra_seg}.json'
        cache_key = f'catalog:{url}'
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        data = self._get(url)
        result = data.get('metas', []) or []
        self._set_cached(cache_key, result, self._ttl['catalog'])
        return result

    def fetch_meta(self, type_: str, id_: str) -> dict:
        """
        Fetch full metadata for a single item.

        Args:
            type_: content type e.g. "movie", "series"
            id_:   content identifier e.g. "tt0120338"

        Returns:
            dict – the meta object, or {} if not provided by this addon
        """
        url = f'{self.base_url}/meta/{type_}/{id_}.json'
        cache_key = f'meta:{url}'
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        data = self._get(url)
        result = data.get('meta', {}) or {}
        self._set_cached(cache_key, result, self._ttl['meta'])
        return result

    def fetch_streams(self, type_: str, video_id: str) -> list[dict]:
        """
        Fetch playable streams for a video.

        Args:
            type_:    content type e.g. "movie", "series"
            video_id: video identifier e.g. "tt0120338" or "tt1234567:1:1"

        Returns:
            list[dict] – list of stream objects
        """
        url = f'{self.base_url}/stream/{type_}/{video_id}.json'
        cache_key = f'streams:{url}'
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        data = self._get(url)
        result = data.get('streams', []) or []
        self._set_cached(cache_key, result, self._ttl['streams'])
        return result

    def fetch_subtitles(
        self,
        type_: str,
        id_: str,
        extra: dict | None = None,
    ) -> list[dict]:
        """
        Fetch subtitle tracks for a video.

        Args:
            type_:  content type
            id_:    video identifier
            extra:  optional extra arguments (videoHash, videoSize, etc.)

        Returns:
            list[dict] – list of subtitle track objects
        """
        extra = extra or {}
        extra_seg = self._encode_extra(extra)
        url = f'{self.base_url}/subtitles/{type_}/{id_}{extra_seg}.json'
        cache_key = f'subtitles:{url}'
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        data = self._get(url)
        result = data.get('subtitles', []) or []
        self._set_cached(cache_key, result, self._ttl['subtitles'])
        return result

    # ------------------------------------------------------------------ #
    # Cache management
    # ------------------------------------------------------------------ #
    def invalidate_cache(self, prefix: str | None = None) -> None:
        """
        Clear cached entries.

        Args:
            prefix: if given, only entries whose key starts with this
                    prefix are removed (e.g. 'catalog', 'meta').
                    If None, the entire cache is cleared.
        """
        with self._lock:
            if prefix is None:
                self._cache.clear()
            else:
                keys = [k for k in self._cache if k.startswith(prefix)]
                for k in keys:
                    del self._cache[k]

    # ------------------------------------------------------------------ #
    # Async API (Gio.Task / thread-pool)
    # ------------------------------------------------------------------ #
    def _async_call(
        self,
        fn: Callable,
        args: tuple,
        callback: Callable,
        user_data: Any = None,
    ) -> None:
        """
        Run *fn(*args)* in a Gio thread-pool thread.
        When done, *callback(self, result, user_data)* is called on the
        main GLib thread.  Retrieve the value with *self.async_finish(result)*.
        """
        task = Gio.Task.new(self, None, callback, user_data)
        task.set_return_on_cancel(False)

        def _thread(_task: Gio.Task, _source: GObject.Object, _data: Any, _cancel: Gio.Cancellable):
            try:
                result = fn(*args)
                _task.return_value(result)
            except Exception as exc:
                log.error('[AddonClient] async error: %s', exc)
                gerror = GLib.Error.new_literal(
                    GLib.quark_from_string('AddonClientError'),
                    str(exc),
                    0,
                )
                _task.return_error(gerror)

        task.run_in_thread(_thread)

    @staticmethod
    def async_finish(result: Gio.AsyncResult) -> Any:
        """
        Extract the return value from a completed Gio.Task result.

        Call this from inside the callback passed to an *async_** method.

        Args:
            result: the Gio.AsyncResult passed to the callback

        Returns:
            The value returned by the sync method, or None on error.
        """
        try:
            val = result.propagate_value().value
            return val
        except GLib.Error as exc:
            log.error('[AddonClient] async_finish error: %s', exc.message)
            return None

    def async_fetch_manifest(
        self,
        callback: Callable,
        user_data: Any = None,
    ) -> None:
        """Async version of fetch_manifest."""
        self._async_call(self.fetch_manifest, (), callback, user_data)

    def async_fetch_catalog(
        self,
        type_: str,
        catalog_id: str,
        extra: dict | None = None,
        callback: Callable = lambda *a: None,
        user_data: Any = None,
    ) -> None:
        """Async version of fetch_catalog."""
        self._async_call(
            self.fetch_catalog, (type_, catalog_id, extra or {}),
            callback, user_data,
        )

    def async_fetch_meta(
        self,
        type_: str,
        id_: str,
        callback: Callable = lambda *a: None,
        user_data: Any = None,
    ) -> None:
        """Async version of fetch_meta."""
        self._async_call(self.fetch_meta, (type_, id_), callback, user_data)

    def async_fetch_streams(
        self,
        type_: str,
        video_id: str,
        callback: Callable = lambda *a: None,
        user_data: Any = None,
    ) -> None:
        """Async version of fetch_streams."""
        self._async_call(
            self.fetch_streams, (type_, video_id), callback, user_data,
        )

    def async_fetch_subtitles(
        self,
        type_: str,
        id_: str,
        extra: dict | None = None,
        callback: Callable = lambda *a: None,
        user_data: Any = None,
    ) -> None:
        """Async version of fetch_subtitles."""
        self._async_call(
            self.fetch_subtitles, (type_, id_, extra or {}),
            callback, user_data,
        )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f'<AddonClient id={self.addon_id!r} '
            f'name={self.addon_name!r} base={self.base_url!r}>'
        )
