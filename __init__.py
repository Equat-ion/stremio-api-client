# Copyright (C) 2024 Episodes Contributors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
src/stremio — pure-Python Stremio Addon Protocol client library.

Public surface::

    AddonClient         — HTTP client for a single addon endpoint
    AddonRegistry       — manages installed addons (SQLite-backed)
    AddonManifestModel  — GObject model wrapping a parsed manifest
    MetaPreviewModel    — lightweight catalog row model
    MetaModel           — full detail model (movies / series)
    VideoModel          — episode / video entry (inside a series MetaModel)
    StreamModel         — playable stream object
"""

from .addon_manifest_model import AddonManifestModel  # noqa: F401
from .meta_model import MetaPreviewModel, MetaModel, VideoModel  # noqa: F401
from .stream_model import StreamModel  # noqa: F401
from .addon_client import AddonClient  # noqa: F401
from .addon_registry import AddonRegistry  # noqa: F401
