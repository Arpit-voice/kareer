"""LLM judge for (persona, posting) pairs. Separate prompt and a larger model than the ranker, cached to disk."""

import hashlib
import json
from pathlib import Path

from app.config import settings
from app.llm import strict_object, structured

CACHE = Path(__file__).parent / "cache" / "judgments.jsonl"

SYSTEM = """You grade whether a job posting is worth sending to a job seeker. You see the seeker's own description and one posting.

grade:
  2 = they would want to hear about this one: the work and level match what they described
  1 = related but off in an important way (wrong level, wrong focus, wrong place)
  0 = not relevant
violates_dealbreaker: true only if the posting clearly runs into something they said they would not take.
Be strict. A matching job title with different day-to-day work is a 1 at most."""

SCHEMA = strict_object({
    "grade": {"type": "integer", "enum": [0, 1, 2]},
    "violates_dealbreaker": {"type": "boolean"},
    "why": {"type": "string"},
})


def _key(persona_id: str, job_id: int) -> str:
    return hashlib.sha1(f"{persona_id}:{job_id}:{settings.judge_model}".encode()).hexdigest()


def _load() -> dict:
    if not CACHE.exists():
        return {}
    return {r["key"]: r for r in map(json.loads, CACHE.read_text().splitlines())}


_cache = _load()


def judge(persona: dict, job: dict) -> dict:
    key = _key(persona["id"], job["id"])
    if key in _cache:
        return _cache[key]
    user = (
        f"Seeker: {persona['description']}\n\n"
        f"Posting: {job['title']} at {job['company']}, {job['location']}{' (remote)' if job['remote'] else ''}\n\n"
        f"{job['description'][:3000]}"
    )
    out = structured(settings.judge_model, SYSTEM, user, "grade", SCHEMA)
    record = {"key": key, "persona": persona["id"], "job_id": job["id"], **out}
    CACHE.parent.mkdir(exist_ok=True)
    with CACHE.open("a") as f:
        f.write(json.dumps(record) + "\n")
    _cache[key] = record
    return record
