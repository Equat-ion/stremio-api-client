"""Tests for AddonManifest and CatalogDescriptor models."""

from __future__ import annotations

import json

import pytest

from stremio_addon_client.models.manifest import AddonManifest, CatalogDescriptor


class TestCatalogDescriptor:
    def test_from_dict_basic(self) -> None:
        d = {
            "type": "movie",
            "id": "top",
            "name": "Top Movies",
        }
        cat = CatalogDescriptor.from_dict(d)
        assert cat.type_ == "movie"
        assert cat.id == "top"
        assert cat.name == "Top Movies"

    def test_from_dict_with_extra(self) -> None:
        d = {
            "type": "series",
            "id": "top",
            "name": "Top Series",
            "extra": [
                {"name": "genre", "isRequired": False},
                {"name": "skip"},
            ],
        }
        cat = CatalogDescriptor.from_dict(d)
        assert "genre" in cat.extra_supported
        assert "skip" in cat.extra_supported
        assert cat.extra_required == []

    def test_from_dict_required_extra(self) -> None:
        d = {
            "type": "movie",
            "id": "search",
            "name": "Search",
            "extra": [{"name": "search", "isRequired": True}],
        }
        cat = CatalogDescriptor.from_dict(d)
        assert "search" in cat.extra_required

    def test_to_dict_roundtrip(self) -> None:
        d = {
            "type": "movie",
            "id": "top",
            "name": "Top Movies",
            "extra": [{"name": "genre"}],
        }
        cat = CatalogDescriptor.from_dict(d)
        result = cat.to_dict()
        assert result["type"] == "movie"
        assert result["id"] == "top"
        assert result["name"] == "Top Movies"


class TestAddonManifest:
    def test_from_dict(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data, manifest_url="https://example.com/manifest.json")
        assert m.addon_id == "com.linvo.cinemeta"
        assert m.name == "Cinemeta"
        assert m.version == "3.0.14"
        assert "catalog" in m.resources
        assert "meta" in m.resources
        assert "movie" in m.types
        assert "series" in m.types
        assert m.id_prefixes == ["tt"]
        assert len(m.catalogs) == 2
        assert m.manifest_url == "https://example.com/manifest.json"

    def test_configurable_false(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        assert m.configurable is False

    def test_configurable_true(self, manifest_data: dict) -> None:
        manifest_data["behaviorHints"]["configurable"] = True
        m = AddonManifest.from_dict(manifest_data)
        assert m.configurable is True

    def test_supports_matching(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        assert m.supports("catalog", "movie") is True
        assert m.supports("meta", "series") is True

    def test_supports_wrong_resource(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        assert m.supports("stream", "movie") is False

    def test_supports_wrong_type(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        assert m.supports("catalog", "channel") is False

    def test_supports_id_prefix_match(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        assert m.supports("meta", "movie", id_prefix="tt") is True

    def test_supports_id_prefix_mismatch(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        assert m.supports("meta", "movie", id_prefix="yt") is False

    def test_supports_disabled(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        m.enabled = False
        assert m.supports("catalog", "movie") is False

    def test_to_dict_roundtrip(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        d = m.to_dict()
        assert d["id"] == "com.linvo.cinemeta"
        assert d["name"] == "Cinemeta"
        assert len(d["catalogs"]) == 2

    def test_to_json(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        j = m.to_json()
        parsed = json.loads(j)
        assert parsed["id"] == "com.linvo.cinemeta"

    def test_repr(self, manifest_data: dict) -> None:
        m = AddonManifest.from_dict(manifest_data)
        r = repr(m)
        assert "AddonManifest" in r
        assert "com.linvo.cinemeta" in r

    def test_resources_as_objects(self) -> None:
        """Manifest resources can be dicts with a 'name' key."""
        d = {
            "id": "test",
            "name": "Test",
            "version": "1.0.0",
            "resources": [{"name": "stream", "types": ["movie"]}],
            "types": ["movie"],
            "catalogs": [],
        }
        m = AddonManifest.from_dict(d)
        assert "stream" in m.resources

    def test_empty_optional_fields(self) -> None:
        d = {
            "id": "minimal",
            "name": "Minimal",
            "version": "1.0.0",
            "resources": [],
            "types": [],
            "catalogs": [],
        }
        m = AddonManifest.from_dict(d)
        assert m.logo == ""
        assert m.background == ""
        assert m.id_prefixes == []
