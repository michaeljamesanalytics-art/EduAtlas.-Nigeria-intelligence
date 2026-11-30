#!/usr/bin/env python3
"""Pre-publication validation of EduAtlas daily discovery data.
Only validated, source-labeled records should be committed to the public site.
"""
import json
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

DATA = Path(__file__).resolve().parents[1] / "data"
ALLOWED = {"education.gov.ng", "nuc.edu.ng", "ubec.gov.ng"}

def read(name):
    return json.loads((DATA/name).read_text(encoding="utf-8"))

def check(test, message):
    if not test:
        raise ValueError(message)

def url_allowed(url):
    if not isinstance(url, str):
        return False
    p=urlparse(url)
    host=(p.hostname or "").lower()
    return p.scheme == "https" and any(host == d or host.endswith("."+d) for d in ALLOWED)

def validate():
    updates = read("auto_updates.json")
    status = read("feed_status.json")
    brief = read("daily_brief.json")
    academy = read("academy.json")
    curated = read("curated.json")
    check(isinstance(updates, list), "Updates must be a list")
    check(len(updates) <= 90, "Too many unreviewed records")
    known_ids=set()
    urls=set()
    for row in updates:
        check(isinstance(row,dict), "Update row must be a JSON object")
        ident=row.get("id")
        check(isinstance(ident,str) and ident and ident not in known_ids, "Duplicate or invalid update ID")
        known_ids.add(ident)
        u=row.get("url")
        check(url_allowed(u) and u not in urls, "Invalid or duplicate official URL")
        urls.add(u)
        check(row.get("agency") in ("FME","NUC","UBEC"), "Unknown publishing agency")
        check(row.get("status") == "Unreviewed discovery", "Do not promote unreviewed records to verified status")
        check(isinstance(row.get("headline"),str) and 3 <= len(row["headline"]) <= 220,"Missing/overlong headline")
        try:
            date.fromisoformat(row.get("date",""))
        except (TypeError,ValueError):
            raise ValueError("Invalid article publication date") from None
    check(isinstance(status.get("sources_ok"),list) and isinstance(status.get("failures"),list),"Malformed source health")
    check(status.get("number_of_discoveries")==len(updates),"Source status count is inconsistent")
    check(brief.get("edition")=="daily-discovery-v2","Unsupported brief version")
    check(brief.get("feed_health") in ("healthy","partial","unavailable"),"Invalid feed health")
    check(brief.get("sources_succeeded")==status["sources_ok"],"Source health mismatch")
    check(brief.get("sources_failed")==status["failures"],"Source failure mismatch")
    check(isinstance(brief.get("recent_unreviewed_discoveries"),list),"Missing discovery summary")
    for row in brief["recent_unreviewed_discoveries"]:
        check(row.get("id") in known_ids, "Daily summary references a nonexistent record")
        check(row.get("status") == "Unreviewed discovery","Summary must preserve review state")
    check(len(academy.get("tracks",[])) >= 13 and sum(len(t.get("lessons",[])) for t in academy["tracks"]) >= 65, "Learning atlas unexpectedly incomplete")
    check(len(academy.get("glossary",[])) >= 69, "Glossary unexpectedly incomplete")
    check(len(curated.get("stakeholders",[])) >= 1, "Missing stakeholder directory")
    javascript=(DATA/"daily_brief.js").read_text(encoding="utf-8").strip()
    prefix="window.EDUATLAS_DAILY="
    check(javascript.startswith(prefix) and javascript.endswith(";"), "Unexpected daily JavaScript format")
    check(json.loads(javascript[len(prefix):-1])==brief,"Daily JavaScript and JSON snapshots differ")
    print(f"Publication validated: {len(updates)} unreviewed records, {len(status['sources_ok'])} sources, {len(status['failures'])} failures")

if __name__=="__main__":
    validate()
