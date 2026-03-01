"""
stremio-addon-client — Pure-Python Stremio Addon Protocol client library.

Public surface::

    AddonClient     — HTTP client for a single addon endpoint (sync + async)
    AddonRegistry   — manages installed addons (SQLite-backed)
    AddonManifest   — parsed manifest model
    CatalogDescriptor—single catalog entry in a manifest
    MetaPreview     — lightweight catalog row model
    Meta            — full detail model (movies / series)
    Video           — episode / video entry (inside a Meta)
    Stream          — playable stream object

Quick start::

    from stremio_addon_client import AddonClient

    with AddonClient("https://v3-cinemeta.strem.io/manifest.json") as client:
        manifest = client.fetch_manifest()
        print(manifest.name, manifest.version)
        metas = client.fetch_catalog("movie", "top")
        for m in metas[:5]:
            print(m.name, m.imdb_rating)
"""

from .client import AddonClient
from .models import AddonManifest, CatalogDescriptor, Meta, MetaPreview, Stream, Video
from .registry import AddonRegistry

__version__ = "0.1.0"
__all__ = [
    "AddonClient",
    "AddonManifest",
    "CatalogDescriptor",
    "Meta",
    "MetaPreview",
    "Stream",
    "Video",
    "AddonRegistry",
    "__version__",
]
