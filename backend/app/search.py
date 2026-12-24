"""Hybrid retrieval: Postgres full-text and pgvector, fused with reciprocal rank fusion."""

from typing import Literal

from app import db
from app.dedupe import dedupe_candidates
from app.config import settings
from app.profile import Profile

Method = Literal["fts", "vector", "hybrid"]

RRF_K = 60
POOL = 150  # how deep each retriever goes before fusion
# Fused results read past k, so dropping duplicate requisitions of one job still leaves k distinct jobs.
DEDUPE_DEPTH = 3

SENIOR_TITLES = r"\m(senior|sr\.?|staff|principal|lead|manager|director|head|vp|iii|iv|[3-9]|l[3-9])\M"
# Postings spell cities both ways.
_SAME_PLACE = [("bengaluru", "bangalore"), ("gurugram", "gurgaon"), ("mumbai", "bombay"), ("chennai", "madras"),
               ("united states", "usa"), ("united kingdom", "uk")]
ALIASES = {name: list(group) for group in _SAME_PLACE for name in group}
ANYWHERE = r"^\W*(remote|anywhere|worldwide|global|distributed)?\W*$"
JUNIOR_TITLES = r"\m(intern|internship|new grad|graduate|junior|jr\.?|entry)\M"


def filters(p: Profile) -> tuple[str, list]:
    """Hard constraints. Everything soft is left to the ranker."""
    where, args = ["closed_at is null"], []
    if settings.seed_india:
        where.append("last_seen_at >= now() - interval '48 hours'")
    if settings.search_mode != "fulltext":
        where.append("embedding is not null")
    # "Remote - United States" is not open to someone in Pune. A remote job only passes a location
    # filter if it names one of their places or names no place at all.
    places = "|".join(_escape(name) for loc in p.locations for name in ALIASES.get(loc.strip().lower(), [loc]) if not (settings.seed_india and loc.strip().lower() == 'india'))
    if p.remote == "required":
        where.append("remote")
        if places:
            where.append("(location ~* %s or location ~* %s)")
            args += [places, ANYWHERE]
    elif places:
        where.append("(location ~* %s or (remote and location ~* %s))")
        args += [places, ANYWHERE]
    if p.avoid_companies:
        where.append("not (lower(company) = any(%s))")
        args.append([c.lower() for c in p.avoid_companies])
    if p.job_type == 'internship':
        where.append("title ~* %s")
        args.append(r"\m(intern|internship|trainee)\M")
    if p.seniority in ("intern", "entry"):
        where.append("title !~* %s")
        args.append(SENIOR_TITLES)
    elif p.seniority in ("senior", "staff"):
        where.append("title !~* %s")
        args.append(JUNIOR_TITLES)
    return " and ".join(where), args


def _escape(s: str) -> str:
    return "".join("\\" + c if c in r".^$*+?()[]{}|\\" else c for c in s.strip())


def embed_query(query: str):
    # Load the embedding runtime only when vector search is actually enabled.
    from app.embed import embed_query as embed
    return embed(query)


def rrf(rankings: list[list[int]], k: int = RRF_K) -> list[tuple[int, float]]:
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, job_id in enumerate(ranking):
            scores[job_id] = scores.get(job_id, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda kv: -kv[1])


def search(profile: Profile, k: int = 40, method: Method = "hybrid") -> list[dict]:
    query = profile.query_text()
    where, args = filters(profile)
    with db.connect() as conn:
        fts_ids, vec_ids = [], []
        if method in ("fts", "hybrid"):
            # OR the query's lexemes together; plainto_tsquery would AND them and match almost nothing.
            fts_ids = [r["id"] for r in conn.execute(
                f"""
                with q as (
                    select to_tsquery('english', coalesce(nullif(
                        array_to_string(tsvector_to_array(to_tsvector('english', %s)), ' | '), ''), 'xyzzy')) as q
                )
                select id from jobs, q
                where {where} and search_tsv @@ q.q
                order by ts_rank_cd(search_tsv, q.q, 32) desc
                limit {POOL}
                """,
                [query, *args],
            )]
        if method in ("vector", "hybrid"):
            vec_ids = [r["id"] for r in conn.execute(
                f"select id from jobs where {where} order by embedding <=> %s limit {POOL}",
                [*args, embed_query(query)],
            )]

        ranked = rrf([r for r in (fts_ids, vec_ids) if r])[:k * DEDUPE_DEPTH]
        if not ranked:
            return []
        rows = conn.execute(
            """select id, source, external_id, company, title, location, remote, department, url, description
               from jobs where id = any(%s)""",
            [[job_id for job_id, _ in ranked]],
        ).fetchall()
    by_id = {r["id"]: r for r in rows}
    return dedupe_candidates([{**by_id[job_id], "retrieval_score": score} for job_id, score in ranked])[:k]
