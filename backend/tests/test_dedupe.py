"""Duplicate postings: the same job listed more than once must take one place in results, and different jobs
that only look alike must not be merged."""

from contextlib import contextmanager

from app import dedupe, rank, search
from app.dedupe import canonical_url, dedupe_candidates, dedupe_ranked, group_duplicates, same_job
from app.profile import Profile

# Long enough to behave like a real posting; the Metronome copies on Stripe's board differ in one such line.
BODY = "\n".join(
    [
        "Stripe is a financial infrastructure platform for businesses.",
        "What you'll do",
        "- Lead technical discovery with customers and map their billing data to Metronome's data model.",
        "- Build and maintain integrations between Metronome and CRM, CPQ and ERP systems.",
        "- Write scripts that validate usage data and reconcile invoices during migrations.",
        "- Partner with product and engineering to turn integration patterns into product features.",
        "- Run onboarding projects from kickoff through go-live with enterprise customers.",
        "Who you are",
        "- {years} years of experience in technical or customer-facing roles involving SaaS products.",
        "- Proficiency with Python or TypeScript, REST APIs, webhooks and SQL for data validation.",
        "- Knowledge of quote-to-cash processes, including Salesforce, NetSuite and CPQ systems.",
        "- Clear written communication with both engineers and finance teams across time zones.",
    ]
)


def job(id_, *, title="Integration Engineer, Metronome", location="Remote", company="Stripe",
        department="9014 Metronome - R&D", years="5+", description=None, source="greenhouse", external_id=None,
        url=None, **extra):
    external_id = external_id or str(8000000 + id_)
    return {
        "id": id_, "source": source, "external_id": external_id, "company": company, "title": title,
        "location": location, "remote": "remote" in location.lower(), "department": department,
        "url": url or f"https://stripe.com/jobs/search?gh_jid={external_id}",
        "description": description if description is not None else BODY.format(years=years),
        **extra,
    }


# --- what counts as the same job ---------------------------------------------------------------------------

def test_exact_duplicates():
    a = job(1)
    assert same_job(a, dict(a))                                       # same row twice
    assert same_job(a, job(2, external_id=a["external_id"]))          # same board ID under another row ID
    tracked = job(3, url=a["url"].replace("https://", "http://www.") + "&utm_source=x&gh_src=abc#apply")
    assert same_job(a, tracked)                                       # same canonical URL


def test_same_job_with_different_source_ids():
    """The reported bug: two requisitions of one role, punctuation and one requirement line apart."""
    a = job(334, title="Integration Engineer (Metronome)", years="5+")
    b = job(336, title="Integration Engineer, Metronome", years="10+")
    assert a["external_id"] != b["external_id"] and a["url"] != b["url"]
    assert same_job(a, b)
    assert same_job(job(1, company="Stripe, Inc."), job(2, company="stripe"))  # company spelling
    # Typographic differences between two copies of a posting do not matter.
    curly = job(4, description=BODY.format(years="5+").replace("'", "’").replace("quote-to-cash", "quote–to–cash"))
    assert same_job(job(5), curly)


def test_same_company_different_titles():
    assert not same_job(job(1), job(2, title="Solutions Architect, Metronome"))
    assert not same_job(job(1, title="Account Executive, Product Sales, Metronome"),
                        job(2, title="Account Executive, Product Sales, Metronome (Hunter)"))


def test_same_title_at_different_locations():
    assert not same_job(job(1, location="London"), job(2, location="Remote"))
    assert not same_job(job(1, location="San Francisco, CA"), job(2, location="New York, NY"))
    # Same places listed in another order are one location.
    assert same_job(job(1, location="Toronto, Vancouver"), job(2, location="Vancouver; Toronto"))


def test_same_title_where_only_the_description_names_the_location():
    """Some boards put only "Hybrid" in the location field and name the city in the text."""
    def hybrid(id_, where_line):
        return job(id_, location="Hybrid", description=BODY.format(years="5+") + "\n" + where_line)

    assert not same_job(hybrid(1, "Available locations: London, UK"), hybrid(2, "Available locations: Dubai, UAE"))
    assert not same_job(hybrid(1, "- Atlanta, Georgia"), hybrid(2, "- Michigan"))          # territory bullets
    assert not same_job(hybrid(1, "Available location: Austin, TX"), hybrid(2, "Hiring in all regions."))
    assert same_job(hybrid(1, "Available locations: London, UK"), hybrid(2, "Available locations: London, UK"))


def test_similar_titles_that_are_different_positions():
    assert not same_job(job(1, title="Software Engineer II"), job(2, title="Software Engineer III"))
    assert not same_job(job(1, title="Engineer"), job(2, title="Senior Engineer"))
    # Same title and place, but a different team: departments conflict.
    assert not same_job(job(1, department="1645 Product Sales - Metronome"),
                        job(2, department="1644 Product Sales - Prime Billing"))
    # Same title and place, no department, but the work described is different.
    other = "\n".join(line.replace("Metronome", "Treasury").replace("billing", "payments").replace("invoices", "payouts")
                      .replace("CRM, CPQ and ERP", "banking and ledger") for line in BODY.format(years="5+").splitlines())
    assert not same_job(job(1, department=""), job(2, department="", description=other))


