"""Score each candidate against the profile, explain why in plain words, and check the explanation."""

import json
import re
from concurrent.futures import ThreadPoolExecutor

from app.config import settings
from app.dedupe import dedupe_ranked
from app.llm import strict_object, structured
from app.profile import Profile

BATCH = 6

SYSTEM = """You decide which job postings are worth sending to one person, and say why.

You get what the person wants (a profile) and a few postings. For each posting:
Do not assume a salary, work arrangement, years of experience or eligibility unless the posting explicitly states it. A compensation preference is not a hard exclusion when salary is not provided.

- score: 0 to 10. 8+ means you would text this to them as a friend. 5 means plausible but you would not bother them. Below 4 means wrong.
  Judge the work itself against what they want, not keyword overlap. A posting that matches their title but not what they said they want from the work is a 4 at best.
- dealbreaker: if the posting clearly runs into one of their dealbreakers, copy that dealbreaker exactly. Otherwise null. Only flag what the posting actually says, not what you guess.
- reason: one or two sentences to the person, second person, plain words. Tie a specific thing in the posting to a specific thing they told you. No hype, no "exciting", no "great fit", no restating the title. If something is a stretch, say so.
- evidence: one to three short phrases copied character for character from the posting that back the reason. Copy, do not paraphrase. Each under 25 words."""

SCHEMA = strict_object({
    "results": {
        "type": "array",
        "items": strict_object({
            "job_id": {"type": "integer"},
            "score": {"type": "integer"},
            "dealbreaker": {"type": ["string", "null"]},
            "reason": {"type": "string"},
            "evidence": {"type": "array", "items": {"type": "string"}},
        }),
    }
})


def _normalise(s: str) -> str:
    s = s.lower().replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    return re.sub(r"[\s\-•*]+", " ", s).strip(" .,;:")


def verify_evidence(quotes: list[str], posting: dict) -> list[str]:
    """Keep only quotes that really appear in the posting. A reason with no surviving quote is ungrounded."""
    haystack = _normalise(f"{posting['title']}\n{posting['location']}\n{posting['description']}")
    return [q for q in quotes if len(_normalise(q)) >= 8 and _normalise(q) in haystack]


def _posting_block(p: dict) -> str:
    where = p["location"] + (" (remote)" if p["remote"] and "remote" not in p["location"].lower() else "")
    return f"<posting job_id={p['id']}>\n{p['title']} at {p['company']}, {where}\n\n{p['description'][:settings.posting_chars]}\n</posting>"


def _rank_batch(profile: Profile, batch: list[dict]) -> list[dict]:
    user = (
        f"Profile:\n{json.dumps(profile.model_dump(), indent=1)}\n\n"
        + "\n\n".join(_posting_block(p) for p in batch)
    )
    out = structured(settings.rank_model, SYSTEM, user, "rankings", SCHEMA)
    by_id = {p["id"]: p for p in batch}
    results = []
    for r in out["results"]:
        posting = by_id.get(r["job_id"])
        if posting is None:
            continue
        evidence = verify_evidence(r["evidence"], posting)
        results.append({
            "job": posting,
            "score": max(0, min(10, r["score"])),
            "dealbreaker": r["dealbreaker"],
            "reason": r["reason"].strip(),
            "evidence": evidence,
            "grounded": bool(evidence),
        })
    return results


def rank(profile: Profile, candidates: list[dict]) -> list[dict]:
    """All scored candidates, best first. Callers decide the cut-off."""
    batches = [candidates[i:i + BATCH] for i in range(0, len(candidates), BATCH)]
    with ThreadPoolExecutor(max_workers=settings.rank_workers) as pool:
        scored = [r for batch in pool.map(lambda b: _rank_batch(profile, b), batches) for r in batch]
    return sorted(scored, key=lambda r: (-r["score"], -r["job"]["retrieval_score"]))


def select_matches(profile: Profile, candidates: list[dict], k: int) -> list[dict]:
    """What actually gets sent: no dealbreakers, no weak fits, no reasons we could not back with the posting,
    and one entry per job. Search already collapses duplicates; this also covers candidates from anywhere else."""
    keep = [r for r in rank(profile, candidates) if not r["dealbreaker"] and r["score"] >= 6 and r["grounded"]]
    return dedupe_ranked(keep)[:k]
