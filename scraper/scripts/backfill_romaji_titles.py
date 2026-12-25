"""Append the MAL romaji title to ``series.titles`` for rows that lack it.

The romaji default title is what source sites catalog under, so without it
exact matching (ADR-016) fails at audit time. ``normalize()`` now persists it
for new rows; this backfills the stored ones.

Run from the scraper root:
    python scripts/backfill_romaji_titles.py                 # dry-run, no writes
    python scripts/backfill_romaji_titles.py --apply [--yes]

Both modes write ``scripts/output/romaji_backfill_plan.csv`` with series_id,
mal_id, title, romaji, action (add | already_present | fetch_failed). The
series rows are read paginated (db._paging.fetch_all, ADR-010), with one MAL
call per series, rate-limited with ``REQUEST_DELAY``. ``--apply`` only appends
the romaji to ``titles``; no other column or title is touched.

Scripts are excluded from the Docker image: run locally with production
credentials (cwd=scraper/).
"""
import argparse
import csv
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import storage  # noqa: E402
from config import REQUEST_DELAY  # noqa: E402
from db._paging import fetch_all  # noqa: E402
from fetcher import fetch_anime_by_id  # noqa: E402
from normalizer import with_romaji  # noqa: E402

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
_CSV_NAME = "romaji_backfill_plan.csv"
COLUMNS = ("series_id", "mal_id", "title", "romaji", "action")


def _fetch_series() -> list[dict]:
    client = storage.get_client()
    return fetch_all(
        lambda: client.table("series").select("id, mal_id, title, titles").order("id")
    )


def build_plan(series_rows: list[dict], fetch) -> list[dict]:
    """One plan row per series. ``fetch(mal_id)`` returns Jikan-shaped data.

    A series whose romaji cannot be obtained (no mal_id, fetch error, empty
    title) is reported as ``fetch_failed`` and skipped.
    """
    plan = []
    for s in series_rows:
        romaji, error = "", "no mal_id"
        if s.get("mal_id"):
            time.sleep(REQUEST_DELAY)
            try:
                romaji = fetch(s["mal_id"]).get("title") or ""
                error = "empty title"
            except Exception as exc:
                error = str(exc)
        if not romaji:
            action = "fetch_failed"
            print(f"  [fetch_failed] {s['id']} mal_id={s.get('mal_id')}: {error}")
        else:
            titles = s.get("titles") or []
            action = "add" if with_romaji(titles, romaji) != titles else "already_present"
        plan.append({
            "series_id": s["id"], "mal_id": s.get("mal_id"), "title": s.get("title"),
            "romaji": romaji, "action": action,
        })
    return plan


def _write_csv(rows: list[dict]) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, _CSV_NAME)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _confirm(count: int) -> bool:
    try:
        answer = input(f"Append the romaji title to {count} series? [y/N] ")
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")


def _apply_row(client, series_id: str, romaji: str) -> None:
    """Append ``romaji`` to the row's CURRENT titles.

    Re-read just before writing: building the plan takes minutes and an ingest
    may have changed ``titles`` meanwhile.
    """
    current = client.table("series").select("titles").eq("id", series_id).execute().data
    if not current:
        return
    titles = current[0].get("titles") or []
    updated = with_romaji(titles, romaji)
    if updated != titles:
        client.table("series").update({"titles": updated}).eq("id", series_id).execute()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Romaji title backfill (see module docstring).")
    parser.add_argument("--apply", action="store_true", help="write the planned titles")
    parser.add_argument("--yes", action="store_true", help="skip the interactive confirmation")
    args = parser.parse_args(argv)
    if args.yes and not args.apply:
        parser.error("--yes requires --apply")

    plan = build_plan(_fetch_series(), fetch_anime_by_id)
    todo = [r for r in plan if r["action"] == "add"]
    failed = sum(1 for r in plan if r["action"] == "fetch_failed")
    print(f"{len(plan)} series: {len(todo)} to add, {len(plan) - len(todo) - failed} "
          f"already present, {failed} fetch_failed")
    print(f"CSV written to {_write_csv(plan)}")

    if not args.apply:
        print("Dry-run: nothing written. Use --apply to write.")
        return 0
    if not todo or not (args.yes or _confirm(len(todo))):
        print("Nothing written.")
        return 0

    client = storage.get_client()
    errors = 0
    for row in todo:
        try:
            _apply_row(client, row["series_id"], row["romaji"])
        except Exception as exc:
            errors += 1
            print(f"  [error] {row['series_id']}: {exc}")
    print(f"{len(todo) - errors} series processed, {errors} failed")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
