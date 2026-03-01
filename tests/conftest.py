"""Shared pytest fixtures for stremio-addon-client tests."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture()
def manifest_data() -> dict:
    return load_fixture("manifest.json")


@pytest.fixture()
def catalog_data() -> dict:
    return load_fixture("catalog.json")


@pytest.fixture()
def meta_movie_data() -> dict:
    return load_fixture("meta_movie.json")


@pytest.fixture()
def meta_series_data() -> dict:
    return load_fixture("meta_series.json")


@pytest.fixture()
def streams_data() -> dict:
    return load_fixture("streams.json")


@pytest.fixture()
def manifest_url() -> str:
    return "https://v3-cinemeta.strem.io/manifest.json"


@pytest.fixture()
def base_url() -> str:
    return "https://v3-cinemeta.strem.io"
