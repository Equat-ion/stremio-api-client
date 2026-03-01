# Getting Started

## Installation

```bash
pip install stremio-addon-client
```

Or with [uv](https://github.com/astral-sh/uv):

```bash
uv add stremio-addon-client
```

## Prerequisites

- Python **3.11 or later**
- No system libraries required

## Synchronous usage

The simplest way to use the library is via the synchronous API with `AddonClient`
as a context manager:

```python
from stremio_addon_client import AddonClient

with AddonClient("https://v3-cinemeta.strem.io/manifest.json") as client:

    # 1. Fetch and inspect the manifest
    manifest = client.fetch_manifest()
    print(manifest.name, manifest.version)
    print("Resources:", manifest.resources)
    print("Types:", manifest.types)

    # 2. Browse a catalog
    movies = client.fetch_catalog("movie", "top")
    for m in movies[:3]:
        print(f"  {m.name} [{m.imdb_rating}] – {m.release_info}")

    # 3. Fetch full metadata for one item
    meta = client.fetch_meta("movie", "tt0120338")
    if meta:
        print("Cast:", ", ".join(meta.cast[:3]))
        print("Director:", meta.director)

    # 4. Fetch streams
    streams = client.fetch_streams("movie", "tt0120338")
    for s in streams:
        print(f"  [{s.stream_type}] {s.name}")

    # 5. Search with extra parameters
    results = client.fetch_catalog("movie", "top", extra={"search": "inception"})
```

## Asynchronous usage

For use in `asyncio` applications, every fetch method has an `async_*` counterpart.
The client must be used as an **async context manager** to initialise the async
HTTP session:

```python
import asyncio
from stremio_addon_client import AddonClient

async def main():
    async with AddonClient("https://v3-cinemeta.strem.io/manifest.json") as client:
        manifest = await client.async_fetch_manifest()
        metas    = await client.async_fetch_catalog("movie", "top")
        meta     = await client.async_fetch_meta("movie", "tt0120338")
        streams  = await client.async_fetch_streams("movie", "tt0120338")

        for s in streams:
            print(s.stream_type, s.name)

asyncio.run(main())
```

!!! warning
    Calling an `async_*` method without first entering the async context manager
    raises a `RuntimeError`.

## Addon Registry

The `AddonRegistry` class manages a list of installed addons in an SQLite database.

```python
from stremio_addon_client import AddonRegistry

# Default path: ~/.local/share/stremio-addon-client/addons.db
registry = AddonRegistry()

# Or specify a custom path:
registry = AddonRegistry(db_path="/tmp/my-app/addons.db")

# Install default addons (Cinemeta)
registry.bootstrap()

# Install a third-party addon
registry.install("https://torrentio.strem.fun/manifest.json")

# List all installed addons
for addon in registry.get_all():
    status = "✓" if addon.enabled else "✗"
    print(f"  [{status}] {addon.name} ({addon.addon_id})")

# Get AddonClient instances that support movie streams
stream_clients = registry.get_for_resource("stream", "movie")
for client in stream_clients:
    streams = client.fetch_streams("movie", "tt0120338")

# Enable / disable
registry.set_enabled("com.torrentio", False)

# Uninstall
registry.uninstall("com.torrentio")
```

## Configuring TTL cache

Every `AddonClient` instance has a per-resource TTL cache.  You can customise the
TTLs at construction time:

```python
from stremio_addon_client import AddonClient

client = AddonClient(
    "https://v3-cinemeta.strem.io/manifest.json",
    ttl_manifest=3600,    # 1 hour (default: 24 h)
    ttl_catalog=60,       # 1 minute (default: 10 min)
    ttl_meta=300,         # 5 minutes (default: 6 h)
    ttl_streams=30,       # 30 seconds (default: 1 min)
)
```

To manually invalidate the cache:

```python
client.invalidate_cache()            # clear all
client.invalidate_cache("catalog")   # clear only catalog entries
client.invalidate_cache("meta")      # clear only meta entries
```

## Working with models

All API responses are returned as typed Python dataclasses.

### Stream types

```python
for stream in streams:
    if stream.is_http():
        print("Direct URL:", stream.url)
    elif stream.is_torrent():
        print("InfoHash:", stream.info_hash, "File idx:", stream.file_idx)
    elif stream.is_youtube():
        print("YouTube ID:", stream.yt_id)
    elif stream.is_external():
        print("External:", stream.external_url)

    if stream.is_p2p():
        print("  (P2P stream)")
```

### Series episodes

```python
meta = client.fetch_meta("series", "tt0944947")
if meta:
    for video in meta.videos:
        print(f"  S{video.season:02d}E{video.episode:02d} – {video.title}")
        # fetch streams for a specific episode
        streams = client.fetch_streams("series", video.video_id)
```
