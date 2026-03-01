# Meta Models

Models representing Stremio metadata objects.

## MetaPreview

Lightweight model returned in catalog responses.

::: stremio_addon_client.models.meta.MetaPreview
    options:
      members:
        - from_dict
        - to_dict

## Meta

Full detail model returned by ``/meta/{type}/{id}.json``.

::: stremio_addon_client.models.meta.Meta
    options:
      members:
        - from_dict
        - to_dict

## Video

A single episode / video entry within a series `Meta`.

::: stremio_addon_client.models.meta.Video
    options:
      members:
        - from_dict
        - to_dict
