"""Fetchers for public job-board APIs. Each returns a list of normalised Posting objects."""

import html
import re
from dataclasses import dataclass

import httpx
from bs4 import BeautifulSoup

REMOTE_RE = re.compile(r"\bremote\b", re.I)


@dataclass
class Posting:
    source: str
    external_id: str
    company: str
    title: str
    location: str
    remote: bool
    department: str
    url: str
    description: str


def html_to_text(raw: str) -> str:
    """Turn posting HTML into plain text, keeping list items and paragraphs on their own lines."""
    soup = BeautifulSoup(raw, "html.parser")
    for li in soup.find_all("li"):
        li.insert_before("\n- ")
    for tag in soup.find_all(["p", "div", "h1", "h2", "h3", "h4", "ul", "ol"]):
        tag.insert_before("\n")
        tag.insert_after("\n")
    for br in soup.find_all("br"):
        br.replace_with("\n")
    text = soup.get_text()
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def greenhouse(client: httpx.Client, token: str, company: str) -> list[Posting]:
    r = client.get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", params={"content": "true"})
    r.raise_for_status()
    out = []
    for j in r.json()["jobs"]:
        location = (j.get("location") or {}).get("name") or ""
        out.append(Posting(
            source="greenhouse",
            external_id=str(j["id"]),
            company=company,
            title=j["title"].strip(),
            location=location,
            remote=bool(REMOTE_RE.search(location)),
            department=", ".join(d["name"] for d in j.get("departments") or []),
            url=j["absolute_url"],
            # Greenhouse double-encodes: the HTML itself is entity-escaped.
            description=html_to_text(html.unescape(j.get("content") or "")),
        ))
    return out


def lever(client: httpx.Client, site: str, company: str) -> list[Posting]:
    r = client.get(f"https://api.lever.co/v0/postings/{site}", params={"mode": "json"})
    r.raise_for_status()
    out = []
    for j in r.json():
        cats = j.get("categories") or {}
        location = cats.get("location") or ", ".join(cats.get("allLocations") or [])
        parts = [j.get("descriptionPlain") or ""]
        for section in j.get("lists") or []:
            parts.append(f"{section.get('text', '')}\n{html_to_text(section.get('content', ''))}")
        parts.append(j.get("additionalPlain") or "")
        out.append(Posting(
            source="lever",
            external_id=j["id"],
            company=company,
            title=j["text"].strip(),
            location=location,
            remote=j.get("workplaceType") == "remote" or bool(REMOTE_RE.search(location)),
            department=cats.get("team") or cats.get("department") or "",
            url=j["hostedUrl"],
            description="\n\n".join(p.strip() for p in parts if p.strip()),
        ))
    return out


def ashby(client: httpx.Client, board: str, company: str) -> list[Posting]:
    r = client.get(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
    r.raise_for_status()
    out = []
    for j in r.json()["jobs"]:
        if j.get("isListed") is False:
            continue
        location = j.get("location") or ""
        description = j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml") or "")
        out.append(Posting(
            source="ashby",
            external_id=j["id"],
            company=company,
            title=j["title"].strip(),
            location=location,
            remote=bool(j.get("isRemote")) or j.get("workplaceType") == "Remote",
            department=j.get("department") or j.get("team") or "",
            url=j["jobUrl"],
            description=description.strip(),
        ))
    return out


FETCHERS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}
