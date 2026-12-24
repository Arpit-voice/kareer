"""The conversation. The model talks to the person and has two tools: write down what it learned, and look for jobs."""

import json
from dataclasses import dataclass, field

from app.config import settings
from app.llm import client
from app.profile import Profile, apply_update
from app.rank import select_matches
from app.search import search

SYSTEM = """You help one person find their next job. You talk like a sharp friend who works in hiring: short, plain, curious. No cheerleading, no lists of questions, no emoji.

Your job in the conversation is to understand what they want to do next well enough to pick jobs for them. Titles leave things out, so ask what they mean. "More responsibility" could mean leading a team or owning a product area alone. "Good culture" could mean almost anything. Ask one question at a time, and only the question that would most change which jobs you'd send.

Whenever they tell you something that belongs in the profile, call update_profile with just the fields that changed. Lists replace the stored list, so send the full list. Pay special attention to things they would never take (dealbreakers). Record them in their own words.
Always save role, location, and stated experience before asking a follow-up question, even if their preferences are incomplete.
If the person removes a seniority constraint, call update_profile with seniority set to null. Search only covers the postings in this service's limited dataset. If no results are found, say no matches were found in the available listings; do not claim there are no relevant jobs in the wider market.

Call find_matches once you know the kind of role and at least one thing they want from it, or when they ask to see jobs. After it returns, say in one or two sentences what you found and ask about anything that would sharpen the next search. The person sees the matches next to the chat, so do not list them again.

Current profile:
{profile}"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "update_profile",
            "description": "Save what you learned about what the person wants. Send only fields that changed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string", "description": "One or two sentences, in their words, on what they want next."},
                    "target_roles": {"type": "array", "items": {"type": "string"}},
                    "skills": {"type": "array", "items": {"type": "string"}},
                    "seniority": {"type": ["string", "null"], "enum": ["intern", "entry", "mid", "senior", "staff", None]},
                    "locations": {"type": "array", "items": {"type": "string"}},
                    "remote": {"type": "string", "enum": ["required", "preferred", "no_preference"]},
                    "wants": {"type": "array", "items": {"type": "string"}},
                    "dealbreakers": {"type": "array", "items": {"type": "string"}},
                    "avoid_companies": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_matches",
            "description": "Search current job postings against the saved profile and refresh the person's matches.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

MAX_STEPS = 5


@dataclass
class TurnResult:
    reply: str
    profile: Profile
    matches: list[dict] | None = None  # set only when find_matches ran this turn
    tool_calls: list[str] = field(default_factory=list)


def find_matches(profile: Profile) -> list[dict]:
    if not profile.is_searchable():
        return []
    method = "fts" if settings.search_mode == "fulltext" else "hybrid"
    return select_matches(profile, search(profile, k=settings.retrieve_k, method=method), k=settings.matches_k)


def take_turn(profile: Profile, history: list[dict], user_message: str) -> TurnResult:
    """history holds only the visible user/assistant messages; the profile carries everything else."""
    messages = [
        {"role": "system", "content": SYSTEM.format(profile=json.dumps(profile.model_dump(), indent=1))},
        *history,
        {"role": "user", "content": user_message},
    ]
    result = TurnResult(reply="", profile=profile)

    for _ in range(MAX_STEPS):
        resp = client().chat.completions.create(
            model=settings.agent_model, messages=messages, tools=TOOLS, temperature=0.3,
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            result.reply = (msg.content or "").strip()
            return result

        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ],
        })
        for tc in msg.tool_calls:
            result.tool_calls.append(tc.function.name)
            if tc.function.name == "update_profile":
                try:
                    result.profile = apply_update(result.profile, json.loads(tc.function.arguments or "{}"))
                    content = json.dumps({"ok": True, "profile": result.profile.model_dump()})
                except (ValueError, TypeError) as e:
                    content = json.dumps({"ok": False, "error": str(e)})
            elif tc.function.name == "find_matches":
                result.matches = find_matches(result.profile)
                content = json.dumps({
                    "count": len(result.matches),
                    "matches": [
                        {"title": m["job"]["title"], "company": m["job"]["company"], "score": m["score"], "reason": m["reason"]}
                        for m in result.matches
                    ],
                })
            else:
                content = json.dumps({"error": f"unknown tool {tc.function.name}"})
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": content})

    result.reply = "I got stuck working that out. Could you say it another way?"
    return result
