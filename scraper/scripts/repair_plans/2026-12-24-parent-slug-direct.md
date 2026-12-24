# 2026-12-24 parent-slug repair: cases applied directly (T-019)

Found by `scripts/audit_source_slugs.py` on production (2026-12-24). These four
cases cannot go through `repair_shared_slug.py`:

- the tool requires the page owner to hold the page as `principal_slug`; the
  three jkanime pages below have no legitimate holder (only the wrong series
  uses them);
- for Grand Blue S2 the tool would delete the series' 12 episodes, which are
  its own and stream correctly from its jkanime page.

No user references (watch_progress, user_continue_watching) pointed to any
affected episode at the time of the repair. Approach approved by the user on
2026-12-24.

| series_id | change | episodes |
|---|---|---|
| grand-blue-season-2 | principal_slug `grand-blue` -> `grand-blue-season-2` (https://animeav1.com/media/grand-blue-season-2, passes exact title + type/year/episodes); fallback_slug `grand-blue-season-2` unchanged | kept (1..12) |
| mal-25313 (Gintama: Jump Festa 2014 Special) | fallback_slug `gintama` -> null (no own jkanime page) | episode 1 (episode 1 of the gintama page) deleted |
| mal-58592 (Slime S3: Diablo's Journal) | fallback_slug `tensei-shitara-slime-datta-ken-2nd-season-part-2` -> null (no own jkanime page) | episode 1 deleted |
| mal-60447 (Monochrome (2024), music) | fallback_slug `miss-monochrome` -> null (no own jkanime page) | episode 1 deleted |

Each update was guarded by the expected current value (no-op if it changed).
