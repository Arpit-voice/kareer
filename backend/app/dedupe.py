"""Collapse postings that are the same job listed more than once.

Job boards often carry one role as several requisitions: Stripe lists "Integration Engineer, Metronome"
and "Integration Engineer (Metronome)", both Remote, with descriptions that differ in one line. Each has
its own board ID and URL, so ingestion rightly stores both. They only become a problem when both are shown
to one person, so duplicates are collapsed when results are built, not when they are stored.

Two postings are the same job when any of these hold:
- same database ID, or same (source, external_id)
- same canonical URL
- same normalised company, title and location, no conflicting department, no conflicting location stated in
  the description, and near-identical descriptions

The last rule is deliberately strict. Same title at another location, or the same title with a different
description (another team), stays separate. Some boards put only "Hybrid" or "Remote" in the location field
and name the city in the text ("Available locations: Lisbon, Portugal", or a bullet like "- Atlanta, Georgia").
Such postings are otherwise word-for-word identical, so two more checks keep them apart: stated locations
must agree, and the lines that differ must not include a short line that could be a place name.
"""

import re
from collections.abc import Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SHINGLE = 5          # words per shingle when comparing descriptions
SIMILAR = 0.9        # Jaccard over shingles. Same-role requisitions in the live data score 0.97+; postings
                     # that are only reworded for another team or city mostly score below 0.9.

_TYPOGRAPHY = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "\xa0": " "})
_LEGAL_SUFFIX = re.compile(r"\b(inc|llc|ltd|limited|corp|corporation|co|gmbh|plc)$")
_TRACKING_PARAM = re.compile(r"^(utm_.*|gh_src|lever-.*|source|src|ref|referrer)$", re.I)
_STATED_LOCATION = re.compile(r"^\W*(?:available\s+)?(?:office\s+)?locations?\s*:\s*(.+)$", re.I | re.M)
# A location field like these does not say where the job is, so the description has to.
PLACE_LINE_WORDS = 4  # a differing line this short ("Guadalajara, Mexico", "- Michigan") may be a place
_VAGUE_LOCATION = {"", "hybrid", "remote", "n a", "na", "anywhere", "global", "worldwide", "multiple locations",
                   "various", "flexible", "distributed", "remote hybrid", "in office"}


def _words(s: str | None) -> list[str]:
    return re.findall(r"[a-z0-9+#]+", (s or "").lower().translate(_TYPOGRAPHY))


def normalize_company(company: str | None) -> str:
    return _LEGAL_SUFFIX.sub("", " ".join(_words(company))).strip()


def normalize_title(title: str | None) -> str:
    """Punctuation-blind, so "Engineer (Metronome)" equals "Engineer, Metronome". Words are kept as they are,
    so "Engineer II", "Senior Engineer" and "Engineer (Hunter)" all stay different."""
    return " ".join(_words(title))


def normalize_location(location: str | None) -> str:
    """Order-blind over the places listed: "Toronto, Vancouver" equals "Vancouver; Toronto"."""
    parts = re.split(r"[,;/|]| or ", (location or "").lower().translate(_TYPOGRAPHY))
    return " | ".join(sorted({" ".join(_words(p)) for p in parts} - {""}))


def canonical_url(url: str | None) -> str:
    """Scheme, www, fragment, trailing slash and tracking parameters dropped; the rest sorted.
    Parameters that identify the job, like Greenhouse's gh_jid, are kept."""
    if not url or not url.strip():
        return ""
    parts = urlsplit(url.strip())
    query = sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not _TRACKING_PARAM.match(k))
    return urlunsplit(("", parts.netloc.lower().removeprefix("www."), parts.path.rstrip("/"), urlencode(query), ""))


def stated_locations(description: str | None) -> frozenset[str]:
    """Places named in "Location: ..." or "Available locations: ..." lines of the description."""
    found = set()
    for m in _STATED_LOCATION.finditer((description or "").translate(_TYPOGRAPHY)):
        place = normalize_location(re.split(r"\.\s", m.group(1), maxsplit=1)[0])  # drop trailing sentences
        if place:
            found.add(place)
    return frozenset(found)


def _lines(text: str | None) -> set[str]:
    return {" ".join(_words(line)) for line in (text or "").splitlines()} - {""}