def test_canonical_url_keeps_the_job_id_parameter():
    assert canonical_url("https://stripe.com/jobs/search?gh_jid=1") != canonical_url("https://stripe.com/jobs/search?gh_jid=2")
    assert canonical_url("https://jobs.ashbyhq.com/acme/abc/") == canonical_url("https://www.jobs.ashbyhq.com/acme/abc?utm_medium=x")
    assert canonical_url("") == ""


def test_grouping_does_not_chain_near_matches():
    """A like B and B like C must not put A and C together when A and C are different jobs."""
    a, b, c = job(1), job(2), job(3)
    real = dedupe.same_job
    pairs = {frozenset((1, 2)), frozenset((2, 3))}
    try:
        dedupe.same_job = lambda x, y: frozenset((x["id"], y["id"])) in pairs
        assert [[j["id"] for j in g] for g in group_duplicates([a, b, c])] == [[1, 2], [3]]
    finally:
        dedupe.same_job = real


# --- retrieval ---------------------------------------------------------------------------------------------

def test_dedupe_candidates_keeps_best_rank_score_and_fullest_description():
    short = job(336, title="Integration Engineer, Metronome", retrieval_score=0.032)
    full = job(334, title="Integration Engineer (Metronome)", retrieval_score=0.030,
               description=BODY.format(years="5+") + "\n- Experience with usage-based pricing is a plus.")
    other = job(500, title="Solutions Architect, Metronome", retrieval_score=0.031)
    out = dedupe_candidates([short, other, full])
    assert [j["id"] for j in out] == [334, 500]          # the group keeps the best position (first)
    assert out[0]["retrieval_score"] == 0.032            # and the best score
    assert "usage-based pricing" in out[0]["description"]
    assert out[0]["duplicate_ids"] == [336]
    assert out[1]["duplicate_ids"] == []


class FakeConn:
    def __init__(self, fts_ids, vec_ids, rows):
        self.replies = [[{"id": i} for i in fts_ids], [{"id": i} for i in vec_ids]]
        self.rows, self.row_query_ids = rows, None

    def execute(self, sql, args):
        if self.replies:
            return iter(self.replies.pop(0))
        self.row_query_ids = args[0]
        wanted = set(args[0])
        return type("Result", (), {"fetchall": lambda _: [r for r in self.rows if r["id"] in wanted]})()


def test_hybrid_search_returns_each_job_once(monkeypatch):
    rows = [job(334, title="Integration Engineer (Metronome)"), job(336), job(335, location="London"),
            job(500, title="Solutions Architect, Metronome"), job(501, title="Software Engineer, Metronome")]
    conn = FakeConn(fts_ids=[336, 334, 500, 335], vec_ids=[334, 336, 501, 500], rows=rows)

    @contextmanager
    def connect():
        yield conn

    monkeypatch.setattr(search.db, "connect", connect)
    monkeypatch.setattr(search, "embed_query", lambda q: [0.0])
    out = search.search(Profile(target_roles=["integration engineer"]), k=3)
    ids = [j["id"] for j in out]
    assert len(ids) == 3 and len(set(ids)) == 3
    assert not {334, 336} <= set(ids)                    # the two requisitions take one place
    assert ids[0] in {334, 336}
    # It read past k, so a duplicate did not cost a distinct job its place.
    assert len(conn.row_query_ids) > 3


# --- final matches -----------------------------------------------------------------------------------------

def test_matches_show_a_duplicated_job_once_with_its_strongest_evidence(monkeypatch):
    a = job(336, retrieval_score=0.03)
    b = job(334, title="Integration Engineer (Metronome)", retrieval_score=0.03)
    c = job(500, title="Solutions Architect, Metronome", retrieval_score=0.02)
    canned = {"results": [
        {"job_id": 336, "score": 8, "dealbreaker": None, "reason": "a", "evidence": ["Build and maintain integrations"]},
        {"job_id": 334, "score": 8, "dealbreaker": None, "reason": "b",
         "evidence": ["Build and maintain integrations", "reconcile invoices during migrations"]},
        {"job_id": 500, "score": 7, "dealbreaker": None, "reason": "c", "evidence": ["Proficiency with Python or TypeScript"]},
    ]}
    monkeypatch.setattr(rank, "structured", lambda *a, **k: canned)
    out = rank.select_matches(Profile(target_roles=["integration engineer"]), [a, b, c], k=8)
    assert [r["job"]["id"] for r in out] == [334, 500]
    assert out[0]["reason"] == "b" and len(out[0]["evidence"]) == 2   # reason and evidence stay with their posting
    assert out[0]["job"]["duplicate_ids"] == [336]


def test_dedupe_ranked_prefers_a_grounded_result():
    grounded = {"job": job(1), "score": 7, "evidence": ["x"], "grounded": True}
    ungrounded = {"job": job(2), "score": 9, "evidence": [], "grounded": False}
    out = dedupe_ranked([ungrounded, grounded])
    assert len(out) == 1 and out[0]["job"]["id"] == 1 and out[0]["job"]["duplicate_ids"] == [2]
