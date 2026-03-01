# Copyright (C) 2024 Episodes Contributors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
GObject model for a Stremio playable stream.

A StreamObject can represent four mutually exclusive playback types:
  • HTTP URL      — direct playback via mpv / GStreamer
  • InfoHash      — BitTorrent magnet / torrent; needs TorrentStreamer
  • YouTube ID    — ytId passed to the YouTube player or yt-dlp
  • External URL  — handed off to xdg-open (e.g. Magnet link, external player)

Documentation:
  https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/responses/stream.md
"""

from __future__ import annotations

import json
import logging
from typing import Any

from gi.repository import GLib, GObject

log = logging.getLogger(__name__)


class StreamModel(GObject.GObject):
    """
    GObject representation of a Stremio stream object.

    Properties:
        name (str)              : short streaming source name (e.g. addon name + quality)
        description (str)       : multi-line description shown in the picker
        url (str)               : direct HTTP/HTTPS URL (set when is_http() == True)
        info_hash (str)         : hex torrent info-hash (set when is_torrent() == True)
        file_idx (int)          : file index in the torrent (-1 = auto-select)
        yt_id (str)             : YouTube video ID (set when is_youtube() == True)
        external_url (str)      : URL handed to xdg-open (set when is_external() == True)
        subtitle_tracks_json (str): JSON list of subtitle track dicts
        behavior_hints_json (str): JSON behaviorHints dict
        addon_id (str)          : the addon that returned this stream
        addon_name (str)        : display name of the source addon

    Methods:
        is_http() -> bool
        is_torrent() -> bool
        is_youtube() -> bool
        is_external() -> bool
        behavior_hints() -> dict
        subtitle_tracks() -> list[dict]
        to_dict() -> dict
        from_dict(d, addon_id, addon_name) -> StreamModel  [classmethod]

    Signals:
        None
    """

    __gtype_name__ = 'StreamModel'

    name = GObject.Property(type=str, default='')
    description = GObject.Property(type=str, default='')
    url = GObject.Property(type=str, default='')
    info_hash = GObject.Property(type=str, default='')
    file_idx = GObject.Property(type=int, default=-1)
    yt_id = GObject.Property(type=str, default='')
    external_url = GObject.Property(type=str, default='')
    subtitle_tracks_json = GObject.Property(type=str, default='[]')
    behavior_hints_json = GObject.Property(type=str, default='{}')
    addon_id = GObject.Property(type=str, default='')
    addon_name = GObject.Property(type=str, default='')

    def __init__(
        self,
        d: dict | None = None,
        addon_id: str = '',
        addon_name: str = '',
    ) -> None:
        super().__init__()
        self.addon_id = addon_id
        self.addon_name = addon_name
        if d:
            self._populate(d)

    def _populate(self, d: dict) -> None:
        self.name = str(d.get('name', '') or '')
        self.description = str(d.get('description', '') or d.get('title', '') or '')
        self.url = str(d.get('url', '') or '')
        self.info_hash = str(d.get('infoHash', '') or '')
        self.file_idx = int(d.get('fileIdx', -1) if d.get('fileIdx') is not None else -1)
        self.yt_id = str(d.get('ytId', '') or '')
        self.external_url = str(d.get('externalUrl', '') or '')

        subtitles = d.get('subtitles', []) or []
        self.subtitle_tracks_json = json.dumps(subtitles)

        hints = d.get('behaviorHints', {}) or {}
        self.behavior_hints_json = json.dumps(hints)

    # ------------------------------------------------------------------ #
    # Class-method constructor
    # ------------------------------------------------------------------ #
    @classmethod
    def from_dict(
        cls,
        d: dict,
        addon_id: str = '',
        addon_name: str = '',
    ) -> 'StreamModel':
        return cls(d=d, addon_id=addon_id, addon_name=addon_name)

    # ------------------------------------------------------------------ #
    # Stream-type helpers
    # ------------------------------------------------------------------ #
    def is_http(self) -> bool:
        """True when the stream is a direct HTTP/HTTPS URL."""
        return bool(self.url) and not self.is_external()

    def is_torrent(self) -> bool:
        """True when the stream is a BitTorrent info-hash."""
        return bool(self.info_hash)

    def is_youtube(self) -> bool:
        """True when the stream is a YouTube video ID."""
        return bool(self.yt_id)

    def is_external(self) -> bool:
        """True when the stream must be opened by xdg-open."""
        return bool(self.external_url)

    def is_p2p(self) -> bool:
        """True if the stream carries a P2P warning flag."""
        return self.is_torrent() or bool(
            self.behavior_hints().get('notWebReady', False)
        )

    # ------------------------------------------------------------------ #
    # Parsed accessors
    # ------------------------------------------------------------------ #
    def behavior_hints(self) -> dict[str, Any]:
        try:
            return json.loads(self.behavior_hints_json)
        except (json.JSONDecodeError, TypeError):
            return {}

    def subtitle_tracks(self) -> list[dict[str, Any]]:
        try:
            return json.loads(self.subtitle_tracks_json)
        except (json.JSONDecodeError, TypeError):
            return []

    # ------------------------------------------------------------------ #
    # Serialisation
    # ------------------------------------------------------------------ #
    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            'name': self.name,
            'description': self.description,
            'behaviorHints': self.behavior_hints(),
        }
        if self.url:
            d['url'] = self.url
        if self.info_hash:
            d['infoHash'] = self.info_hash
        if self.file_idx >= 0:
            d['fileIdx'] = self.file_idx
        if self.yt_id:
            d['ytId'] = self.yt_id
        if self.external_url:
            d['externalUrl'] = self.external_url
        subtitles = self.subtitle_tracks()
        if subtitles:
            d['subtitles'] = subtitles
        return d

    def __repr__(self) -> str:  # pragma: no cover
        kind = (
            'HTTP' if self.is_http() else
            'torrent' if self.is_torrent() else
            'YouTube' if self.is_youtube() else
            'external' if self.is_external() else 'unknown'
        )
        return (
            f'<StreamModel [{kind}] name={self.name!r} addon={self.addon_id!r}>'
        )
