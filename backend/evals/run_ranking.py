"""Compare retrieval methods and the LLM reranker on the personas in personas.json.

    python -m evals.run_ranking            # all personas
    python -m evals.run_ranking --limit 3  # quick check

For each persona, every method's top 10 is pooled and each pooled posting is graded once by the judge
(evals/judge.py). Metrics are computed from those grades. Results go to evals/results/ranking.md.
"""

import argparse
import json
import math
import statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from app.config import settings
from app.profile import Profile
from app.rank import rank
from app.search import search
from evals.judge import judge

HERE = Path(__file__).parent
K = 10


def ndcg(grades: list[int], ideal_pool: list[int], k: int = K) -> float:
    dcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(grades[:k]))
    ideal = sorted(ideal_pool, reverse=True)[:k]
    idcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


def run_persona(persona: dict) -> dict:
    profile = Profile(**persona["profile"])
    candidates = search(profile, k=settings.retrieve_k, method="hybrid")
    ranked = rank(profile, candidates)
    selected = [r for r in ranked if not r["dealbreaker"] and r["score"] >= 6 and r["grounded"]]

    lists = {
        "full-text only": search(profile, k=K, method="fts"),
        "vector only": search(profile, k=K, method="vector"),
        "hybrid (RRF)": candidates[:K],
        "hybrid + LLM rerank": [r["job"] for r in ranked[:K]],
        "selected matches": [r["job"] for r in selected[:K]],
    }
    pool = {j["id"]: j for jobs in lists.values() for j in jobs}
    with ThreadPoolExecutor(max_workers=1) as ex:  # one at a time: Groq free tier allows 8,000 tokens a minute
        grades = dict(zip(pool, ex.map(lambda j: judge(persona, j), pool.values())))
    pool_grades = [g["grade"] for g in grades.values()]

    out = {"persona": persona["id"], "methods": {}}
    for name, jobs in lists.items():
        g = [grades[j["id"]]["grade"] for j in jobs]
        out["methods"][name] = {
            "ndcg@10": ndcg(g, pool_grades),
            "p@5": sum(x == 2 for x in g[:5]) / 5,
            "dealbreaker_rate": (sum(grades[j["id"]]["violates_dealbreaker"] for j in jobs) / len(jobs)) if jobs else 0.0,
            "n": len(jobs),
        }
    out["reasons_grounded"] = sum(r["grounded"] for r in ranked) / len(ranked) if ranked else 0.0
    out["ranker_flagged_dealbreakers"] = sum(bool(r["dealbreaker"]) for r in ranked)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()

    personas = json.loads((HERE / "personas.json").read_text())[: args.limit]
    results = []
    for p in personas:
        print(f"· {p['id']}", flush=True)
        results.append(run_persona(p))

    methods = list(results[0]["methods"])
    lines = [
        f"# Ranking eval ({date.today()})",
        "",
        f"{len(results)} personas. Ranker `{settings.rank_model}`, judge `{settings.judge_model}`. "
        "Each method's top 10 is pooled and graded 0/1/2 by the judge. "
        "P@5 counts grade-2 postings in the top five. Dealbreaker rate is the share of shown postings the judge says break a stated dealbreaker.",
        "",
        "| Method | nDCG@10 | P@5 | Dealbreaker rate | Avg shown |",
        "|---|---|---|---|---|",
    ]
    for m in methods:
        rows = [r["methods"][m] for r in results]
        lines.append(
            f"| {m} | {statistics.mean(r['ndcg@10'] for r in rows):.3f} | {statistics.mean(r['p@5'] for r in rows):.2f} "
            f"| {statistics.mean(r['dealbreaker_rate'] for r in rows):.1%} | {statistics.mean(r['n'] for r in rows):.1f} |"
        )
    lines += [
        "",
        f"Reasons backed by a verbatim quote from the posting: {statistics.mean(r['reasons_grounded'] for r in results):.1%}",
        "",
        "## Per persona (nDCG@10)",
        "",
        "| Persona | " + " | ".join(methods) + " |",
        "|---|" + "---|" * len(methods),
    ]
    for r in results:
        lines.append(f"| {r['persona']} | " + " | ".join(f"{r['methods'][m]['ndcg@10']:.2f}" for m in methods) + " |")

    out = HERE / "results" / "ranking.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    (HERE / "results" / "ranking.json").write_text(json.dumps(results, indent=1))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
