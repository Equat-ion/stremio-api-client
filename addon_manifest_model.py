# Copyright (C) 2024 Episodes Contributors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
GObject model wrapping a parsed Stremio addon manifest.

The manifest JSON schema is documented at:
https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/responses/manifest.md
"""

from __future__ import annotations

import json
import logging
from typing import Any

from gi.repository import GLib, GObject

log = logging.getLogger(__name__)


class AddonManifestModel(GObject.GObject):
    """
    GObject representation of a Stremio addon manifest.

    Properties map 1-to-1 onto the manifest JSON keys so that Blueprint
    UI templates can bind directly.

    Properties:
        addon_id (str)         : unique addon identifier (manifest "id" field)
        name (str)             : human-readable addon name
        version (str)          : semver version string
        description (str)      : short description / tagline
        logo (str)             : URL to the addon logo image (may be empty)
        background (str)       : URL to the addon background image (may be empty)
        resources (str[])      : list of resources the addon provides
                                 e.g. ["catalog", "meta", "stream"]
        types (str[])          : content types  e.g. ["movie", "series"]
        id_prefixes (str[])    : ID prefix filter e.g. ["tt"] for IMDb IDs
        catalogs_json (str)    : JSON-encoded list of catalog descriptors
        behavior_hints_json (str): JSON-encoded behaviorHints object
        manifest_url (str)     : the URL from which this manifest was fetched
        enabled (bool)         : whether the addon is currently enabled
        configurable (bool)    : shortcut for behaviorHints.configurable

    Methods:
        supports(resource, type_, id_prefix) -> bool
            Returns True if this addon can handle the given request.
        to_dict() -> dict
            Serialise back to a plain dict (round-trip safe).
        from_dict(manifest_url, d) -> AddonManifestModel  [classmethod]
            Deserialise from a manifest dict.

    Signals:
        None
    """

    __gtype_name__ = 'AddonManifestModel'

    # ------------------------------------------------------------------ #
    # GObject properties
    # ------------------------------------------------------------------ #
    addon_id = GObject.Property(type=str, default='')
    name = GObject.Property(type=str, default='')
    version = GObject.Property(type=str, default='')
    description = GObject.Property(type=str, default='')
    logo = GObject.Property(type=str, default='')
    background = GObject.Property(type=str, default='')
    resources = GObject.Property(type=GLib.strv_get_type())
    types = GObject.Property(type=GLib.strv_get_type())
    id_prefixes = GObject.Property(type=GLib.strv_get_type())
    catalogs_json = GObject.Property(type=str, default='[]')
    behavior_hints_json = GObject.Property(type=str, default='{}')
    manifest_url = GObject.Property(type=str, default='')
    enabled = GObject.Property(type=bool, default=True)

    # convenience read-only derived from behavior_hints_json
    configurable = GObject.Property(type=bool, default=False)

    # ------------------------------------------------------------------ #
    # Construction
    # ------------------------------------------------------------------ #
    def __init__(self, manifest_url: str = '', d: dict | None = None) -> None:
        super().__init__()
        self.manifest_url = manifest_url
        if d:
            self._populate(d)

    def _populate(self, d: dict) -> None:
        """Fill properties from a raw manifest dict."""
        self.addon_id = str(d.get('id', ''))
        self.name = str(d.get('name', ''))
        self.version = str(d.get('version', ''))
        self.description = str(d.get('description', ''))
        self.logo = str(d.get('logo', '') or '')
        self.background = str(d.get('background', '') or '')

        resources = d.get('resources', [])
        # resources can be strings or dicts with 'name' key
        self.resources = [
            r if isinstance(r, str) else r.get('name', '')
            for r in resources
        ]

        self.types = list(d.get('types', []))
        self.id_prefixes = list(d.get('idPrefixes', []))
        self.catalogs_json = json.dumps(d.get('catalogs', []))

        hints = d.get('behaviorHints', {}) or {}
        self.behavior_hints_json = json.dumps(hints)
        self.configurable = bool(hints.get('configurable', False))

    # ------------------------------------------------------------------ #
    # Class-method constructor
    # ------------------------------------------------------------------ #
    @classmethod
    def from_dict(cls, manifest_url: str, d: dict) -> 'AddonManifestModel':
        """
        Create an AddonManifestModel from a manifest URL and a parsed dict.

        Args:
            manifest_url: the URL this manifest was fetched from
            d: the parsed manifest JSON object

        Returns:
            AddonManifestModel
        """
        instance = cls(manifest_url=manifest_url, d=d)
        return instance

    # ------------------------------------------------------------------ #
    # Public helpers
    # ------------------------------------------------------------------ #
    def supports(self, resource: str, type_: str, id_prefix: str | None = None) -> bool:
        """
        Return True if this addon declares support for the given request.

        Args:
            resource:   e.g. "catalog", "meta", "stream", "subtitles"
            type_:      e.g. "movie", "series"
            id_prefix:  optional id prefix filter (e.g. "tt" for IMDb)

        Returns:
            bool
        """
        if not self.enabled:
            return False

        # Check resource (handle both plain-string and object entries)
        raw_resources = json.loads(
            self.behavior_hints_json
        ) if self.behavior_hints_json else {}  # not used here; just checking self.resources

        if resource not in (self.resources or []):
            return False

        # Check type
        if type_ and type_ not in (self.types or []):
            return False

        # Check id prefix — if the addon declares idPrefixes, the given
        # prefix must match at least one of them.
        if id_prefix and self.id_prefixes:
            if not any(id_prefix.startswith(p) or p.startswith(id_prefix)
                       for p in self.id_prefixes):
                return False

        return True

    def catalogs(self) -> list[dict]:
        """Return the parsed list of catalog descriptors."""
        try:
            return json.loads(self.catalogs_json)
        except (json.JSONDecodeError, TypeError):
            return []

    def behavior_hints(self) -> dict:
        """Return the parsed behaviorHints dict."""
        try:
            return json.loads(self.behavior_hints_json)
        except (json.JSONDecodeError, TypeError):
            return {}

    def to_dict(self) -> dict[str, Any]:
        """Serialise back to a manifest-compatible dict."""
        return {
            'id': self.addon_id,
            'name': self.name,
            'version': self.version,
            'description': self.description,
            'logo': self.logo,
            'background': self.background,
            'resources': list(self.resources or []),
            'types': list(self.types or []),
            'idPrefixes': list(self.id_prefixes or []),
            'catalogs': self.catalogs(),
            'behaviorHints': self.behavior_hints(),
        }

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f'<AddonManifestModel id={self.addon_id!r} '
            f'name={self.name!r} version={self.version!r}>'
        )
