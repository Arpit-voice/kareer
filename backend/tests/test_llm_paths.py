"""The agent loop and the ranker, with the model replaced by canned responses."""

import json
from types import SimpleNamespace as NS

from app import agent, rank
from app.profile import Profile

JOB = {"id": 7, "title": "Backend Engineer", "company": "Acme", "location": "Pune", "remote": False,
       "description": "You will own the matching service end to end. Weekly on-call rotation.", "retrieval_score": 0.03}


def tool_call(name, args, id_="c1"):
    return NS(id=id_, function=NS(name=name, arguments=json.dumps(args)))


class FakeClient:
    def __init__(self, replies):
        self.replies, self.seen = list(replies), []
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **kwargs):
        self.seen.append(kwargs["messages"])
        content, calls = self.replies.pop(0)
        return NS(choices=[NS(message=NS(content=content, tool_calls=calls))])


def test_agent_saves_profile_then_searches(monkeypatch):
    fake = FakeClient([
        (None, [tool_call("update_profile", {"target_roles": ["backend engineer"], "dealbreakers": ["weekly on-call"]})]),
        (None, [tool_call("find_matches", {}, "c2")]),
        ("Found one. Is Pune workable?", None),
    ])
    monkeypatch.setattr(agent, "client", lambda: fake)
    monkeypatch.setattr(agent, "find_matches", lambda p: [{"job": JOB, "score": 8, "reason": "r", "evidence": []}])

    result = agent.take_turn(Profile(), [], "backend, no weekly on-call")

    assert result.profile.dealbreakers == ["weekly on-call"]
    assert result.tool_calls == ["update_profile", "find_matches"]
    assert result.matches and result.reply.startswith("Found one")
    # The tool result for find_matches went back to the model.
    assert json.loads(fake.seen[2][-1]["content"])["count"] == 1


def test_agent_reports_bad_tool_arguments_to_the_model(monkeypatch):
    fake = FakeClient([
        (None, [tool_call("update_profile", {"seniority": "wizard"})]),
        ("Which level are you?", None),
    ])
    monkeypatch.setattr(agent, "client", lambda: fake)
    result = agent.take_turn(Profile(), [], "hi")
    assert result.profile.seniority is None
    assert json.loads(fake.seen[1][-1]["content"])["ok"] is False


def test_matches_drop_dealbreakers_weak_and_ungrounded(monkeypatch):
    jobs = [dict(JOB, id=i) for i in range(1, 5)]
    canned = {"results": [
        {"job_id": 1, "score": 9, "dealbreaker": None, "reason": "ok", "evidence": ["own the matching service end to end"]},
        {"job_id": 2, "score": 9, "dealbreaker": "weekly on-call", "reason": "x", "evidence": ["Weekly on-call rotation"]},
        {"job_id": 3, "score": 4, "dealbreaker": None, "reason": "weak", "evidence": ["own the matching service end to end"]},
        {"job_id": 4, "score": 9, "dealbreaker": None, "reason": "made up", "evidence": ["great culture and free lunch"]},
        {"job_id": 99, "score": 10, "dealbreaker": None, "reason": "not a candidate", "evidence": []},
    ]}
    monkeypatch.setattr(rank, "structured", lambda *a, **k: canned)
    out = rank.select_matches(Profile(target_roles=["backend"]), jobs, k=5)
    assert [r["job"]["id"] for r in out] == [1]
