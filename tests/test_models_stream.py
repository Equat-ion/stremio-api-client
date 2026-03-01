"""Tests for the Stream model."""

from __future__ import annotations

import pytest

from stremio_addon_client.models.stream import Stream


class TestStream:
    def test_torrent_stream(self, streams_data: dict) -> None:
        raw = streams_data["streams"][0]
        s = Stream.from_dict(raw, addon_id="com.torrentio", addon_name="Torrentio")
        assert s.is_torrent() is True
        assert s.is_http() is False
        assert s.is_youtube() is False
        assert s.is_external() is False
        assert s.is_p2p() is True
        assert s.stream_type == "torrent"
        assert s.file_idx == 0
        assert s.addon_id == "com.torrentio"
        assert s.addon_name == "Torrentio"

    def test_http_stream(self, streams_data: dict) -> None:
        raw = streams_data["streams"][1]
        s = Stream.from_dict(raw)
        assert s.is_http() is True
        assert s.is_torrent() is False
        assert s.is_youtube() is False
        assert s.is_external() is False
        assert s.is_p2p() is False
        assert s.stream_type == "http"
        assert s.url == "https://example.com/streams/tt0120338.mp4"

    def test_youtube_stream(self, streams_data: dict) -> None:
        raw = streams_data["streams"][2]
        s = Stream.from_dict(raw)
        assert s.is_youtube() is True
        assert s.is_http() is False
        assert s.stream_type == "youtube"
        assert s.yt_id == "kVy9Wyp-nWo"

    def test_external_stream(self, streams_data: dict) -> None:
        raw = streams_data["streams"][3]
        s = Stream.from_dict(raw)
        assert s.is_external() is True
        assert s.is_http() is False
        assert s.stream_type == "external"
        assert s.external_url == "magnet:?xt=urn:btih:abc123"

    def test_unknown_stream_type(self) -> None:
        s = Stream()
        assert s.stream_type == "unknown"
        assert s.is_http() is False
        assert s.is_torrent() is False
        assert s.is_youtube() is False
        assert s.is_external() is False

    def test_file_idx_default(self) -> None:
        s = Stream.from_dict({"infoHash": "abc123"})
        assert s.file_idx == -1

    def test_to_dict_torrent(self, streams_data: dict) -> None:
        raw = streams_data["streams"][0]
        s = Stream.from_dict(raw)
        d = s.to_dict()
        assert "infoHash" in d
        assert "fileIdx" in d
        assert "url" not in d

    def test_to_dict_http(self, streams_data: dict) -> None:
        raw = streams_data["streams"][1]
        s = Stream.from_dict(raw)
        d = s.to_dict()
        assert "url" in d
        assert "infoHash" not in d

    def test_to_dict_youtube(self, streams_data: dict) -> None:
        raw = streams_data["streams"][2]
        s = Stream.from_dict(raw)
        d = s.to_dict()
        assert "ytId" in d

    def test_to_dict_external(self, streams_data: dict) -> None:
        raw = streams_data["streams"][3]
        s = Stream.from_dict(raw)
        d = s.to_dict()
        assert "externalUrl" in d

    def test_subtitle_tracks(self) -> None:
        s = Stream.from_dict(
            {
                "url": "https://example.com/video.mp4",
                "subtitles": [{"url": "https://example.com/sub.srt", "lang": "en"}],
            }
        )
        tracks = s.subtitle_tracks
        assert len(tracks) == 1
        assert tracks[0]["lang"] == "en"

    def test_behavior_hints(self) -> None:
        s = Stream.from_dict(
            {
                "infoHash": "abc123",
                "behaviorHints": {"notWebReady": True, "bingeGroup": "group1"},
            }
        )
        assert s.behavior_hints["notWebReady"] is True
        assert s.behavior_hints["bingeGroup"] == "group1"
        assert s.is_p2p() is True

    def test_repr(self, streams_data: dict) -> None:
        s = Stream.from_dict(streams_data["streams"][0])
        assert "Stream" in repr(s)
        assert "torrent" in repr(s)

    def test_description_fallback_to_title(self) -> None:
        """Some legacy addons use 'title' instead of 'description'."""
        s = Stream.from_dict({"url": "https://x.com/v.mp4", "title": "My Stream"})
        assert s.description == "My Stream"

    def test_default_values(self) -> None:
        s = Stream()
        assert s.name == ""
        assert s.url == ""
        assert s.info_hash == ""
        assert s.file_idx == -1
        assert s.yt_id == ""
        assert s.external_url == ""
        assert s.subtitle_tracks == []
        assert s.behavior_hints == {}
