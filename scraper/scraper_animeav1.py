"""AnimeAV1 scraper module.

Mirrors the structure of scraper_jkanime.py.
All page requests use cloudscraper to bypass Cloudflare.
Zilla player requests always include the required Referer/Origin headers.
"""

import logging
import re
from typing import Literal
import cloudscraper
from bs4 import BeautifulSoup
from config import CLOUDSCRAPER_BROWSER
from fetcher import _extract_base_title
from domain.source_match import SUGGESTION_MIN_SCORE, PageGone, split_candidates

logger = logging.getLogger(__name__)

_scraper = cloudscraper.create_scraper(browser=CLOUDSCRAPER_BROWSER)

ANIMEAV1_BASE = "https://animeav1.com"
_ZILLA_HEADERS = {
    "Referer": "https://animeav1.com/",
    "Origin": "https://animeav1.com",
}

# Regex to extract the Zilla hash from the /play/{hash} embed src.
_ZILLA_HASH_RE = re.compile(
    r'src="https://player\.zilla-networks\.com/play/([a-f0-9]+)"'
)


def _get_html(url: str, **kwargs):
    """GET an AnimeAV1 HTML page, always decoded as UTF-8.

    The site sends ``text/html`` with no charset, so requests would fall back to
    ISO-8859-1 and mangle every non-ASCII title and type label.
    """
    resp = _scraper.get(url, timeout=20, **kwargs)
    resp.encoding = "utf-8"
    return resp


def search_animeav1(query: str) -> list[dict]:
    """Search the AnimeAV1 catalog and return matching series.

    GET https://animeav1.com/catalogo?search={query}
    Parses <article> cards and extracts slug, title, and thumbnail_url.

    Returns:
        list of { title, slug, animeav1_url, thumbnail_url }
        Empty list on any error or no results.
    """
    try:
        resp = _get_html(f"{ANIMEAV1_BASE}/catalogo", params={"search": query})
        resp.raise_for_status()
    except Exception:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    results = []

    for article in soup.find_all("article"):
        # Slug from href="/media/{slug}"
        link = article.find("a", href=re.compile(r"^/media/[^/]+$"))
        if not link:
            continue
        href = link.get("href", "")
        slug = href.split("/media/")[-1].strip("/")
        if not slug:
            continue

        title_tag = article.find(["h2", "h3", "h4"])
        title = title_tag.get_text(strip=True) if title_tag else slug

        img = article.find("img")
        thumbnail_url = img.get("src") if img else None

        results.append({
            "title": title,
            "slug": slug,
            "animeav1_url": f"{ANIMEAV1_BASE}/media/{slug}",
            "thumbnail_url": thumbnail_url,
        })

    return results


# Minimum score (see _score_animeav1_item) required for select_best_animeav1_match
# to accept a candidate. Below this, none of the titles compared meaningfully
# line up, so guessing results[0] anyway is more likely to steal a slug that
# belongs to a different season than to find the right one.
_MIN_ANIMEAV1_SCORE = 12


def _score_animeav1_item(item: dict, title: str, base: str) -> int:
    """Score an AnimeAV1 search result by how closely its own title matches ours.

    Exact-title equality is weighted far above mere substring containment:
    for multi-season franchises almost every result contains the base title
    as a substring (e.g. "Gintama Season 5" vs "Gintama"), so containment
    alone can't tell seasons apart — only how closely the season-specific
    wording lines up can.
    """
    candidate = (item.get("title") or "").strip().lower()
    if not candidate:
        return 0
    orig_lower = title.strip().lower()
    base_lower = base.strip().lower()

    if candidate == orig_lower:
        return 30
    if candidate == base_lower:
        return 20
    if orig_lower in candidate or candidate in orig_lower:
        return 12
    if base_lower in candidate or candidate in base_lower:
        return 6
    return 0


def _all_titles(title: str, alt_titles: list[str] | None) -> list[str]:
    return [title, *(alt_titles or [])]


def _candidate_score(item: dict, title: str, alt_titles: list[str] | None) -> int:
    """Best _score_animeav1_item of ``item`` against the title and every alt."""
    scores = [
        _score_animeav1_item(item, t, _extract_base_title(t))
        for t in _all_titles(title, alt_titles) if t
    ]
    return max(scores, default=0)


def select_best_animeav1_match(
    results: list[dict], title: str, alt_titles: list[str] | None = None
) -> dict | None:
    """Pick the AnimeAV1 search result whose title EXACTLY equals ours.

    Exact means equal after ``domain.source_match.normalize_title`` to the
    title or any alt title (ADR-016). Containment / base-title matches are
    never returned here: they used to be auto-assigned and stole parent-season
    pages for recaps and specials (Owarimonogatari Second Season Recaps got
    "Owarimonogatari"). Use ``select_animeav1_candidates`` for those.
    """
    exacts, _ = select_animeav1_candidates(results, title, alt_titles)
    return exacts[0] if exacts else None


