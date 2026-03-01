# AddonClient

`AddonClient` is the core HTTP client for a single Stremio addon endpoint.
It supports both synchronous and asynchronous operation.

::: stremio_addon_client.client.AddonClient
    options:
      members:
        - __init__
        - fetch_manifest
        - fetch_catalog
        - fetch_meta
        - fetch_streams
        - fetch_subtitles
        - async_fetch_manifest
        - async_fetch_catalog
        - async_fetch_meta
        - async_fetch_streams
        - async_fetch_subtitles
        - invalidate_cache
        - close
