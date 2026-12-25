"""Tests for scripts/backfill_romaji_titles.py (dry-run default, append-only)."""
import csv
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import backfill_romaji_titles as backfill  # noqa: E402


class _Query:
    def __init__(self, client):
        self.client, self.payload, self.sid, self.bounds = client, None, None, None

    def select(self, *_):
        return self

    def order(self, *_):
        return self

    def range(self, start, end):
        self.bounds = (start, end)
        return self

    def eq(self, column, value):
        assert column == "id"
        self.sid = value
        return self

    def update(self, payload):
        self.payload = payload
        return self

    def execute(self):
        rows = self.client.rows
        if self.sid is not None:
            rows = [r for r in rows if r["id"] == self.sid]
        if self.payload is not None:
            self.client.writes.append((self.sid, self.payload))
            for row in rows:
                row.update(self.payload)
        if self.bounds:
            rows = rows[self.bounds[0]:self.bounds[1] + 1]
        return type("R", (), {"data": [dict(r) for r in rows]})()


class _Client:
    def __init__(self, rows):
        self.rows, self.writes = rows, []

    def table(self, name):
        assert name == "series"
        return _Query(self)


def _s(sid, mal_id, titles):
    return {"id": sid, "mal_id": mal_id, "title": sid.title(), "titles": titles}


_ROMAJI = {1: "Shingeki no Kyojin", 2: "Naruto"}


def _fetch(mal_id):
    if mal_id not in _ROMAJI:
        raise ValueError("Anime not found")
    return {"title": _ROMAJI[mal_id]}


class TestBuildPlan:
    def test_actions(self):
        series = [
            _s("aot", 1, ["Attack on Titan"]),
            _s("naruto", 2, ["NARUTO!"]),
            _s("broken", 3, ["x"]),
            _s("no-mal", None, ["y"]),
            _s("null-titles", 1, None),
        ]
        plan = backfill.build_plan(series, _fetch)

        assert [(r["series_id"], r["romaji"], r["action"]) for r in plan] == [
            ("aot", "Shingeki no Kyojin", "add"),
            ("naruto", "Naruto", "already_present"),
            ("broken", "", "fetch_failed"),
            ("no-mal", "", "fetch_failed"),
            ("null-titles", "Shingeki no Kyojin", "add"),
        ]

    def test_empty_romaji_is_fetch_failed(self):
        plan = backfill.build_plan([_s("a", 1, [])], lambda mal_id: {"title": None})
        assert plan[0]["action"] == "fetch_failed"


@pytest.fixture
def env(tmp_path, monkeypatch):
    client = _Client([
        _s("aot", 1, ["Attack on Titan"]),
        _s("broken", 3, ["x"]),
        _s("naruto", 2, ["Naruto"]),
    ])
    monkeypatch.setattr(backfill.storage, "get_client", lambda: client)
    monkeypatch.setattr(backfill, "fetch_anime_by_id", _fetch)
    monkeypatch.setattr(backfill.time, "sleep", lambda s: None)
    monkeypatch.setattr(backfill, "OUTPUT_DIR", str(tmp_path))
    return client, tmp_path


class TestMain:
    def test_dry_run_writes_csv_and_nothing_else(self, env):
        client, out = env

        assert backfill.main([]) == 0

        assert client.writes == []
        with open(out / "romaji_backfill_plan.csv", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            assert tuple(reader.fieldnames) == backfill.COLUMNS
            assert [(r["series_id"], r["action"]) for r in reader] == [
                ("aot", "add"), ("broken", "fetch_failed"), ("naruto", "already_present")]

    def test_apply_yes_appends_only_titles(self, env):
        client, _ = env

        assert backfill.main(["--apply", "--yes"]) == 0

        assert client.writes == [("aot", {"titles": ["Attack on Titan", "Shingeki no Kyojin"]})]

    @pytest.mark.parametrize("answer", ["", "n"])
    def test_apply_declined_writes_nothing(self, env, monkeypatch, answer):
        client, _ = env
        monkeypatch.setattr("builtins.input", lambda prompt: answer)

        backfill.main(["--apply"])

        assert client.writes == []

    def test_apply_appends_to_the_current_titles(self, env, monkeypatch):
        """Titles changed while the plan was being built are not overwritten."""
        client, _ = env

        def confirm(prompt):
            client.rows[0]["titles"] = ["Attack on Titan", "AoT"]
            return "y"

        monkeypatch.setattr("builtins.input", confirm)

        backfill.main(["--apply"])

        assert client.rows[0]["titles"] == ["Attack on Titan", "AoT", "Shingeki no Kyojin"]

    def test_failed_update_is_reported_in_the_exit_code(self, env, monkeypatch):
        def boom(*_):
            raise RuntimeError("db down")

        monkeypatch.setattr(backfill, "_apply_row", boom)

        assert backfill.main(["--apply", "--yes"]) == 1

    def test_yes_requires_apply(self, env):
        with pytest.raises(SystemExit):
            backfill.main(["--yes"])
