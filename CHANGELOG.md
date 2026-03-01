# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-03-02

### Added

- Initial release extracted from the Episodes GNOME application.
- `AddonClient` — synchronous and asynchronous HTTP client for a single addon
  endpoint using `httpx`.  Replaces the previous GObject + `requests` +
  `Gio.Task` implementation.
- `AddonManifest` / `CatalogDescriptor` — pure-Python dataclass models for
  addon manifests.
- `MetaPreview` / `Meta` / `Video` — pure-Python dataclass models for catalog
  and meta responses.
- `Stream` — pure-Python dataclass model for stream responses.
- `AddonRegistry` — SQLite-backed addon manager with configurable database path.
  No longer depends on the `shared` module from the Episodes app.
- Full test suite with `pytest`, `pytest-httpx`, and `pytest-asyncio`.
- MkDocs + Material theme documentation with `mkdocstrings` API reference.
- `pyproject.toml` with Hatchling build backend, ready for PyPI publication.

[Unreleased]: https://github.com/yourusername/stremio-addon-client/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/yourusername/stremio-addon-client/releases/tag/v0.1.0
