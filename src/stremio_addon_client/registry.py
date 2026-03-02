"""
AddonRegistry — manages the list of installed Stremio addons using SQLite.

Responsibilities:

- Maintain an ``addons`` table in a local SQLite database.
- Install addons by fetching their manifest and persisting it.
- Uninstall / enable / disable addons.
- Return filtered :class:`~stremio_addon_client.client.AddonClient` instances.
- Auto-install default addons (Cinemeta) on first run.

Usage::

    from stremio_addon_client import AddonRegistry

    # Provide a path to the SQLite database
    registry = AddonRegistry(db_path="~/.local/share/my-app/addons.db")

    # Bootstrap default addons on first-run
    registry.bootstrap()

    # Install an addon
    registry.install("https://v3-cinemeta.strem.io/manifest.json")

    # Get clients that support movie catalogs
    clients = registry.get_for_resource("catalog", "movie")

    # Uninstall
    registry.uninstall("com.linvo.cinemeta")
"""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

from .client import AddonClient
from .models.manifest import AddonManifest

log = logging.getLogger(__name__)

# Default addons installed on first run
_DEFAULT_ADDONS: list[str] = [
    "https://v3-cinemeta.strem.io/manifest.json",
]


class AddonRegistry:
    """Manages installed Stremio addons backed by a local SQLite database.

    Args:
        db_path: Path to the SQLite database file.  The file (and any parent
            directories) are created automatically if they do not exist.
            Defaults to ``~/.local/share/stremio-addon-client/addons.db``.

    Examples:

        >>> registry = AddonRegistry()
        >>> registry.bootstrap()
        >>> clients = registry.get_for_resource("catalog", "movie")
    """

    _DEFAULT_DB = Path.home() / ".local" / "share" / "stremio-addon-client" / "addons.db"

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else self._DEFAULT_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------
    def create_table(self) -> None:
        """Create the ``addons`` table if it does not already exist.

        Schema:

        .. code-block:: sql

            CREATE TABLE IF NOT EXISTS addons (
                id            TEXT PRIMARY KEY,
                name          TEXT            NOT NULL DEFAULT '',
                manifest_url  TEXT UNIQUE     NOT NULL,
                manifest_json TEXT            NOT NULL DEFAULT '{}',
                enabled       BOOLEAN         NOT NULL DEFAULT 1,
                install_date  TEXT            NOT NULL DEFAULT (date('now')),
                sort_order    INTEGER         NOT NULL DEFAULT 0
            );
        """
        sql = """
        CREATE TABLE IF NOT EXISTS addons (
            id            TEXT PRIMARY KEY,
            name          TEXT    NOT NULL DEFAULT '',
            manifest_url  TEXT    NOT NULL UNIQUE,
            manifest_json TEXT    NOT NULL DEFAULT '{}',
            enabled       BOOLEAN NOT NULL DEFAULT 1,
            install_date  TEXT    NOT NULL DEFAULT (date('now')),
            sort_order    INTEGER NOT NULL DEFAULT 0
        );
        """
        with self._connect() as conn:
            conn.execute(sql)
            conn.commit()
        log.debug("[AddonRegistry] addons table ready")

    # ------------------------------------------------------------------
    # Install / Uninstall
    # ------------------------------------------------------------------
    def install(self, manifest_url: str) -> AddonManifest | None:
        """Fetch the manifest at *manifest_url* and persist it.

        If an addon with the same *manifest_url* or ``id`` is already
        installed, its record is updated (re-install / upgrade).

        Args:
            manifest_url: Full URL to the addon's ``manifest.json``.

        Returns:
            An :class:`~stremio_addon_client.models.AddonManifest` on success,
            or ``None`` on failure.
        """
        self.create_table()
        log.info("[AddonRegistry] installing addon from %s", manifest_url)

        with AddonClient(manifest_url) as client:
            try:
                manifest = client.fetch_manifest()
            except Exception as exc:
                log.warning(
                    "[AddonRegistry] failed to fetch manifest from %s: %s",
                    manifest_url,
                    exc,
                )
                return None

        if not manifest.addon_id:
            log.error(
                '[AddonRegistry] manifest from %s has no "id" field — not installed',
                manifest_url,
            )
            return None

        sql = """
        INSERT INTO addons (id, name, manifest_url, manifest_json, enabled, install_date)
        VALUES (?, ?, ?, ?, 1, date('now'))
        ON CONFLICT(id) DO UPDATE SET
            name          = excluded.name,
            manifest_url  = excluded.manifest_url,
            manifest_json = excluded.manifest_json,
            enabled       = 1;
        """
        try:
            with self._connect() as conn:
                conn.execute(
                    sql,
                    (
                        manifest.addon_id,
                        manifest.name,
                        manifest_url,
                        manifest.to_json(),
                    ),
                )
                conn.commit()
        except sqlite3.Error as exc:
            log.error("[AddonRegistry] DB error during install: %s", exc)
            return None

        log.info("[AddonRegistry] installed %r (%s)", manifest.name, manifest.addon_id)
        return manifest

    def uninstall(self, addon_id: str) -> bool:
        """Remove the addon with *addon_id* from the database.

        Args:
            addon_id: The ``id`` field from the addon manifest.

        Returns:
            ``True`` if a row was deleted, ``False`` otherwise.
        """
        self.create_table()
        try:
            with self._connect() as conn:
                cur = conn.execute("DELETE FROM addons WHERE id = ?;", (addon_id,))
                conn.commit()
                deleted = cur.rowcount > 0
        except sqlite3.Error as exc:
            log.error("[AddonRegistry] DB error during uninstall: %s", exc)
            return False

        if deleted:
            log.info("[AddonRegistry] uninstalled addon %r", addon_id)
        else:
            log.warning("[AddonRegistry] uninstall: addon %r not found", addon_id)
        return deleted

    def set_enabled(self, addon_id: str, enabled: bool) -> None:
        """Enable or disable an installed addon without removing it.

        Args:
            addon_id: The addon's manifest ``id`` field.
            enabled: ``True`` to enable, ``False`` to disable.
        """
        self.create_table()
        with self._connect() as conn:
            conn.execute(
                "UPDATE addons SET enabled = ? WHERE id = ?;",
                (int(enabled), addon_id),
            )
            conn.commit()

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def get_all(self) -> list[AddonManifest]:
        """Return all installed addons ordered by ``sort_order``.

        Returns:
            A list of :class:`~stremio_addon_client.models.AddonManifest` objects.
        """
        self.create_table()
        sql = (
            "SELECT manifest_url, manifest_json, enabled "
            "FROM addons ORDER BY sort_order ASC;"
        )
        models: list[AddonManifest] = []
        try:
            with self._connect() as conn:
                rows = conn.execute(sql).fetchall()
        except sqlite3.Error as exc:
            log.error("[AddonRegistry] get_all DB error: %s", exc)
            return models

        for row in rows:
            try:
                raw: dict[str, Any] = json.loads(row["manifest_json"])
            except (json.JSONDecodeError, TypeError):
                raw = {}
            model = AddonManifest.from_dict(raw, manifest_url=row["manifest_url"])
            model.enabled = bool(row["enabled"])
            models.append(model)

        return models

    def get_by_id(self, addon_id: str) -> AddonManifest | None:
        """Return the :class:`~stremio_addon_client.models.AddonManifest`
        for a specific addon ID.

        Args:
            addon_id: The ``id`` field from the addon manifest.

        Returns:
            An :class:`~stremio_addon_client.models.AddonManifest`, or ``None``
            if not found.
        """
        self.create_table()
        sql = "SELECT manifest_url, manifest_json, enabled FROM addons WHERE id = ?;"
        try:
            with self._connect() as conn:
                row = conn.execute(sql, (addon_id,)).fetchone()
        except sqlite3.Error as exc:
            log.error("[AddonRegistry] get_by_id DB error: %s", exc)
            return None

        if not row:
            return None

        try:
            raw = json.loads(row["manifest_json"])
        except (json.JSONDecodeError, TypeError):
            raw = {}
        model = AddonManifest.from_dict(raw, manifest_url=row["manifest_url"])
        model.enabled = bool(row["enabled"])
        return model

    def get_for_resource(
        self,
        resource: str,
        type_: str | None = None,
        id_prefix: str | None = None,
    ) -> list[AddonClient]:
        """Return :class:`~stremio_addon_client.client.AddonClient` instances for
        all *enabled* addons that support the given resource / type combination.

        Args:
            resource: Resource name, e.g. ``"catalog"``, ``"meta"``, ``"stream"``.
            type_: Optional content type filter, e.g. ``"movie"``.
            id_prefix: Optional ID prefix filter, e.g. ``"tt"`` for IMDb IDs.

        Returns:
            A list of :class:`~stremio_addon_client.client.AddonClient` objects.
        """
        clients: list[AddonClient] = []
        for model in self.get_all():
            if not model.enabled:
                continue
            if model.supports(resource, type_ or "", id_prefix):
                client = AddonClient(model.manifest_url)
                client.addon_id = model.addon_id
                client.addon_name = model.name
                clients.append(client)
        return clients

    # ------------------------------------------------------------------
    # Bootstrap / first-run
    # ------------------------------------------------------------------
    def bootstrap(self) -> None:
        """Auto-install default addons if they are not already installed.

        Currently installs:

        - Cinemeta (``v3-cinemeta.strem.io``)
        """
        self.create_table()
        existing_urls: set[str] = set()
        try:
            with self._connect() as conn:
                rows = conn.execute("SELECT manifest_url FROM addons;").fetchall()
                existing_urls = {r[0] for r in rows}
        except sqlite3.Error:
            pass

        for url in _DEFAULT_ADDONS:
            if url not in existing_urls:
                log.info("[AddonRegistry] bootstrap: installing %s", url)
                self.install(url)
            else:
                log.debug("[AddonRegistry] bootstrap: %s already installed", url)

    def __repr__(self) -> str:
        return f"<AddonRegistry db={str(self.db_path)!r}>"
