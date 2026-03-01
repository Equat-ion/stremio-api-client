"""Tests for the top-level package public API."""

from __future__ import annotations

import stremio_addon_client


def test_version() -> None:
    assert stremio_addon_client.__version__ == "0.1.0"


def test_public_symbols() -> None:
    assert hasattr(stremio_addon_client, "AddonClient")
    assert hasattr(stremio_addon_client, "AddonRegistry")
    assert hasattr(stremio_addon_client, "AddonManifest")
    assert hasattr(stremio_addon_client, "MetaPreview")
    assert hasattr(stremio_addon_client, "Meta")
    assert hasattr(stremio_addon_client, "Video")
    assert hasattr(stremio_addon_client, "Stream")
    assert hasattr(stremio_addon_client, "CatalogDescriptor")
