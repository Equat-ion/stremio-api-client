"""
Dataclass model for a Stremio addon manifest.

The manifest JSON schema is defined at:
https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/responses/manifest.md
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CatalogDescriptor:
    """A single catalog entry declared in the addon manifest.

    Attributes:
        type_: Content type (e.g. ``"movie"``, ``"series"``).
        id: Catalog identifier (e.g. ``"top"``).
        name: Human-readable catalog name.
        extra: Optional extra-parameters the catalog accepts (e.g. ``search``, ``genre``).
        extra_required: Extra parameters that *must* be supplied in requests.
        extra_supported: All extra parameters supported by this catalog.
    """

    type_: str
    id: str
    name: str = ""
    extra: list[dict[str, Any]] = field(default_factory=list)
    extra_required: list[str] = field(default_factory=list)
    extra_supported: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CatalogDescriptor":
        """Deserialise from a raw catalog dict."""
        extra = d.get("extra", []) or []
        required = d.get("extraRequired", []) or [
            e["name"] for e in extra if e.get("isRequired")
        ]
        supported = d.get("extraSupported", []) or [e["name"] for e in extra if "name" in e]
        return cls(
            type_=str(d.get("type", "")),
            id=str(d.get("id", "")),
            name=str(d.get("name", "") or ""),
            extra=list(extra),
            extra_required=list(required),
            extra_supported=list(supported),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialise back to the manifest catalog format."""
        d: dict[str, Any] = {"type": self.type_, "id": self.id, "name": self.name}
        if self.extra:
            d["extra"] = self.extra
        if self.extra_required:
            d["extraRequired"] = self.extra_required
        if self.extra_supported:
            d["extraSupported"] = self.extra_supported
        return d


@dataclass
class AddonManifest:
    """Parsed representation of a Stremio addon manifest.

    This is a plain Python dataclass — no GUI toolkit dependencies.

    Attributes:
        addon_id: Unique addon identifier from the ``id`` field.
        name: Human-readable addon name.
        version: Semver version string.
        description: Short description / tagline.
        logo: URL to the addon logo image (may be empty).
        background: URL to the addon background image (may be empty).
        resources: Resources the addon provides (e.g. ``["catalog", "meta", "stream"]``).
        types: Content types supported (e.g. ``["movie", "series"]``).
        id_prefixes: ID prefix filter (e.g. ``["tt"]`` for IMDb IDs).
        catalogs: Parsed list of :class:`CatalogDescriptor` objects.
        behavior_hints: Raw ``behaviorHints`` dict from the manifest.
        manifest_url: The URL from which this manifest was fetched.
        enabled: Whether the addon is currently active.
    """

    addon_id: str = ""
    name: str = ""
    version: str = ""
    description: str = ""
    logo: str = ""
    background: str = ""
    resources: list[str] = field(default_factory=list)
    types: list[str] = field(default_factory=list)
    id_prefixes: list[str] = field(default_factory=list)
    catalogs: list[CatalogDescriptor] = field(default_factory=list)
    behavior_hints: dict[str, Any] = field(default_factory=dict)
    manifest_url: str = ""
    enabled: bool = True

    # ------------------------------------------------------------------
    # Constructors
    # ------------------------------------------------------------------
    @classmethod
    def from_dict(cls, d: dict[str, Any], *, manifest_url: str = "") -> "AddonManifest":
        """Create an :class:`AddonManifest` from a raw manifest dict.

        Args:
            d: Parsed manifest JSON object.
            manifest_url: URL the manifest was fetched from.

        Returns:
            A populated :class:`AddonManifest` instance.
        """
        resources_raw = d.get("resources", []) or []
        resources = [
            r if isinstance(r, str) else str(r.get("name", "")) for r in resources_raw
        ]
        catalogs = [CatalogDescriptor.from_dict(c) for c in (d.get("catalogs", []) or [])]
        hints = d.get("behaviorHints", {}) or {}
        return cls(
            addon_id=str(d.get("id", "")),
            name=str(d.get("name", "") or ""),
            version=str(d.get("version", "") or ""),
            description=str(d.get("description", "") or ""),
            logo=str(d.get("logo", "") or ""),
            background=str(d.get("background", "") or ""),
            resources=resources,
            types=list(d.get("types", []) or []),
            id_prefixes=list(d.get("idPrefixes", []) or []),
            catalogs=catalogs,
            behavior_hints=dict(hints),
            manifest_url=manifest_url,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @property
    def configurable(self) -> bool:
        """``True`` if the addon declares ``behaviorHints.configurable``."""
        return bool(self.behavior_hints.get("configurable", False))

    def supports(
        self,
        resource: str,
        type_: str,
        id_prefix: str | None = None,
    ) -> bool:
        """Return ``True`` if this addon can handle the given request.

        Args:
            resource: Resource name, e.g. ``"catalog"``, ``"stream"``.
            type_: Content type, e.g. ``"movie"``, ``"series"``.
            id_prefix: Optional ID prefix to check against ``idPrefixes``.

        Returns:
            ``True`` if the addon declares support for the combination.
        """
        if not self.enabled:
            return False
        if resource not in self.resources:
            return False
        if type_ and type_ not in self.types:
            return False
        if id_prefix and self.id_prefixes:
            if not any(
                id_prefix.startswith(p) or p.startswith(id_prefix)
                for p in self.id_prefixes
            ):
                return False
        return True

    def to_dict(self) -> dict[str, Any]:
        """Serialise back to a manifest-compatible dict.

        Returns:
            A dict that round-trips through :meth:`from_dict`.
        """
        return {
            "id": self.addon_id,
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "logo": self.logo,
            "background": self.background,
            "resources": self.resources,
            "types": self.types,
            "idPrefixes": self.id_prefixes,
            "catalogs": [c.to_dict() for c in self.catalogs],
            "behaviorHints": self.behavior_hints,
        }

    def to_json(self) -> str:
        """Serialise to a JSON string."""
        return json.dumps(self.to_dict())

    def __repr__(self) -> str:
        return f"<AddonManifest id={self.addon_id!r} name={self.name!r} version={self.version!r}>"