def differ_by_short_line(a: str | None, b: str | None) -> bool:
    """True if a line found in only one description is short and has no digits: a city or territory bullet,
    a different team name. Long lines ("5+ years of experience ...") are the edits that same-job copies have."""
    return any(len(line.split()) <= PLACE_LINE_WORDS and not re.search(r"\d", line) for line in _lines(a) ^ _lines(b))


def _shingles(text: str | None) -> frozenset[str]:
    w = _words(text)
    if len(w) <= SHINGLE:
        return frozenset([" ".join(w)]) if w else frozenset()
    return frozenset(" ".join(w[i:i + SHINGLE]) for i in range(len(w) - SHINGLE + 1))


def description_similarity(a: str | None, b: str | None) -> float:
    sa, sb = _shingles(a), _shingles(b)
    if not sa and not sb:
        return 1.0
    return len(sa & sb) / len(sa | sb)


def listing_key(job: dict) -> tuple[str, str, str]:
    return normalize_company(job.get("company")), normalize_title(job.get("title")), normalize_location(job.get("location"))


def same_job(a: dict, b: dict) -> bool:
    if a.get("id") is not None and a.get("id") == b.get("id"):
        return True
    if a.get("external_id") and (a.get("source"), a.get("external_id")) == (b.get("source"), b.get("external_id")):
        return True
    url_a = canonical_url(a.get("url"))
    if url_a and url_a == canonical_url(b.get("url")) and normalize_title(a.get("title")) == normalize_title(b.get("title")):
        return True
    if listing_key(a) != listing_key(b):
        return False
    dept_a, dept_b = normalize_title(a.get("department")), normalize_title(b.get("department"))
    if dept_a and dept_b and dept_a != dept_b:
        return False
    stated_a, stated_b = stated_locations(a.get("description")), stated_locations(b.get("description"))
    # Both name a place and they differ, or the field is vague and only one of them names a place.
    if stated_a != stated_b and ((stated_a and stated_b) or normalize_location(a.get("location")) in _VAGUE_LOCATION):
        return False
    if differ_by_short_line(a.get("description"), b.get("description")):
        return False
    return description_similarity(a.get("description"), b.get("description")) >= SIMILAR


def group_duplicates(items: list, job: Callable[[object], dict] = lambda x: x) -> list[list]:
    """Groups in order of each group's first (best-ranked) item. An item joins a group only if it is the same
    job as every member, so a chain of near-matches (A like B, B like C) cannot merge A with a different C."""
    groups: list[list] = []
    for item in items:
        for g in groups:
            if all(same_job(job(member), job(item)) for member in g):
                g.append(item)
                break
        else:
            groups.append([item])
    return groups


def _ids(jobs: list[dict]) -> set:
    ids = set()
    for j in jobs:
        if j.get("id") is not None:
            ids.add(j["id"])
        ids.update(j.get("duplicate_ids") or [])
    return ids


def dedupe_candidates(candidates: list[dict]) -> list[dict]:
    """Retrieval results, one per job, keeping the best rank of each group.
    The posting with the fullest description stands in for the group, so the ranker reads the most text,
    and it takes the group's best retrieval score. The other IDs are kept in duplicate_ids."""
    out = []
    for group in group_duplicates(candidates):
        best = max(group, key=lambda j: len(j.get("description") or ""))  # max keeps the earliest on ties
        others = sorted(_ids(group) - {best.get("id")}, key=str)
        out.append({
            **best,
            "retrieval_score": max(j.get("retrieval_score", 0.0) for j in group),
            "duplicate_ids": others,
        })
    return out


def dedupe_ranked(results: list[dict]) -> list[dict]:
    """Ranked results (each {"job", "score", "evidence", "grounded", ...}), one per job, in the given order.
    The result with the strongest grounded case stands in for the group: its score, reason and evidence
    were checked against its own posting, so they are kept together."""
    out = []
    for group in group_duplicates(results, job=lambda r: r["job"]):
        best = max(group, key=lambda r: (r.get("grounded", False), r.get("score", 0), len(r.get("evidence") or []),
                                         len(r["job"].get("description") or "")))
        others = sorted(_ids([r["job"] for r in group]) - {best["job"].get("id")}, key=str)
        out.append({**best, "job": {**best["job"], "duplicate_ids": others}})
    return out
