# Copyright (C) 2024 Episodes Contributors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
GObject models for Stremio meta objects.

Three model classes are provided:

MetaPreviewModel — lightweight catalog row (poster, title, year, type).
MetaModel        — full detail object returned by /meta/{type}/{id}.json.
VideoModel       — a single episode / video entry inside a series MetaModel.

Documentation:
  https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/responses/meta.md
"""

from __future__ import annotations

import json
import logging
from typing import Any

from gi.repository import GLib, GObject

log = logging.getLogger(__name__)


# ------------------------------------------------------------------ #
# VideoModel
# ------------------------------------------------------------------ #
class VideoModel(GObject.GObject):
    """
    A single video entry (episode or movie clip) inside a meta object.

    Properties:
        video_id (str)      : unique video identifier used for stream lookups
        title (str)         : episode / video title
        released (str)      : ISO 8601 air/release date
        thumbnail (str)     : thumbnail image URL
        overview (str)      : episode synopsis
        season (int)        : season number (0 for movies / specials)
        episode (int)       : episode number within the season
        trailer_url (str)   : optional YouTube trailer URL
        watched (bool)      : local watched flag (not from addon)
        watch_progress (int): watch progress in seconds (local)
    """

    __gtype_name__ = 'VideoModel'

    video_id = GObject.Property(type=str, default='')
    title = GObject.Property(type=str, default='')
    released = GObject.Property(type=str, default='')
    thumbnail = GObject.Property(type=str, default='')
    overview = GObject.Property(type=str, default='')
    season = GObject.Property(type=int, default=0)
    episode = GObject.Property(type=int, default=0)
    trailer_url = GObject.Property(type=str, default='')
    watched = GObject.Property(type=bool, default=False)
    watch_progress = GObject.Property(type=int, default=0)

    def __init__(self, d: dict | None = None) -> None:
        super().__init__()
        if d:
            self._populate(d)

    def _populate(self, d: dict) -> None:
        self.video_id = str(d.get('id', ''))
        self.title = str(d.get('title', '') or '')
        self.released = str(d.get('released', '') or '')
        self.thumbnail = str(d.get('thumbnail', '') or '')
        self.overview = str(d.get('overview', '') or '')
        self.season = int(d.get('season', 0) or 0)
        self.episode = int(d.get('episode', 0) or 0)
        # trailer may be a list of dicts with 'source' key or a plain URL string
        trailers = d.get('trailers', []) or []
        if trailers and isinstance(trailers[0], dict):
            self.trailer_url = str(trailers[0].get('source', '') or '')
        elif trailers and isinstance(trailers[0], str):
            self.trailer_url = trailers[0]

    @classmethod
    def from_dict(cls, d: dict) -> 'VideoModel':
        return cls(d=d)

    def to_dict(self) -> dict[str, Any]:
        return {
            'id': self.video_id,
            'title': self.title,
            'released': self.released,
            'thumbnail': self.thumbnail,
            'overview': self.overview,
            'season': self.season,
            'episode': self.episode,
        }

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f'<VideoModel id={self.video_id!r} '
            f'S{self.season:02d}E{self.episode:02d} {self.title!r}>'
        )


# ------------------------------------------------------------------ #
# MetaPreviewModel
# ------------------------------------------------------------------ #
class MetaPreviewModel(GObject.GObject):
    """
    Lightweight model for a single entry in a catalog response.

    Properties:
        meta_id (str)       : content identifier (e.g. "tt0120338")
        type_ (str)         : content type: "movie" | "series" | "channel" | "tv"
        name (str)          : display title
        poster (str)        : poster image URL
        poster_shape (str)  : "poster" (portrait) | "landscape" | "square"
        background (str)    : backdrop image URL
        logo (str)          : logo image URL
        description (str)   : short synopsis
        release_info (str)  : year or year-range string e.g. "2010" or "2010-2015"
        imdb_rating (str)   : IMDb rating string e.g. "8.3"
        runtime (str)       : runtime string e.g. "2h 22min"
        genres (str[])      : list of genre strings
        addon_id (str)      : the addon that provided this preview
        in_library (bool)   : local flag, True if item is in the user's library
    """

    __gtype_name__ = 'MetaPreviewModel'

    meta_id = GObject.Property(type=str, default='')
    type_ = GObject.Property(type=str, default='')
    name = GObject.Property(type=str, default='')
    poster = GObject.Property(type=str, default='')
    poster_shape = GObject.Property(type=str, default='poster')
    background = GObject.Property(type=str, default='')
    logo = GObject.Property(type=str, default='')
    description = GObject.Property(type=str, default='')
    release_info = GObject.Property(type=str, default='')
    imdb_rating = GObject.Property(type=str, default='')
    runtime = GObject.Property(type=str, default='')
    genres = GObject.Property(type=GLib.strv_get_type())
    addon_id = GObject.Property(type=str, default='')
    in_library = GObject.Property(type=bool, default=False)
    # Local-only: 0.0 = unwatched / unknown, 0.0–1.0 = fraction watched
    watch_progress_pct = GObject.Property(type=float, default=0.0)

    def __init__(self, d: dict | None = None, addon_id: str = '') -> None:
        super().__init__()
        self.addon_id = addon_id
        if d:
            self._populate(d)

    def _populate(self, d: dict) -> None:
        self.meta_id = str(d.get('id', ''))
        self.type_ = str(d.get('type', ''))
        self.name = str(d.get('name', '') or '')
        self.poster = str(d.get('poster', '') or '')
        self.poster_shape = str(d.get('posterShape', 'poster') or 'poster')
        self.background = str(d.get('background', '') or '')
        self.logo = str(d.get('logo', '') or '')
        self.description = str(d.get('description', '') or '')
        self.release_info = str(d.get('releaseInfo', '') or '')
        self.imdb_rating = str(d.get('imdbRating', '') or '')
        self.runtime = str(d.get('runtime', '') or '')
        self.genres = list(d.get('genres', []) or [])

    @classmethod
    def from_dict(cls, d: dict, addon_id: str = '') -> 'MetaPreviewModel':
        return cls(d=d, addon_id=addon_id)

    @classmethod
    def from_legacy(cls, content: Any) -> 'MetaPreviewModel':
        """
        Build a MetaPreviewModel from a legacy MovieModel or SeriesModel.

        Used by ContentView (Phase 11 legacy) so PosterButton can accept a
        uniform type.
        """
        m = cls()
        m.meta_id = str(getattr(content, 'id', ''))
        # Distinguish movie vs. series by the presence of a movie-only attribute
        m.type_ = 'movie' if hasattr(content, 'budget') else 'series'
        m.name = str(getattr(content, 'title', '') or '')
        m.poster = str(getattr(content, 'poster_path', '') or '')
        release = str(getattr(content, 'release_date', '') or '')
        m.release_info = release[:4] if release else ''
        m.in_library = True  # item is already in the local database
        return m

    def to_dict(self) -> dict[str, Any]:
        return {
            'id': self.meta_id,
            'type': self.type_,
            'name': self.name,
            'poster': self.poster,
            'posterShape': self.poster_shape,
            'background': self.background,
            'logo': self.logo,
            'description': self.description,
            'releaseInfo': self.release_info,
            'imdbRating': self.imdb_rating,
            'runtime': self.runtime,
            'genres': list(self.genres or []),
        }

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f'<MetaPreviewModel id={self.meta_id!r} '
            f'type={self.type_!r} name={self.name!r}>'
        )


# ------------------------------------------------------------------ #
# MetaModel
# ------------------------------------------------------------------ #
class MetaModel(MetaPreviewModel):
    """
    Full detail model returned by /meta/{type}/{id}.json.

    Extends MetaPreviewModel with full metadata and a list of VideoModel
    objects for series content.

    Additional properties:
        cast (str[])         : list of cast member names
        director (str[])     : list of director names
        writer (str[])       : list of writer names
        awards (str)         : awards text
        website (str)        : official website URL
        trailers_json (str)  : JSON list of trailer objects
        links_json (str)     : JSON list of link objects
        videos_json (str)    : JSON list of raw video dicts (loaded as VideoModel)
        behavior_hints_json (str): JSON behaviorHints dict
        source_addon_id (str): which addon provided this full meta
    """

    __gtype_name__ = 'MetaModel'

    cast = GObject.Property(type=GLib.strv_get_type())
    director = GObject.Property(type=GLib.strv_get_type())
    writer = GObject.Property(type=GLib.strv_get_type())
    awards = GObject.Property(type=str, default='')
    website = GObject.Property(type=str, default='')
    trailers_json = GObject.Property(type=str, default='[]')
    links_json = GObject.Property(type=str, default='[]')
    videos_json = GObject.Property(type=str, default='[]')
    behavior_hints_json = GObject.Property(type=str, default='{}')
    source_addon_id = GObject.Property(type=str, default='')

    # ---- computed / in-memory ------
    _videos: list  # list of VideoModel, not a GObject property

    def __init__(self, d: dict | None = None, addon_id: str = '') -> None:
        super().__init__(d=None, addon_id=addon_id)  # don't double-populate
        self._videos = []
        if d:
            self._populate_full(d)

    def _populate_full(self, d: dict) -> None:
        """Populate both preview fields and extended fields from a meta dict."""
        # populate base preview fields first
        self._populate(d)

        # extended fields
        self.cast = list(d.get('cast', []) or [])
        # cast can also be a comma-separated string in some addons
        if self.cast and isinstance(self.cast[0], str) and ',' in self.cast[0] and len(self.cast) == 1:
            self.cast = [s.strip() for s in self.cast[0].split(',')]

        self.director = list(d.get('director', []) or [])
        if isinstance(self.director, str):
            self.director = [self.director]

        self.writer = list(d.get('writer', []) or [])
        self.awards = str(d.get('awards', '') or '')
        self.website = str(d.get('website', '') or '')
        self.trailers_json = json.dumps(d.get('trailers', []) or [])
        self.links_json = json.dumps(d.get('links', []) or [])

        raw_videos = d.get('videos', []) or []
        self.videos_json = json.dumps(raw_videos)
        self._videos = [VideoModel.from_dict(v) for v in raw_videos]

        hints = d.get('behaviorHints', {}) or {}
        self.behavior_hints_json = json.dumps(hints)

        self.source_addon_id = self.addon_id

    @classmethod
    def from_dict(cls, d: dict, addon_id: str = '') -> 'MetaModel':  # type: ignore[override]
        return cls(d=d, addon_id=addon_id)

    def videos(self) -> list[VideoModel]:
        """Return parsed VideoModel list (may be empty for movies)."""
        if not self._videos and self.videos_json and self.videos_json != '[]':
            try:
                raw = json.loads(self.videos_json)
                self._videos = [VideoModel.from_dict(v) for v in raw]
            except (json.JSONDecodeError, TypeError):
                pass
        return self._videos

    def trailers(self) -> list[dict]:
        try:
            return json.loads(self.trailers_json)
        except (json.JSONDecodeError, TypeError):
            return []

    def links(self) -> list[dict]:
        try:
            return json.loads(self.links_json)
        except (json.JSONDecodeError, TypeError):
            return []

    def behavior_hints(self) -> dict:
        try:
            return json.loads(self.behavior_hints_json)
        except (json.JSONDecodeError, TypeError):
            return {}

    def to_dict(self) -> dict[str, Any]:  # type: ignore[override]
        base = super().to_dict()
        base.update({
            'cast': list(self.cast or []),
            'director': list(self.director or []),
            'writer': list(self.writer or []),
            'awards': self.awards,
            'website': self.website,
            'trailers': self.trailers(),
            'links': self.links(),
            'videos': [v.to_dict() for v in self.videos()],
            'behaviorHints': self.behavior_hints(),
        })
        return base

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f'<MetaModel id={self.meta_id!r} '
            f'type={self.type_!r} name={self.name!r} '
            f'videos={len(self._videos)}>'
        )
