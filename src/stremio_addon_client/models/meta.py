"""
Dataclass models for Stremio meta objects.

Three model classes are provided:

- :class:`Video` — a single episode / video entry.
- :class:`MetaPreview` — lightweight catalog row (poster, title, year, type).
- :class:`Meta` — full detail object returned by ``/meta/{type}/{id}.json``.

Documentation:
    https://github.com/Stremio/stremio-addon-sdk/blob/master/docs/api/responses/meta.md
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# ------------------------------------------------------------------
# Video
# ------------------------------------------------------------------
@dataclass
class Video:
    """A single video entry (episode or movie clip) within a :class:`Meta` object.

    Attributes:
        video_id: Unique video identifier used for stream lookups.
        title: Episode / video title.
        released: ISO 8601 air / release date string.
        thumbnail: Thumbnail image URL.
        overview: Episode synopsis.
        season: Season number (``0`` for movies / specials).
        episode: Episode number within the season.
        trailer_url: Optional YouTube trailer URL.
    """

    video_id: str = ""
    title: str = ""
    released: str = ""
    thumbnail: str = ""
    overview: str = ""
    season: int = 0
    episode: int = 0
    trailer_url: str = ""

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Video":
        """Deserialise from a raw video dict.

        Args:
            d: Raw dict from the ``videos`` array in a meta response.

        Returns:
            A populated :class:`Video` instance.
        """
        trailers = d.get("trailers", []) or []
        trailer_url = ""
        if trailers:
            first = trailers[0]
            trailer_url = str(first.get("source", "") if isinstance(first, dict) else first)

        return cls(
            video_id=str(d.get("id", "")),
            title=str(d.get("title", "") or ""),
            released=str(d.get("released", "") or ""),
            thumbnail=str(d.get("thumbnail", "") or ""),
            overview=str(d.get("overview", "") or ""),
            season=int(d.get("season", 0) or 0),
            episode=int(d.get("episode", 0) or 0),
            trailer_url=trailer_url,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialise back to the Stremio video dict format."""
        return {
            "id": self.video_id,
            "title": self.title,
            "released": self.released,
            "thumbnail": self.thumbnail,
            "overview": self.overview,
            "season": self.season,
            "episode": self.episode,
        }

    def __repr__(self) -> str:
        return (
            f"<Video id={self.video_id!r} "
            f"S{self.season:02d}E{self.episode:02d} {self.title!r}>"
        )


