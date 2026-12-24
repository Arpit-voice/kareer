"""Refresh India jobs from public company boards without embedding models."""
import hashlib
import logging
import re

import httpx
from app import db
from app.ingest.companies import COMPANIES
from app.ingest.sources import FETCHERS

log = logging.getLogger(__name__)
INDIA = re.compile(r"\b(india|bengaluru|bangalore|pune|hyderabad|gurgaon|gurugram|mumbai|chennai|noida|delhi)\b", re.I)
def seed_if_empty():
    try:
        for source, token, company in COMPANIES:
            try:
                with httpx.Client(timeout=30, follow_redirects=True) as client:
                    postings = FETCHERS[source](client, token, company)
                with db.connect() as conn:
                    present = []
                    for p in postings:
                        if not INDIA.search(p.location):
                            continue
                        present.append(p.external_id)
                        content_hash = hashlib.sha256(p.description.encode()).hexdigest()
                        conn.execute("""insert into jobs
                            (source, external_id, company, title, location, remote, department, url, description, content_hash)
                            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                            on conflict (source, external_id) do update set
                              company = excluded.company, title = excluded.title, location = excluded.location,
                              remote = excluded.remote, department = excluded.department, url = excluded.url,
                              description = excluded.description, content_hash = excluded.content_hash,
                              last_seen_at = now(), closed_at = null""",
                            (p.source, p.external_id, p.company, p.title, p.location, p.remote,
                             p.department, p.url, p.description, content_hash))
                    conn.execute("""update jobs set closed_at = now() where source = %s and company = %s
                                  and closed_at is null and not (external_id = any(%s))""", (source, company, present))
                log.info("Refreshed %s: %d India jobs", company, len(present))
            except Exception:
                log.exception("Could not refresh jobs from %s; existing jobs were left unchanged", company)
    except Exception:
        log.exception("Could not initialize sample live-job dataset")
