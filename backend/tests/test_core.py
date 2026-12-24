from app.profile import Profile, apply_update
from app.rank import verify_evidence
from app.search import ANYWHERE, SENIOR_TITLES, filters, rrf

POSTING = {
    "title": "Backend Engineer, Matching",
    "location": "Remote - India",
    "description": "You’ll own the ranking service end to end.\n- Ship weekly\n- Be on-call one week in six",
}


def test_rrf_rewards_agreement():
    fused = rrf([[1, 2, 3], [3, 1, 4]])
    assert [job_id for job_id, _ in fused][:2] == [1, 3]
    assert {job_id for job_id, _ in fused} == {1, 2, 3, 4}


def test_verify_evidence_accepts_copies_and_rejects_paraphrase():
    quotes = [
        "you'll own the ranking service end to end",   # curly apostrophe in posting, straight here
        "Be on-call one week in six.",                    # trailing punctuation
        "You will own ranking",                           # paraphrase
        "Ship",                                           # too short to mean anything
    ]
    assert verify_evidence(quotes, POSTING) == quotes[:2]


def test_apply_update_replaces_only_given_fields():
    p = Profile(target_roles=["backend"], dealbreakers=["on-call"])
    p2 = apply_update(p, {"dealbreakers": ["on-call", "relocation"], "unknown": 1, "seniority": None})
    assert p2.target_roles == ["backend"]
    assert p2.dealbreakers == ["on-call", "relocation"]


def test_apply_update_can_clear_seniority_constraint():
    p = Profile(target_roles=["software engineer"], seniority="entry")
    updated = apply_update(p, {"seniority": None})
    assert updated.seniority is None
    assert updated.target_roles == ["software engineer"]


def test_filters():
    where, args = filters(Profile(seniority="intern", locations=["Bengaluru", "Pune (hybrid)"], avoid_companies=["Acme"]))
    assert "title !~*" in where
    assert args[0] == r"bengaluru|bangalore|Pune \(hybrid\)"
    assert args[2] == ["acme"]

    where, args = filters(Profile(remote="required"))
    assert where.endswith("and remote") and args == []


def test_remote_location_regexes():
    import re
    anywhere = re.compile(ANYWHERE.replace(r"\m", r"\b").replace(r"\M", r"\b"), re.I)
    assert anywhere.search("Remote") and anywhere.search("") and anywhere.search("Worldwide")
    assert not anywhere.search("Remote - United States")
    senior = re.compile(SENIOR_TITLES.replace(r"\m", r"\b").replace(r"\M", r"\b"), re.I)
    for title in ["Senior ML Engineer", "Machine Learning Engineer 4", "ML Engineer L3", "Software Engineer III"]:
        assert senior.search(title), title
    for title in ["Machine Learning Engineer", "Software Engineer Intern", "AI Engineer, AI FDE"]:
        assert not senior.search(title), title


def test_query_text_skips_empty_parts():
    assert Profile(target_roles=["backend engineer"], wants=["own a product area"]).query_text() == \
        "backend engineer. own a product area"