def select_animeav1_candidates(
    results: list[dict], title: str, alt_titles: list[str] | None = None
) -> tuple[list[dict], dict | None]:
    """Return ``(exacts, best_non_exact)`` for the search results.

    ``best_non_exact`` is the highest-scoring non-exact result whose score is
    at least SUGGESTION_MIN_SCORE, with a ``score`` key; it may only ever be
    stored as a pending suggestion, never auto-assigned.
    """
    return split_candidates(
        results,
        _all_titles(title, alt_titles),
        lambda item: _candidate_score(item, title, alt_titles),
        SUGGESTION_MIN_SCORE,
    )


def find_animeav1_candidates(
    title: str, alt_titles: list[str] | None = None
) -> tuple[list[dict], dict | None]:
    """Search AnimeAV1 by title, then each alt title; return ``(exacts, best_non_exact)``.

    AnimeAV1's catalog search does literal matching against titles it hosts
    (typically romaji/Japanese), so querying with only our Jikan title (often
    English) can come back empty even when the series exists there under a
    different title (confirmed live for DanMachi). Mirrors search_kitsu_anime's
    retry strategy: stop at the first query that yields an exact match,
    otherwise keep the best non-exact candidate seen across all queries.
    Results are always judged against the *original* title/alt_titles.
    """
    best: dict | None = None
    queries = [title, *[a for a in (alt_titles or []) if a and a != title]]
    for query in queries:
        exacts, cand = select_animeav1_candidates(search_animeav1(query), title, alt_titles)
        if exacts:
            return exacts, None
        if cand and (best is None or cand["score"] > best["score"]):
            best = cand
    return [], best


def find_best_animeav1_match(title: str, alt_titles: list[str] | None = None) -> dict | None:
    """Search AnimeAV1 and return only an EXACT title match (or None)."""
    exacts, _ = find_animeav1_candidates(title, alt_titles)
    return exacts[0] if exacts else None


_TYPE_LABELS_YEAR_RE = re.compile(r"^\d{4}$")


# The page's JS data carries the full list as ``episodes:[{id:8849,number:1},...]``
# (unquoted keys, so not JSON). The lookbehind skips keys merely ending in it.
_EMBEDDED_EPISODES_RE = re.compile(r"(?<!\w)episodes:\[(\{[^\[\]]*\})\]")
_EMBEDDED_NUMBER_RE = re.compile(r"(?<!\w)number:(\d+)(?![\d.])")
_EPISODES_TOTAL_RE = re.compile(r"(?<!\w)episodesCount:(\d+)")


def _extract_embedded_episode_numbers(html: str, slug: str) -> list[int]:
    """Sorted unique episode numbers from the embedded list, or [] if unusable."""
    m = _EMBEDDED_EPISODES_RE.search(html)
    if not m:
        return []
    numbers = sorted({int(n) for n in _EMBEDDED_NUMBER_RE.findall(m.group(1))})
    total = _EPISODES_TOTAL_RE.search(html)
    if numbers and total and int(total.group(1)) != len(numbers):
        logger.warning(
            "scraper_animeav1: slug=%r declares episodesCount=%s but lists %d episodes",
            slug, total.group(1), len(numbers),
        )
    return numbers


