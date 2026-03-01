"""Tests for Meta, MetaPreview, and Video models."""

from __future__ import annotations

import pytest

from stremio_addon_client.models.meta import Meta, MetaPreview, Video


class TestVideo:
    def test_from_dict_basic(self) -> None:
        d = {
            "id": "tt0944947:1:1",
            "title": "Winter Is Coming",
            "season": 1,
            "episode": 1,
            "released": "2011-04-17T00:00:00.000Z",
            "thumbnail": "https://example.com/thumb.jpg",
            "overview": "Synopsis here.",
        }
        v = Video.from_dict(d)
        assert v.video_id == "tt0944947:1:1"
        assert v.title == "Winter Is Coming"
        assert v.season == 1
        assert v.episode == 1
        assert v.released == "2011-04-17T00:00:00.000Z"
        assert v.thumbnail == "https://example.com/thumb.jpg"
        assert v.overview == "Synopsis here."
        assert v.trailer_url == ""

    def test_from_dict_trailer_dict(self) -> None:
        d = {
            "id": "tt0944947:1:1",
            "trailers": [{"source": "abc123", "type": "Trailer"}],
        }
        v = Video.from_dict(d)
        assert v.trailer_url == "abc123"

    def test_from_dict_trailer_string(self) -> None:
        d = {"id": "tt0944947:1:1", "trailers": ["https://youtube.com/watch?v=abc"]}
        v = Video.from_dict(d)
        assert v.trailer_url == "https://youtube.com/watch?v=abc"

    def test_to_dict_roundtrip(self) -> None:
        d = {
            "id": "tt0944947:1:1",
            "title": "Winter Is Coming",
            "season": 1,
            "episode": 1,
            "released": "2011-04-17",
            "thumbnail": "",
            "overview": "Synopsis.",
        }
        v = Video.from_dict(d)
        result = v.to_dict()
        assert result["id"] == "tt0944947:1:1"
        assert result["season"] == 1
        assert result["episode"] == 1

    def test_repr(self) -> None:
        v = Video(video_id="tt0944947:1:1", season=1, episode=1, title="Winter Is Coming")
        assert "Video" in repr(v)
        assert "S01E01" in repr(v)

    def test_default_values(self) -> None:
        v = Video()
        assert v.video_id == ""
        assert v.season == 0
        assert v.episode == 0


class TestMetaPreview:
    def test_from_dict(self, catalog_data: dict) -> None:
        raw = catalog_data["metas"][0]
        m = MetaPreview.from_dict(raw, addon_id="com.linvo.cinemeta")
        assert m.meta_id == "tt0120338"
        assert m.type_ == "movie"
        assert m.name == "Titanic"
        assert m.imdb_rating == "7.9"
        assert m.addon_id == "com.linvo.cinemeta"
        assert "Drama" in m.genres

    def test_poster_shape_default(self) -> None:
        m = MetaPreview.from_dict({"id": "tt1", "type": "movie", "name": "X"})
        assert m.poster_shape == "poster"

    def test_to_dict_roundtrip(self, catalog_data: dict) -> None:
        raw = catalog_data["metas"][0]
        m = MetaPreview.from_dict(raw)
        d = m.to_dict()
        assert d["id"] == "tt0120338"
        assert d["type"] == "movie"
        assert d["name"] == "Titanic"
        assert "Drama" in d["genres"]

    def test_repr(self, catalog_data: dict) -> None:
        raw = catalog_data["metas"][0]
        m = MetaPreview.from_dict(raw)
        assert "MetaPreview" in repr(m)
        assert "tt0120338" in repr(m)

    def test_missing_optional_fields(self) -> None:
        m = MetaPreview.from_dict({"id": "tt1", "type": "movie", "name": "Test"})
        assert m.poster == ""
        assert m.background == ""
        assert m.description == ""
        assert m.runtime == ""
        assert m.genres == []


class TestMeta:
    def test_from_dict_movie(self, meta_movie_data: dict) -> None:
        raw = meta_movie_data["meta"]
        m = Meta.from_dict(raw, addon_id="com.linvo.cinemeta")
        assert m.meta_id == "tt0120338"
        assert m.name == "Titanic"
        assert "Leonardo DiCaprio" in m.cast
        assert m.director == ["James Cameron"]
        assert m.awards.startswith("Won 11")
        assert m.website == "https://www.imdb.com/title/tt0120338/"
        assert len(m.trailers) == 1
        assert m.videos == []

    def test_from_dict_series(self, meta_series_data: dict) -> None:
        raw = meta_series_data["meta"]
        m = Meta.from_dict(raw)
        assert m.meta_id == "tt0944947"
        assert len(m.videos) == 2
        ep1, ep2 = m.videos
        assert ep1.season == 1
        assert ep1.episode == 1
        assert ep1.title == "Winter Is Coming"
        assert ep2.episode == 2

    def test_cast_comma_separated(self) -> None:
        d = {
            "id": "tt1",
            "type": "movie",
            "name": "Test",
            "cast": ["Alice, Bob, Charlie"],
        }
        m = Meta.from_dict(d)
        assert "Alice" in m.cast
        assert "Bob" in m.cast
        assert "Charlie" in m.cast

    def test_director_as_string(self) -> None:
        d = {
            "id": "tt1",
            "type": "movie",
            "name": "Test",
            "director": "James Cameron",
        }
        m = Meta.from_dict(d)
        assert m.director == ["James Cameron"]

    def test_to_dict_roundtrip(self, meta_movie_data: dict) -> None:
        raw = meta_movie_data["meta"]
        m = Meta.from_dict(raw)
        d = m.to_dict()
        assert d["id"] == "tt0120338"
        assert "Leonardo DiCaprio" in d["cast"]
        assert d["director"] == ["James Cameron"]

    def test_repr(self, meta_movie_data: dict) -> None:
        m = Meta.from_dict(meta_movie_data["meta"])
        r = repr(m)
        assert "Meta" in r
        assert "tt0120338" in r

    def test_repr_series(self, meta_series_data: dict) -> None:
        m = Meta.from_dict(meta_series_data["meta"])
        r = repr(m)
        assert "videos=2" in r
