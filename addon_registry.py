# Copyright (C) 2024 Episodes Contributors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
AddonRegistry — manages the list of installed Stremio addons.

Responsibilities:
  • Maintain an `addons` table in the local SQLite database.
  • Install addons by fetching their manifest and persisting it.
  • Uninstall addons.
  • Return all or filtered AddonClient instances.
  • Auto-install Cinemeta on first run.

Usage::

    # First-run: bootstrap default addons
    AddonRegistry.bootstrap()

    # Install an addon
    AddonRegistry.install('https://my-addon.example/manifest.json')

    # Uninstall
    AddonRegistry.uninstall('com.example.my-addon')

    # Get all addon clients that support searching movies
    clients = AddonRegistry.get_for_resource('catalog', 'movie')
"""

from __future__ import annotations

import json
import logging
import sqlite3
from typing import Any

from .. import shared  # type: ignore
from .addon_client import AddonClient
from .addon_manifest_model import AddonManifestModel

log = logging.getLogger(__name__)

# Default addons installed automatically on first run
_DEFAULT_ADDONS = [
    'https://v3-cinemeta.strem.io/manifest.json',
]

# Official addon collection endpoint
_ADDON_COLLECTION_URL = 'https://api.strem.io/addonscollection.json'


class AddonRegistry:
    """
    Static-method class managing installed addons.

    All methods operate on the `addons` table in the shared SQLite database
    (`shared.db`).  The table is created automatically on first use via
    :meth:`create_table`.
    """

    # ------------------------------------------------------------------ #
    # Schema
    # ------------------------------------------------------------------ #
    @staticmethod
    def create_table() -> None:
        """
        Create the `addons` table if it does not already exist.

        Columns:
            id            TEXT PRIMARY KEY — manifest 'id' field
            name          TEXT            — manifest 'name' field
            manifest_url  TEXT UNIQUE     — URL used to install the addon
            manifest_json TEXT            — full manifest JSON (cache)
            enabled       BOOLEAN         — whether the addon is active
            install_date  TEXT            — ISO date of installation
            sort_order    INTEGER         — display sort order (lower = first)
        """
        sql = """CREATE TABLE IF NOT EXISTS addons (
                    id            TEXT PRIMARY KEY,
                    name          TEXT NOT NULL DEFAULT '',
                    manifest_url  TEXT NOT NULL UNIQUE,
                    manifest_json TEXT NOT NULL DEFAULT '{}',
                    enabled       BOOLEAN NOT NULL DEFAULT 1,
                    install_date  TEXT NOT NULL DEFAULT (date('now')),
                    sort_order    INTEGER NOT NULL DEFAULT 0
                 );"""
        with sqlite3.connect(shared.db) as conn:
            conn.execute(sql)
            conn.commit()
        log.debug('[AddonRegistry] addons table ready')

    # ------------------------------------------------------------------ #
    # Install / Uninstall
    # ------------------------------------------------------------------ #
    @staticmethod
    def install(manifest_url: str) -> AddonManifestModel | None:
        """
        Fetch the manifest at *manifest_url*, validate it, and persist it.

        If an addon with the same manifest URL is already installed, the
        record is updated (re-install / upgrade).

        Args:
            manifest_url: the manifest URL to install from

        Returns:
            AddonManifestModel on success, or None on failure.
        """
        AddonRegistry.create_table()
        log.info('[AddonRegistry] installing addon from %s', manifest_url)

        client = AddonClient(manifest_url)
        try:
            raw = client.fetch_manifest()
        except Exception as exc:
            log.error(
                '[AddonRegistry] failed to fetch manifest from %s: %s',
                manifest_url, exc,
            )
            return None

        addon_id = str(raw.get('id', ''))
        if not addon_id:
            log.error(
                '[AddonRegistry] manifest from %s has no "id" field — not installed',
                manifest_url,
            )
            return None

        manifest_json = json.dumps(raw)
        name = str(raw.get('name', ''))

        sql = """INSERT INTO addons (id, name, manifest_url, manifest_json, enabled, install_date)
                 VALUES (?, ?, ?, ?, 1, date('now'))
                 ON CONFLICT(id) DO UPDATE SET
                     name          = excluded.name,
                     manifest_url  = excluded.manifest_url,
                     manifest_json = excluded.manifest_json,
                     enabled       = 1;"""
        try:
            with sqlite3.connect(shared.db) as conn:
                conn.execute(sql, (addon_id, name, manifest_url, manifest_json))
                conn.commit()
        except sqlite3.Error as exc:
            log.error('[AddonRegistry] DB error during install: %s', exc)
            return None

        model = AddonManifestModel.from_dict(manifest_url, raw)
        log.info('[AddonRegistry] installed %r (%s)', name, addon_id)
        return model

    @staticmethod
    def uninstall(addon_id: str) -> bool:
        """
        Remove the addon with *addon_id* from the database.

        Args:
            addon_id: the 'id' field from the addon manifest

        Returns:
            True if a row was deleted, False otherwise.
        """
        AddonRegistry.create_table()
        sql = 'DELETE FROM addons WHERE id = ?;'
        try:
            with sqlite3.connect(shared.db) as conn:
                cur = conn.execute(sql, (addon_id,))
                conn.commit()
                deleted = cur.rowcount > 0
        except sqlite3.Error as exc:
            log.error('[AddonRegistry] DB error during uninstall: %s', exc)
            return False

        if deleted:
            log.info('[AddonRegistry] uninstalled addon %r', addon_id)
        else:
            log.warning('[AddonRegistry] uninstall: addon %r not found', addon_id)
        return deleted

    @staticmethod
    def set_enabled(addon_id: str, enabled: bool) -> None:
        """Enable or disable an installed addon without removing it."""
        AddonRegistry.create_table()
        sql = 'UPDATE addons SET enabled = ? WHERE id = ?;'
        with sqlite3.connect(shared.db) as conn:
            conn.execute(sql, (int(enabled), addon_id))
            conn.commit()

    # ------------------------------------------------------------------ #
    # Queries
    # ------------------------------------------------------------------ #
    @staticmethod
    def get_all() -> list[AddonManifestModel]:
        """
        Return all installed addons as :class:`AddonManifestModel` objects.

        Returns:
            list[AddonManifestModel] ordered by sort_order ASC.
        """
        AddonRegistry.create_table()
        sql = 'SELECT manifest_url, manifest_json, enabled FROM addons ORDER BY sort_order ASC;'
        models: list[AddonManifestModel] = []
        try:
            with sqlite3.connect(shared.db) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(sql).fetchall()
        except sqlite3.Error as exc:
            log.error('[AddonRegistry] get_all DB error: %s', exc)
            return models

        for row in rows:
            try:
                raw = json.loads(row['manifest_json'])
            except (json.JSONDecodeError, TypeError):
                raw = {}
            model = AddonManifestModel.from_dict(row['manifest_url'], raw)
            model.enabled = bool(row['enabled'])
            models.append(model)

        return models

    @staticmethod
    def get_for_resource(
        resource: str,
        type_: str | None = None,
        id_prefix: str | None = None,
    ) -> list[AddonClient]:
        """
        Return :class:`AddonClient` instances for all *enabled* addons that
        support the given resource / type / id-prefix combination.

        Args:
            resource:  e.g. "catalog", "meta", "stream", "subtitles"
            type_:     optional content type filter e.g. "movie"
            id_prefix: optional id prefix filter e.g. "tt"

        Returns:
            list[AddonClient]
        """
        models = AddonRegistry.get_all()
        clients: list[AddonClient] = []
        for model in models:
            if not model.enabled:
                continue
            if model.supports(resource, type_ or '', id_prefix):
                client = AddonClient(model.manifest_url)
                client.addon_id = model.addon_id
                client.addon_name = model.name
                clients.append(client)
        return clients

    @staticmethod
    def get_by_id(addon_id: str) -> AddonManifestModel | None:
        """Return the :class:`AddonManifestModel` for a specific addon ID."""
        AddonRegistry.create_table()
        sql = 'SELECT manifest_url, manifest_json, enabled FROM addons WHERE id = ?;'
        try:
            with sqlite3.connect(shared.db) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(sql, (addon_id,)).fetchone()
        except sqlite3.Error as exc:
            log.error('[AddonRegistry] get_by_id DB error: %s', exc)
            return None

        if not row:
            return None
        try:
            raw = json.loads(row['manifest_json'])
        except (json.JSONDecodeError, TypeError):
            raw = {}
        model = AddonManifestModel.from_dict(row['manifest_url'], raw)
        model.enabled = bool(row['enabled'])
        return model

    # ------------------------------------------------------------------ #
    # Bootstrap / first-run
    # ------------------------------------------------------------------ #
    @staticmethod
    def bootstrap() -> None:
        """
        Auto-install default addons if they are not already installed.

        Called during first-run setup.  Currently installs:
          • Cinemeta (v3-cinemeta.strem.io)
        """
        AddonRegistry.create_table()
        existing_urls: set[str] = set()
        try:
            with sqlite3.connect(shared.db) as conn:
                rows = conn.execute('SELECT manifest_url FROM addons;').fetchall()
                existing_urls = {r[0] for r in rows}
        except sqlite3.Error:
            pass

        for url in _DEFAULT_ADDONS:
            if url not in existing_urls:
                log.info('[AddonRegistry] bootstrap: installing %s', url)
                AddonRegistry.install(url)
            else:
                log.debug('[AddonRegistry] bootstrap: %s already installed', url)

    # ------------------------------------------------------------------ #
    # Community addon collection
    # ------------------------------------------------------------------ #
    @staticmethod
    def fetch_addon_collection() -> list[dict[str, Any]]:
        """
        Fetch the official Stremio addon collection.

        Returns:
            list of addon manifest-like dicts from the collection endpoint.
            Returns an empty list on failure.
        """
        import requests as _req  # local import to avoid top-level side-effects
        log.debug('[AddonRegistry] fetching addon collection from %s', _ADDON_COLLECTION_URL)
        try:
            resp = _req.get(_ADDON_COLLECTION_URL, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            # The endpoint returns a list of addon objects directly
            if isinstance(data, list):
                return data
            return []
        except Exception as exc:
            log.warning('[AddonRegistry] failed to fetch addon collection: %s', exc)
            return []
