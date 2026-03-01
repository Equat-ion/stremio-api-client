"""
Dataclass model for a Stremio playable stream.

A :class:`Stream` can represent four mutually-exclusive playback types:

- **HTTP URL** — direct playback via a media player.
- **Info-hash** — BitTorrent torrent referenced by hex info-hash.
- **YouTube ID** — ``ytId`` passed to a YouTube player or ``yt-dlp``.
- **External URL** — handed off to ``xdg-open`` (e.g. magnet link).

Documentation:
    https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/responses/stream.md
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Stream:
    """GObject-free representation of a Stremio stream object.

    Attributes:
        name: Short streaming-source name (e.g. addon name + quality tag).
        description: Multi-line description shown in the stream picker.
        url: Direct HTTP/HTTPS URL. Set when :meth:`is_http` is ``True``.
        info_hash: Hex torrent info-hash. Set when :meth:`is_torrent` is ``True``.
        file_idx: File index inside the torrent (``-1`` = auto-select).
        yt_id: YouTube video ID. Set when :meth:`is_youtube` is ``True``.
        external_url: URL passed to ``xdg-open``. Set when :meth:`is_external` is ``True``.
        subtitle_tracks: List of subtitle track dicts bundled with the stream.
        behavior_hints: Raw ``behaviorHints`` dict from the stream object.
        addon_id: ID of the addon that returned this stream.
        addon_name: Display name of the source addon.
    """

    name: str = ""
    description: str = ""
    url: str = ""
    info_hash: str = ""
    file_idx: int = -1
    yt_id: str = ""
    external_url: str = ""
    subtitle_tracks: list[dict[str, Any]] = field(default_factory=list)
    behavior_hints: dict[str, Any] = field(default_factory=dict)
    addon_id: str = ""
    addon_name: str = ""

    # ------------------------------------------------------------------
    # Constructors
    # ------------------------------------------------------------------
    @classmethod
    def from_dict(
        cls,
        d: dict[str, Any],
        *,
        addon_id: str = "",
        addon_name: str = "",
    ) -> "Stream":
        """Deserialise from a raw stream dict.

        Args:
            d: Raw dict from the ``streams`` array in a stream response.
            addon_id: ID of the addon that returned this stream.
            addon_name: Display name of the addon.

        Returns:
            A populated :class:`Stream` instance.
        """
        file_idx_raw = d.get("fileIdx")
        return cls(
            name=str(d.get("name", "") or ""),
            description=str(d.get("description", "") or d.get("title", "") or ""),
            url=str(d.get("url", "") or ""),
            info_hash=str(d.get("infoHash", "") or ""),
            file_idx=int(file_idx_raw) if file_idx_raw is not None else -1,
            yt_id=str(d.get("ytId", "") or ""),
            external_url=str(d.get("externalUrl", "") or ""),
            subtitle_tracks=list(d.get("subtitles", []) or []),
            behavior_hints=dict(d.get("behaviorHints", {}) or {}),
            addon_id=addon_id,
            addon_name=addon_name,
        )

    # ------------------------------------------------------------------
    # Stream-type helpers
    # ------------------------------------------------------------------
    def is_http(self) -> bool:
        """``True`` when the stream is a direct HTTP/HTTPS URL."""
        return bool(self.url) and not self.is_external()

    def is_torrent(self) -> bool:
        """``True`` when the stream is a BitTorrent info-hash."""
        return bool(self.info_hash)

    def is_youtube(self) -> bool:
        """``True`` when the stream is a YouTube video ID."""
        return bool(self.yt_id)

    def is_external(self) -> bool:
        """``True`` when the stream must be opened externally (e.g. via ``xdg-open``)."""
        return bool(self.external_url)

    def is_p2p(self) -> bool:
        """``True`` if the stream carries a P2P / not-web-ready flag."""
        return self.is_torrent() or bool(self.behavior_hints.get("notWebReady", False))

    @property
    def stream_type(self) -> str:
        """A human-readable label for the stream type.

        Returns one of ``"http"``, ``"torrent"``, ``"youtube"``, ``"external"``,
        or ``"unknown"``.
        """
        if self.is_http():
            return "http"
        if self.is_torrent():
            return "torrent"
        if self.is_youtube():
            return "youtube"
        if self.is_external():
            return "external"
        return "unknown"

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        """Serialise back to the Stremio stream dict format.

        Returns:
            A dict that round-trips through :meth:`from_dict`.
        """
        d: dict[str, Any] = {
            "name": self.name,
            "description": self.description,
            "behaviorHints": self.behavior_hints,
        }
        if self.url:
            d["url"] = self.url
        if self.info_hash:
            d["infoHash"] = self.info_hash
        if self.file_idx >= 0:
            d["fileIdx"] = self.file_idx
        if self.yt_id:
            d["ytId"] = self.yt_id
        if self.external_url:
            d["externalUrl"] = self.external_url
        if self.subtitle_tracks:
            d["subtitles"] = self.subtitle_tracks
        return d

    def __repr__(self) -> str:
        return (
            f"<Stream [{self.stream_type}] "
            f"name={self.name!r} addon={self.addon_id!r}>"
        )