def _parse_animeav1_page(html: str, slug: str) -> dict:
    """Parse a /media/{slug} page into title, type, year and episodes.

    Header markup (verified against the live site): ``<h1>`` title followed by
    ``<div><span>TV Anime</span> <span>•</span> <span>2019</span> <span>•</span>
    <span>Temporada Primavera</span> ...</div>``. The first span is the type
    ("TV Anime", "Película", "OVA", "Especial", ...), the first 4-digit span the
    start year. Missing pieces are None ("unknown").
    """
    soup = BeautifulSoup(html, "html.parser")

    page_title = media_type = year = None
    h1 = soup.find("h1")
    if h1:
        page_title = h1.get_text(strip=True) or None
        header = h1.find_next("div", class_="flex-wrap")
        # The h1 sits in its own wrapper; the info row is the next flex-wrap div.
        spans = [
            sp.get_text(strip=True)
            for sp in (header.find_all("span", recursive=False) if header else [])
        ]
        spans = [t for t in spans if t and t != "\u2022"]
        if spans and not _TYPE_LABELS_YEAR_RE.match(spans[0]):
            media_type = spans[0]
        year = next((int(t) for t in spans if _TYPE_LABELS_YEAR_RE.match(t)), None)

    # Extract numeric anime_id for CDN thumbnail URLs.
    # Priority: data-id attr -> JS "anime_id" -> CDN URL already present in page.
    numeric_id = None
    data_id_tag = soup.find(attrs={"data-id": True})
    if data_id_tag:
        numeric_id = str(data_id_tag.get("data-id"))
    if not numeric_id:
        for script in soup.find_all("script"):
            text = script.string or ""
            m = re.search(r'"anime_id"\s*:\s*(\d+)', text)
            if m:
                numeric_id = m.group(1)
                break
    if not numeric_id:
        # Last resort: pick numeric_id from any CDN screenshot URL already in the HTML
        cdn_m = re.search(r'cdn\.animeav1\.com/screenshots/(\d+)/', html)
        if cdn_m:
            numeric_id = cdn_m.group(1)

    # Anchor cards only cover the first 50 episodes, but carry real thumbnails.
    ep_pattern = re.compile(rf"^/media/{re.escape(slug)}/(\d+)$")
    card_thumbnails: dict[int, str | None] = {}
    for link in soup.find_all("a", href=ep_pattern):
        href = link.get("href", "")
        m = ep_pattern.match(href)
        if not m:
            continue
        ep_num = int(m.group(1))
        if ep_num in card_thumbnails:
            continue

        # Prefer an actual img in the card; handle lazy-loaded src attributes.
        src = None
        img = link.find("img")
        if img:
            src = img.get("src") or img.get("data-src") or img.get("data-lazy-src") or img.get("data-original") or None
        card_thumbnails[ep_num] = src

    numbers = _extract_embedded_episode_numbers(html, slug) or sorted(card_thumbnails)

    episodes = []
    for ep_num in numbers:
        thumbnail_url = card_thumbnails.get(ep_num)
        if not thumbnail_url and numeric_id:
            thumbnail_url = (
                f"https://cdn.animeav1.com/screenshots/{numeric_id}/{ep_num}.jpg"
            )
        episodes.append({
            "episode_number": ep_num,
            "thumbnail_url": thumbnail_url,
        })

    return {
        "title": page_title,
        "media_type": media_type,
        "year": year,
        "episode_count": len(episodes) or None,
        "episodes": episodes,
    }


def fetch_animeav1_page(slug: str, raise_if_gone: bool = False) -> dict | None:
    """GET /media/{slug} once and return ``{title, media_type, year,
    episode_count, episodes}``, or None on any HTTP error.

    Used both to validate a candidate (ADR-016) and to build its episodes, so
    callers can reuse ``episodes`` instead of fetching the page twice.
    With ``raise_if_gone`` a 404 raises ``PageGone`` instead (used by the audit).
    """
    try:
        resp = _get_html(f"{ANIMEAV1_BASE}/media/{slug}", headers=_ZILLA_HEADERS)
        if raise_if_gone and resp.status_code == 404:
            raise PageGone(slug)
        resp.raise_for_status()
    except PageGone:
        raise
    except Exception as exc:
        logger.warning("scraper_animeav1: HTTP error for slug=%r: %s", slug, exc)
        return None
    return _parse_animeav1_page(resp.text, slug)


def scrape_animeav1_episodes(slug: str) -> list[dict]:
    """Fetch the episode list for a series from AnimeAV1.

    GET https://animeav1.com/media/{slug}
    Returns episode_number + thumbnail_url.
    Episode numbers come from the embedded JS list, or from the
    href="/media/{slug}/{N}" cards when the page has none.
    Thumbnail is the card image, else the CDN pattern; nullable.

    Returns:
        list of { episode_number: int, thumbnail_url: str | None }
        Empty list on any error or unknown slug.
    """
    page = fetch_animeav1_page(slug)
    if page is None:
        return []
    if not page["episodes"]:
        logger.warning("scraper_animeav1: page loaded but 0 episodes found for slug=%r", slug)
    return page["episodes"]


def _extract_hash_from_embeds(html: str, audio_type: Literal["sub", "dub"]) -> str | None:
    """Extract the Zilla HLS hash from the page's embedded JS audio map.

    AnimeAV1 renders a JS object: embeds:{DUB:[{server:"HLS",url:"https://player.zilla-networks.com/play/{hash}"},...],...}
    This works regardless of which audio type is currently active in the iframe.
    Only the HLS server uses a zilla-networks.com URL, so the first match per
    section is always the right one.
    """
    tag = "SUB" if audio_type == "sub" else "DUB"
    m = re.search(rf'(?<!\w){tag}:\[', html)
    if not m:
        return None
    window = html[m.end():m.end() + 2000]
    zilla = re.search(r'zilla-networks\.com/play/([a-f0-9]+)', window)
    return zilla.group(1) if zilla else None


