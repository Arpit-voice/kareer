"""Daily ingest: fetch every board, upsert postings, embed what changed, close what disappeared.

    python -m app.ingest.run
"""

import hashlib
import logging
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from app import db
from app.embed import embed_documents
from app.ingest.companies import COMPANIES
from app.ingest.sources import FETCHERS, Posting

log = logging.getLogger("ingest")


def document_text(p: Posting) -> str:
    """What gets embedded. The embedder reads ~512 tokens, so lead with the parts that say what the job is."""
    return f"{p.title}\n{p.company} · {p.department} · {p.location}\n\n{p.description[:2000]}"


def fetch_all(companies=COMPANIES) -> tuple[list[Posting], set[tuple[str, str]]]:
    """Returns postings plus the (source, company) pairs that fetched cleanly.
    Only those pairs are eligible for closing jobs, so a flaky board never wipes its listings."""
    def one(entry):
        source, token, name = entry
        try:
            with httpx.Client(timeout=30, follow_redirects=True) as client:
                return entry, FETCHERS[source](client, token, name)
        except Exception as e:  # noqa: BLE001 - one bad board should not stop the run
            log.warning("skip %s/%s: %s", source, token, e)
            return entry, None

    postings, ok = [], set()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for (source, _, name), result in pool.map(one, companies):
            if result is not None:
                postings.extend(result)
                ok.add((source, name))
    return postings, ok


def upsert(postings: list[Posting], ok: set[tuple[str, str]]) -> dict:
    stats = {"seen": len(postings), "new_or_changed": 0, "closed": 0}
    with db.connect() as conn:
        to_embed = []
        for p in postings:
            text = document_text(p)
            h = hashlib.sha256(text.encode()).hexdigest()
            row = conn.execute(
                """
                insert into jobs (source, external_id, company, title, location, remote,
                                  department, url, description, content_hash)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                on conflict (source, external_id) do update set
                    company = excluded.company, title = excluded.title, location = excluded.location,
                    remote = excluded.remote, department = excluded.department, url = excluded.url,
                    description = excluded.description, last_seen_at = now(), closed_at = null,
                    embedding = case when jobs.content_hash = excluded.content_hash
                                     then jobs.embedding end,
                    content_hash = excluded.content_hash
                returning id, embedding is null as needs_embedding
                """,
                (p.source, p.external_id, p.company, p.title, p.location, p.remote,
                 p.department, p.url, p.description, h),
            ).fetchone()
            if row["needs_embedding"]:
                to_embed.append((row["id"], text))

        stats["new_or_changed"] = len(to_embed)
        for i in range(0, len(to_embed), 256):
            batch = to_embed[i:i + 256]
            vectors = embed_documents([t for _, t in batch])
            with conn.cursor() as cur:
                cur.executemany(
                    "update jobs set embedding = %s where id = %s",
                    [(v, job_id) for (job_id, _), v in zip(batch, vectors)],
                )
            log.info("embedded %d/%d", min(i + 256, len(to_embed)), len(to_embed))

        # The whole run is one transaction, so now() is the same instant for every upsert above:
        # anything from a cleanly fetched board that was not touched in this run is gone.
        for source, company in ok:
            cur = conn.execute(
                """update jobs set closed_at = now()
                   where source = %s and company = %s and closed_at is null and last_seen_at < now()""",
                (source, company),
            )
            stats["closed"] += cur.rowcount
    return stats


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    db.migrate()
    t0 = time.time()
    postings, ok = fetch_all()
    log.info("fetched %d postings from %d/%d boards", len(postings), len(ok), len(COMPANIES))
    stats = upsert(postings, ok)
    log.info("done in %.0fs: %s", time.time() - t0, stats)


if __name__ == "__main__":
    main()
