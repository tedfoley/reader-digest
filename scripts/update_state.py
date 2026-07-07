#!/usr/bin/env python3
"""Append newly digested items to state/covered.json (dedup by URL).

Usage: python scripts/update_state.py items.json
where items.json is a JSON list of {url, title, feed, date, one_line_summary}.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state" / "covered.json"


def norm(url: str) -> str:
    return url.split("?")[0].rstrip("/").lower()


def main():
    new_items = json.loads(Path(sys.argv[1]).read_text())
    state = json.loads(STATE.read_text())
    existing = {norm(i["url"]) for i in state["items"]}
    added = 0
    for item in new_items:
        if norm(item["url"]) in existing:
            continue
        state["items"].append({
            "url": item["url"].split("?")[0],
            "title": item["title"],
            "feed": item["feed"],
            "date": item["date"],
            "one_line_summary": item.get("one_line_summary", ""),
        })
        existing.add(norm(item["url"]))
        added += 1
    STATE.write_text(json.dumps(state, indent=2) + "\n")
    print(f"Added {added} items ({len(state['items'])} total)")


if __name__ == "__main__":
    main()
