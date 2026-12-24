import html

import httpx

from app.ingest import sources


def client_returning(payload):
    return httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload)))


def test_html_to_text_keeps_structure():
    text = sources.html_to_text("<p>About&nbsp;us</p><ul><li>Python</li><li>Go</li></ul><p>Apply</p>")
    assert text.splitlines() == ["About us", "", "- Python", "- Go", "", "Apply"]


def test_greenhouse_unescapes_double_encoded_html():
    payload = {"jobs": [{
        "id": 42, "title": " Backend Engineer ", "absolute_url": "https://x/42",
        "location": {"name": "Bengaluru or Remote"}, "departments": [{"name": "Platform"}],
        "content": html.escape("<p>You will own <strong>ranking</strong>.</p>"),
    }]}
    [p] = sources.greenhouse(client_returning(payload), "acme", "Acme")
    assert (p.external_id, p.title, p.department, p.remote) == ("42", "Backend Engineer", "Platform", True)
    assert p.description == "You will own ranking."


def test_lever_joins_lists_and_reads_workplace_type():
    payload = [{
        "id": "abc", "text": "ML Engineer", "hostedUrl": "https://x/abc", "workplaceType": "remote",
        "categories": {"location": "Pune", "team": "AI"},
        "descriptionPlain": "Intro.", "lists": [{"text": "What you'll do", "content": "<li>Build evals</li>"}],
        "additionalPlain": "",
    }]
    [p] = sources.lever(client_returning(payload), "acme", "Acme")
    assert p.remote and p.location == "Pune" and p.department == "AI"
    assert "What you'll do" in p.description and "- Build evals" in p.description


def test_ashby_skips_unlisted():
    payload = {"jobs": [
        {"id": "1", "title": "A", "location": "NYC", "isRemote": False, "jobUrl": "u", "descriptionPlain": "d"},
        {"id": "2", "title": "B", "location": "NYC", "isListed": False, "jobUrl": "u", "descriptionPlain": "d"},
    ]}
    assert [p.title for p in sources.ashby(client_returning(payload), "acme", "Acme")] == ["A"]
