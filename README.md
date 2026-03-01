# stremio-addon-client

[![PyPI](https://img.shields.io/pypi/v/stremio-addon-client)](https://pypi.org/project/stremio-addon-client/)
[![Python](https://img.shields.io/pypi/pyversions/stremio-addon-client)](https://pypi.org/project/stremio-addon-client/)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Tests](https://github.com/yourusername/stremio-addon-client/actions/workflows/ci.yml/badge.svg)](https://github.com/yourusername/stremio-addon-client/actions)

A pure-Python, zero-GObject client library for the [Stremio Addon Protocol](https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/README.md).

## Features

- **Sync & async** — uses `httpx` under the hood, so you get both APIs for free.
- **TTL cache** — every response is cached with configurable per-resource TTLs.
- **Typed models** — all API responses are parsed into clean Python dataclasses (`AddonManifest`, `MetaPreview`, `Meta`, `Stream`, …).
- **Addon registry** — SQLite-backed registry to install/enable/disable addons.
- **No GObject / GTK** — works in any Python 3.11+ environment.

## Installation

```bash
pip install stremio-addon-client
```

Or with [uv](https://github.com/astral-sh/uv):

```bash
uv add stremio-addon-client
```

## Quick start

### Synchronous

```python
from stremio_addon_client import AddonClient

with AddonClient("https://v3-cinemeta.strem.io/manifest.json") as client:
    manifest = client.fetch_manifest()
    print(manifest.name, manifest.version)

    metas = client.fetch_catalog("movie", "top")
    for m in metas[:5]:
        print(m.name, m.imdb_rating)

    meta = client.fetch_meta("movie", "tt0120338")
    if meta:
        print(meta.cast)

    streams = client.fetch_streams("movie", "tt0120338")
    for s in streams:
        print(s.stream_type, s.name)
```

### Asynchronous

```python
import asyncio
from stremio_addon_client import AddonClient

async def main():
    async with AddonClient("https://v3-cinemeta.strem.io/manifest.json") as client:
        manifest = await client.async_fetch_manifest()
        metas    = await client.async_fetch_catalog("movie", "top")
        streams  = await client.async_fetch_streams("movie", "tt0120338")

asyncio.run(main())
```

### Addon Registry

```python
from stremio_addon_client import AddonRegistry

registry = AddonRegistry()          # uses ~/.local/share/stremio-addon-client/addons.db
registry.bootstrap()                # installs Cinemeta if not already present

registry.install("https://torrentio.strem.fun/manifest.json")

clients = registry.get_for_resource("stream", "movie")
for client in clients:
    print(client.addon_name)
```

## API overview

| Class | Description |
|---|---|
| `AddonClient` | HTTP client for a single addon endpoint |
| `AddonRegistry` | SQLite-backed addon manager |
| `AddonManifest` | Parsed manifest dataclass |
| `CatalogDescriptor` | Single catalog entry in a manifest |
| `MetaPreview` | Lightweight catalog row |
| `Meta` | Full detail object (movie / series) |
| `Video` | Episode / video entry |
| `Stream` | Playable stream object |

## Development

```bash
# Install uv (https://github.com/astral-sh/uv)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone and install
git clone https://github.com/yourusername/stremio-addon-client.git
cd stremio-addon-client
uv sync --all-extras

# Run tests
uv run pytest

# Build docs
uv run mkdocs serve
```

## License

GPL-3.0-or-later — see [LICENSE](LICENSE).