def _detect_active_audio(soup: BeautifulSoup) -> str | None:
    """Return the audio type whose row contains the active (bg-main) button.

    AnimeAV1 marks the currently loaded source with a button styled bg-main.
    The Zilla player hash embedded in the page corresponds to that source.
    Returns None when neither row has an active button (indeterminate).
    """
    for audio, cls in [("sub", "ic-sub"), ("dub", "ic-dub")]:
        span = soup.find("span", class_=lambda c: c and cls in c.split())
        if not span:
            continue
        row = span.find_parent("div")
        if row and row.find("button", class_=lambda c: c and "bg-main" in c.split()):
            return audio
    return None


def scrape_animeav1_hash(
    serie_slug: str,
    episode_number: int,
    audio_type: Literal["sub", "dub"] = "sub",
) -> str | None:
    """Fetch an AnimeAV1 episode page and extract the Zilla player hash.

    GET https://animeav1.com/media/{serie_slug}/{episode_number}
    Sends Referer: https://animeav1.com/ as required by the Zilla player.

    Zilla hashes are not embedded inside the row divs — they sit elsewhere in
    the page HTML (typically a single iframe for the currently active source).
    _detect_active_audio() reads the bg-main button to identify which audio
    row is active, ensuring the page-level hash is only used when it matches
    the requested audio_type.

    When audio_type="sub":
        Tries the ic-sub row first. Falls back to the page hash only when SUB
        is the active source (or when the active source cannot be determined).

    When audio_type="dub":
        Tries the ic-dub row first. Falls back to the page hash only when DUB
        is the active source. Returns None if the ic-dub row is absent or if
        SUB is the active source — avoids returning a SUB hash for DUB.

    Returns:
        The hex hash string (e.g. "a1b2c3d4...") or None if not found.
    """
    url = f"{ANIMEAV1_BASE}/media/{serie_slug}/{episode_number}"
    try:
        resp = _get_html(url, headers=_ZILLA_HEADERS)
        resp.raise_for_status()
    except Exception:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")

    # Primary: extract hash from the page's JS embeds map (independent of active source).
    embeds_hash = _extract_hash_from_embeds(resp.text, audio_type)
    if embeds_hash:
        return embeds_hash

    if audio_type == "dub":
        dub_span = soup.find("span", class_=lambda c: c and "ic-dub" in c.split())
        if not dub_span:
            return None
        dub_row = dub_span.find_parent("div")
        if not dub_row:
            return None
        m = re.search(r"zilla-networks\.com/play/([a-f0-9]+)", str(dub_row))
        if m:
            return m.group(1)
        # Hash not in the row div — use the page hash only when DUB is active.
        if _detect_active_audio(soup) == "dub":
            m = _ZILLA_HASH_RE.search(resp.text)
            return m.group(1) if m else None
        return None

    # audio_type == "sub"
    sub_span = soup.find("span", class_=lambda c: c and "ic-sub" in c.split())
    if sub_span:
        sub_row = sub_span.find_parent("div")
        if sub_row:
            m = re.search(r"zilla-networks\.com/play/([a-f0-9]+)", str(sub_row))
            if m:
                return m.group(1)

    # Page-level fallback — only when the active source is SUB (or indeterminate).
    # Avoids returning a DUB hash as SUB when the DUB row loads first.
    if _detect_active_audio(soup) != "dub":
        m = _ZILLA_HASH_RE.search(resp.text)
        return m.group(1) if m else None
    return None


def animeav1_has_dub(serie_slug: str, episode_number: int = 1) -> bool:
    """Check whether an AnimeAV1 series has a DUB audio track available.

    Fetches the episode page for episode_number (default 1) and returns True
    if a span.ic-dub element is present. Used during ingest to set
    series.audio_formats = ["sub","dub"] when applicable.

    Returns False on any network or parse error — never raises.
    """
    url = f"{ANIMEAV1_BASE}/media/{serie_slug}/{episode_number}"
    try:
        resp = _get_html(url, headers=_ZILLA_HEADERS)
        resp.raise_for_status()
    except Exception:
        return False

    soup = BeautifulSoup(resp.text, "html.parser")
    return bool(soup.find("span", class_=lambda c: c and "ic-dub" in c.split()))


def get_zilla_m3u8_url(hash_id: str) -> str:
    """Construct the Zilla m3u8 URL for a given hash.

    No network request is made — this is a pure URL builder.

    Args:
        hash_id: The hex hash extracted from the Zilla /play/{hash} embed.

    Returns:
        The full Zilla m3u8 URL string.
    """
    return f"https://player.zilla-networks.com/m3u8/{hash_id}"
