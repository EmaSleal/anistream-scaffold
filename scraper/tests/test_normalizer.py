"""normalize(): the romaji default title is persisted in ``titles``."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fetcher import _mal_node_to_jikan  # noqa: E402
from normalizer import normalize  # noqa: E402


def _mal(title, **alt):
    return _mal_node_to_jikan({"id": 16498, "title": title, "alternative_titles": alt})


def _jikan(title, titles):
    return {"mal_id": 16498, "title": title, "title_english": "Attack on Titan",
            "titles": [{"type": "x", "title": t} for t in titles]}


class TestRomajiTitle:
    def test_mal_shape_appends_romaji(self):
        raw = _mal("Shingeki no Kyojin", en="Attack on Titan", ja="進撃の巨人", synonyms=["AoT"])
        assert normalize(raw)["titles"] == ["Attack on Titan", "進撃の巨人", "AoT", "Shingeki no Kyojin"]

    def test_jikan_shape_appends_missing_romaji(self):
        raw = _jikan("Shingeki no Kyojin", ["Attack on Titan"])
        assert normalize(raw)["titles"] == ["Attack on Titan", "Shingeki no Kyojin"]

    @pytest.mark.parametrize("existing", ["Shingeki no Kyojin", "SHINGEKI NO KYOJIN!"])
    def test_no_duplicate_after_normalization(self, existing):
        raw = _jikan("Shingeki no Kyojin", [existing, "AoT"])
        assert normalize(raw)["titles"] == [existing, "AoT"]

    @pytest.mark.parametrize("title", [None, ""])
    def test_empty_romaji_is_not_added(self, title):
        raw = _jikan(title, ["Attack on Titan"])
        assert normalize(raw)["titles"] == ["Attack on Titan"]
