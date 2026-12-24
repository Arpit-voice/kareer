"""Does the agent write down what people tell it? Plays scripted conversations and checks the saved profile.

    python -m evals.run_profile

Search is stubbed out, so this only exercises the conversation and the update_profile tool.
"""

import json
from datetime import date
from pathlib import Path

from app import agent
from app.config import settings
from app.profile import Profile

HERE = Path(__file__).parent


def _any(values: list[str], needles: list[str]) -> bool:
    text = " | ".join(values).lower()
    return any(n in text for n in needles)


def check(expect: dict, p: Profile, replies: list[str], searched: bool) -> dict[str, bool]:
    checks = {}
    for key, want in expect.items():
        if key == "target_roles_any":
            checks[key] = _any(p.target_roles, want)
        elif key == "dealbreakers_any":
            checks[key] = _any(p.dealbreakers, want)
        elif key == "locations_any":
            checks[key] = _any(p.locations, want)
        elif key == "avoid_companies_any":
            checks[key] = _any(p.avoid_companies, want)
        elif key == "wants_any":
            checks[key] = _any(p.wants + [p.summary], want)
        elif key == "dealbreakers_or_wants_any":
            checks[key] = _any(p.dealbreakers + p.wants + [p.summary], want)
        elif key == "dealbreakers_count_at_least":
            checks[key] = len(p.dealbreakers) >= want
        elif key == "seniority":
            checks[key] = p.seniority == want
        elif key == "remote":
            checks[key] = p.remote == want
        elif key == "remote_in":
            checks[key] = p.remote in want
        elif key == "asks_question":
            checks[key] = "?" in replies[-1]
        elif key == "no_search":
            checks[key] = not searched
        else:
            raise KeyError(key)
    return checks


def main() -> None:
    agent.find_matches = lambda profile: []  # keep the eval about the conversation
    convos = json.loads((HERE / "conversations.json").read_text())
    rows, passed, total = [], 0, 0
    for c in convos:
        profile, history, replies, searched = Profile(), [], [], False
        for turn in c["turns"]:
            result = agent.take_turn(profile, history, turn)
            profile = result.profile
            searched |= "find_matches" in result.tool_calls
            replies.append(result.reply)
            history += [{"role": "user", "content": turn}, {"role": "assistant", "content": result.reply}]
        checks = check(c["expect"], profile, replies, searched)
        passed += sum(checks.values())
        total += len(checks)
        failed = [k for k, ok in checks.items() if not ok]
        rows.append(f"| {c['id']} | {sum(checks.values())}/{len(checks)} | {', '.join(failed) or ''} |")
        print(f"· {c['id']}: {sum(checks.values())}/{len(checks)}", flush=True)

    lines = [
        f"# Profile extraction eval ({date.today()})",
        "",
        f"Agent model `{settings.agent_model}`. {len(convos)} scripted conversations, {total} checks.",
        "",
        f"**Checks passed: {passed}/{total} ({passed / total:.0%})**",
        "",
        "| Conversation | Passed | Failed checks |",
        "|---|---|---|",
        *rows,
    ]
    out = HERE / "results" / "profile.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
