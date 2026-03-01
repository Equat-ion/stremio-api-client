# stremio-addon-client

A pure-Python, GObject-free client library for the [Stremio Addon Protocol](https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/README.md).

## What is Stremio?

[Stremio](https://www.stremio.com/) is an open media-center platform. Its **Addon Protocol** lets independent developers publish addons (small HTTP services) that provide catalogs, metadata, streams, and subtitles.  This library is a standalone Python client for that protocol.

## What this library provides

| Class | Description |
|---|---|
| [`AddonClient`](api/client.md) | Sync + async HTTP client for a single addon endpoint |
| [`AddonRegistry`](api/registry.md) | SQLite-backed addon manager |
| [`AddonManifest`](api/models/manifest.md) | Parsed manifest dataclass |
| [`CatalogDescriptor`](api/models/manifest.md) | Single catalog entry in a manifest |
| [`MetaPreview`](api/models/meta.md) | Lightweight catalog row |
| [`Meta`](api/models/meta.md) | Full detail object (movie / series) |
| [`Video`](api/models/meta.md) | Episode / video entry inside a `Meta` |
| [`Stream`](api/models/stream.md) | Playable stream object |

## Design goals

- **Zero GUI-toolkit dependencies** — no GObject, no GTK, no GLib.
- **Sync and async** — `httpx` provides both APIs.
- **Typed** — all responses are parsed into `@dataclass` models.
- **Cacheable** — per-resource configurable TTL cache.
- **Minimal** — single dependency (`httpx`).

## Quick start

```python
from stremio_addon_client import AddonClient

with AddonClient("https://v3-cinemeta.strem.io/manifest.json") as client:
    manifest = client.fetch_manifest()
    print(f"{manifest.name} {manifest.version}")

    metas = client.fetch_catalog("movie", "top")
    for m in metas[:5]:
        print(f"  {m.name} ({m.imdb_rating})")
```

See [Getting Started](getting-started.md) for more detailed examples.