# ------------------------------------------------------------------
# MetaPreview
# ------------------------------------------------------------------
@dataclass
class MetaPreview:
    """Lightweight model for a single entry in a catalog response.

    Attributes:
        meta_id: Content identifier (e.g. ``"tt0120338"``).
        type_: Content type: ``"movie"`` | ``"series"`` | ``"channel"`` | ``"tv"``.
        name: Display title.
        poster: Poster image URL.
        poster_shape: ``"poster"`` (portrait) | ``"landscape"`` | ``"square"``.
        background: Backdrop image URL.
        logo: Logo image URL.
        description: Short synopsis.
        release_info: Year or year-range string, e.g. ``"2010"`` or ``"2010-2015"``.
        imdb_rating: IMDb rating string, e.g. ``"8.3"``.
        runtime: Runtime string, e.g. ``"2h 22min"``.
        genres: List of genre strings.
        addon_id: ID of the addon that provided this preview.
    """

    meta_id: str = ""
    type_: str = ""
    name: str = ""
    poster: str = ""
    poster_shape: str = "poster"
    background: str = ""
    logo: str = ""
    description: str = ""
    release_info: str = ""
    imdb_rating: str = ""
    runtime: str = ""
    genres: list[str] = field(default_factory=list)
    addon_id: str = ""

    @classmethod
    def from_dict(cls, d: dict[str, Any], *, addon_id: str = "") -> "MetaPreview":
        """Deserialise from a raw catalog meta-preview dict.

        Args:
            d: Raw dict from the ``metas`` array in a catalog response.
            addon_id: ID of the addon that returned this item.

        Returns:
            A populated :class:`MetaPreview` instance.
        """
        return cls(
            meta_id=str(d.get("id", "")),
            type_=str(d.get("type", "")),
            name=str(d.get("name", "") or ""),
            poster=str(d.get("poster", "") or ""),
            poster_shape=str(d.get("posterShape", "poster") or "poster"),
            background=str(d.get("background", "") or ""),
            logo=str(d.get("logo", "") or ""),
            description=str(d.get("description", "") or ""),
            release_info=str(d.get("releaseInfo", "") or ""),
            imdb_rating=str(d.get("imdbRating", "") or ""),
            runtime=str(d.get("runtime", "") or ""),
            genres=list(d.get("genres", []) or []),
            addon_id=addon_id,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialise back to the Stremio meta-preview dict format."""
        return {
            "id": self.meta_id,
            "type": self.type_,
            "name": self.name,
            "poster": self.poster,
            "posterShape": self.poster_shape,
            "background": self.background,
            "logo": self.logo,
            "description": self.description,
            "releaseInfo": self.release_info,
            "imdbRating": self.imdb_rating,
            "runtime": self.runtime,
            "genres": self.genres,
        }

    def __repr__(self) -> str:
        return (
            f"<MetaPreview id={self.meta_id!r} "
            f"type={self.type_!r} name={self.name!r}>"
        )


# ------------------------------------------------------------------
# Meta (full detail)
# ------------------------------------------------------------------
@dataclass
class Meta(MetaPreview):
    """Full detail model returned by ``/meta/{type}/{id}.json``.

    Extends :class:`MetaPreview` with full metadata and a list of
    :class:`Video` objects for series content.

    Additional attributes:
        cast: List of cast member names.
        director: List of director names.
        writer: List of writer names.
        awards: Awards text.
        website: Official website URL.
        trailers: Raw list of trailer dicts.
        links: Raw list of link dicts.
        videos: Parsed list of :class:`Video` objects (empty for movies).
        behavior_hints: Raw ``behaviorHints`` dict.
        source_addon_id: ID of the addon that provided this full meta.
    """

    cast: list[str] = field(default_factory=list)
    director: list[str] = field(default_factory=list)
    writer: list[str] = field(default_factory=list)
    awards: str = ""
    website: str = ""
    trailers: list[dict[str, Any]] = field(default_factory=list)
    links: list[dict[str, Any]] = field(default_factory=list)
    videos: list[Video] = field(default_factory=list)
    behavior_hints: dict[str, Any] = field(default_factory=dict)
    source_addon_id: str = ""

    @classmethod
    def from_dict(cls, d: dict[str, Any], *, addon_id: str = "") -> "Meta":  # type: ignore[override]
        """Deserialise from a raw meta detail dict.

        Args:
            d: Raw dict from the ``meta`` key in a meta response.
            addon_id: ID of the addon that returned this object.

        Returns:
            A populated :class:`Meta` instance.
        """
        # Build base preview fields first via MetaPreview.from_dict
        preview = MetaPreview.from_dict(d, addon_id=addon_id)

        cast = list(d.get("cast", []) or [])
        # Some addons return cast as a single comma-separated string
        if len(cast) == 1 and isinstance(cast[0], str) and "," in cast[0]:
            cast = [s.strip() for s in cast[0].split(",")]

        director = d.get("director", []) or []
        if isinstance(director, str):
            director = [director]

        videos_raw = d.get("videos", []) or []

        obj = cls(
            # preview fields
            meta_id=preview.meta_id,
            type_=preview.type_,
            name=preview.name,
            poster=preview.poster,
            poster_shape=preview.poster_shape,
            background=preview.background,
            logo=preview.logo,
            description=preview.description,
            release_info=preview.release_info,
            imdb_rating=preview.imdb_rating,
            runtime=preview.runtime,
            genres=preview.genres,
            addon_id=addon_id,
            # extended fields
            cast=cast,
            director=list(director),
            writer=list(d.get("writer", []) or []),
            awards=str(d.get("awards", "") or ""),
            website=str(d.get("website", "") or ""),
            trailers=list(d.get("trailers", []) or []),
            links=list(d.get("links", []) or []),
            videos=[Video.from_dict(v) for v in videos_raw],
            behavior_hints=dict(d.get("behaviorHints", {}) or {}),
            source_addon_id=addon_id,
        )
        return obj

    def to_dict(self) -> dict[str, Any]:
        """Serialise back to the Stremio meta dict format."""
        d = super().to_dict()
        d.update(
            {
                "cast": self.cast,
                "director": self.director,
                "writer": self.writer,
                "awards": self.awards,
                "website": self.website,
                "trailers": self.trailers,
                "links": self.links,
                "videos": [v.to_dict() for v in self.videos],
                "behaviorHints": self.behavior_hints,
            }
        )
        return d

    def __repr__(self) -> str:
        n_videos = len(self.videos)
        return (
            f"<Meta id={self.meta_id!r} type={self.type_!r} "
            f"name={self.name!r} videos={n_videos}>"
        )
