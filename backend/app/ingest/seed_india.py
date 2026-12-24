"""Populate an empty demo database from selected public boards, without embeddings."""
import hashlib
import logging
import re

import httpx
from app import db
from app.ingest.companies import COMPANIES
from app.ingest.sources import FETCHERS

log = logging.getLogger(__name__)
INDIA = re.compile(r"\b(india|bengaluru|bangalore|pune|hyderabad|gurgaon|gurugram|mumbai|chennai|noida|delhi)\b", re.I)
DEMO_BOARDS = {"groww", "cred", "meesho", "zeta", "sarvam", "stripe", "databricks", "mongodb"}


def seed_if_empty():
    try:
        with db.connect() as conn:
            if conn.execute("select exists(select 1 from jobs) as present").fetchone()["present"]:
                return
        for source, token, company in COMPANIES:
            if token not in DEMO_BOARDS:
                continue
            try:
                with httpx.Client(timeout=30, follow_redirects=True) as client:
                    postings = FETCHERS[source](client, token, company)
                with db.connect() as conn:
                    for p in postings:
                        if not INDIA.search(p.location):
                            continue
                        content_hash = hashlib.sha256(p.description.encode()).hexdigest()
                        conn.execute("""insert into jobs
                            (source, external_id, company, title, location, remote, department, url, description, content_hash)
                            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                            on conflict (source, external_id) do nothing""",
                            (p.source, p.external_id, p.company, p.title, p.location, p.remote,
                             p.department, p.url, p.description, content_hash))
                log.info("Seeded India jobs from %s", company)
            except Exception:
                log.exception("Could not seed jobs from %s", company)
    except Exception:
        log.exception("Could not initialize sample live-job dataset")
