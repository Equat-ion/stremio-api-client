"""Tests for AddonRegistry."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from stremio_addon_client import AddonRegistry
from stremio_addon_client.models.manifest import AddonManifest

# ── helpers ─────────────────────────────────────────────────────────────────

MANIFEST_URL = "https://v3-cinemeta.strem.io/manifest.json"


@pytest.fixture()
def tmp_db(tmp_path: Path) -> Path:
    """Return a temporary directory for the registry database."""
    return tmp_path / "addons.db"


@pytest.fixture()
def registry(tmp_db: Path) -> AddonRegistry:
    return AddonRegistry(db_path=tmp_db)


def _seed_db(db_path: Path, manifest_data: dict) -> None:
    """Insert a manifest directly into the database for tests that don't
    want to mock HTTP."""
    addon_id = manifest_data["id"]
    name = manifest_data["name"]
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS addons (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL DEFAULT '',
                manifest_url TEXT NOT NULL UNIQUE,
                manifest_json TEXT NOT NULL DEFAULT '{}',
                enabled BOOLEAN NOT NULL DEFAULT 1,
                install_date TEXT NOT NULL DEFAULT (date('now')),
                sort_order INTEGER NOT NULL DEFAULT 0
            );
            """
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO addons (id, name, manifest_url, manifest_json, enabled)
            VALUES (?, ?, ?, ?, 1);
            """,
            (addon_id, name, MANIFEST_URL, json.dumps(manifest_data)),
        )
        conn.commit()


# ── tests ────────────────────────────────────────────────────────────────────


class TestAddonRegistry:
    def test_default_db_path(self) -> None:
        registry = AddonRegistry()
        # Should use a path under the home directory
        assert str(registry.db_path).endswith("addons.db")

    def test_custom_db_path(self, tmp_db: Path) -> None:
        registry = AddonRegistry(db_path=tmp_db)
        assert registry.db_path == tmp_db

    def test_create_table(self, registry: AddonRegistry) -> None:
        registry.create_table()
        with sqlite3.connect(registry.db_path) as conn:
            tables = [
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table';"
                ).fetchall()
            ]
        assert "addons" in tables

    def test_install_then_get_all(
        self,
        registry: AddonRegistry,
        manifest_data: dict,
        httpx_mock,  # type: ignore[no-untyped-def]
    ) -> None:
        httpx_mock.add_response(
            url=MANIFEST_URL,
            content=json.dumps(manifest_data).encode(),
            headers={"Content-Type": "application/json"},
        )
        result = registry.install(MANIFEST_URL)
        assert isinstance(result, AddonManifest)
        assert result.addon_id == "com.linvo.cinemeta"

        all_addons = registry.get_all()
        assert len(all_addons) == 1
        assert all_addons[0].addon_id == "com.linvo.cinemeta"

    def test_install_twice_upserts(
        self,
        registry: AddonRegistry,
        manifest_data: dict,
        httpx_mock,  # type: ignore[no-untyped-def]
    ) -> None:
        for _ in range(2):
            httpx_mock.add_response(
                url=MANIFEST_URL,
                content=json.dumps(manifest_data).encode(),
                headers={"Content-Type": "application/json"},
            )
        registry.install(MANIFEST_URL)
        registry.install(MANIFEST_URL)
        assert len(registry.get_all()) == 1  # no duplicates

    def test_install_network_failure_returns_none(
        self,
        registry: AddonRegistry,
        httpx_mock,  # type: ignore[no-untyped-def]
    ) -> None:
        httpx_mock.add_response(url=MANIFEST_URL, status_code=500)
        result = registry.install(MANIFEST_URL)
        assert result is None

    def test_install_manifest_no_id_returns_none(
        self,
        registry: AddonRegistry,
        httpx_mock,  # type: ignore[no-untyped-def]
    ) -> None:
        httpx_mock.add_response(
            url=MANIFEST_URL,
            content=(
                b'{"name": "No ID", "version": "1.0.0",'
                b' "resources": [], "types": [], "catalogs": []}'
            ),
            headers={"Content-Type": "application/json"},
        )
        result = registry.install(MANIFEST_URL)
        assert result is None

    def test_uninstall(
        self,
        registry: AddonRegistry,
        manifest_data: dict,
        tmp_db: Path,
    ) -> None:
        _seed_db(tmp_db, manifest_data)
        deleted = registry.uninstall("com.linvo.cinemeta")
        assert deleted is True
        assert registry.get_all() == []

    def test_uninstall_nonexistent(self, registry: AddonRegistry) -> None:
        registry.create_table()
        assert registry.uninstall("nonexistent.addon") is False

    def test_set_enabled_disable(
        self,
        registry: AddonRegistry,
        manifest_data: dict,
        tmp_db: Path,
    ) -> None:
        _seed_db(tmp_db, manifest_data)
        registry.set_enabled("com.linvo.cinemeta", False)
        addon = registry.get_by_id("com.linvo.cinemeta")
        assert addon is not None
        assert addon.enabled is False

    def test_set_enabled_enable(
        self,
        registry: AddonRegistry,
        manifest_data: dict,
        tmp_db: Path,
    ) -> None:
        _seed_db(tmp_db, manifest_data)
        registry.set_enabled("com.linvo.cinemeta", False)
        registry.set_enabled("com.linvo.cinemeta", True)
        addon = registry.get_by_id("com.linvo.cinemeta")
        assert addon is not None
        assert addon.enabled is True

    def test_get_by_id(
        self,
        registry: AddonRegistry,
        manifest_data: dict,
        tmp_db: Path,
    ) -> None:
        _seed_db(tmp_db, manifest_data)
        addon = registry.get_by_id("com.linvo.cinemeta")
        assert addon is not None
        assert addon.name == "Cinemeta"

    def test_get_by_id_missing(self, registry: AddonRegistry) -> None:
        registry.create_table()
        assert registry.get_by_id("nonexistent") is None

    def test_get_for_resource_enabled(
        self,
        registry: AddonRegistry,
        manifest_data: dict,
        tmp_db: Path,
    ) -> None:
        _seed_db(tmp_db, manifest_data)
        clients = registry.get_for_resource("catalog", "movie")
        assert len(clients) == 1

    def test_get_for_resource_disabled_skipped(
        self,
        registry: AddonRegistry,
        manifest_data: dict,
        tmp_db: Path,
    ) -> None:
        _seed_db(tmp_db, manifest_data)
        registry.set_enabled("com.linvo.cinemeta", False)
        clients = registry.get_for_resource("catalog", "movie")
        assert clients == []

    def test_get_for_resource_wrong_type(
        self,
        registry: AddonRegistry,
        manifest_data: dict,
        tmp_db: Path,
    ) -> None:
        _seed_db(tmp_db, manifest_data)
        clients = registry.get_for_resource("catalog", "channel")
        assert clients == []

    def test_repr(self, registry: AddonRegistry) -> None:
        assert "AddonRegistry" in repr(registry)
        assert "addons.db" in repr(registry)
