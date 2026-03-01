# AddonRegistry

`AddonRegistry` manages installed Stremio addons using a local SQLite database.

::: stremio_addon_client.registry.AddonRegistry
    options:
      members:
        - __init__
        - create_table
        - install
        - uninstall
        - set_enabled
        - get_all
        - get_by_id
        - get_for_resource
        - bootstrap
