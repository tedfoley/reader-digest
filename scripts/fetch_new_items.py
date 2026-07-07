#!/usr/bin/env python3
"""Fetch all feeds in feeds.txt and print new (not-yet-covered) items as JSON.

Usage: python scripts/fetch_new_items.py > new_items.json

- feeds.txt lines of the form `secret:NAME` are resolved from the environment
  variable NAME (the private authenticated feed URL). The URL is never printed;
  such feeds are identified by their hostname/publication title only.
- Dedup is by URL against state/covered.json (the authoritative state).
- Unreachable feeds (404/timeout/etc.) are skipped and reported in the
  `unreachable_feeds` field; they never fail the run.

Output JSON: {"items": [{url, title, feed, date, content, truncated}],
              "unreachable_feeds": ["label", ...]}
"""
import json
import os
import re
import sys
import time
from pathlib import Path

import feedparser
import requests

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 30

_browser_page = None


def _get_browser_page():
    """Attach to Devin's Chrome over CDP (used to clear Cloudflare challenges
    on *.substack.com, which block plain HTTP clients from datacenter IPs)."""
    global _browser_page
    if _browser_page is not None:
        return _browser_page
    from playwright.sync_api import sync_playwright
    port_file = Path.home() / ".browser_data_dir" / "DevToolsActivePort"
    port = port_file.read_text().splitlines()[0].strip()
    pw = sync_playwright().start()
    browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
    _browser_page = browser.contexts[0].new_page()
    return _browser_page


def fetch_url(url: str, label: str) -> bytes:
    """GET a URL; on a Cloudflare 403, fall back to the real browser."""
    resp = requests.get(url, timeout=TIMEOUT,
                        headers={"User-Agent": "reader-digest/1.0"})
    if resp.status_code != 403:
        resp.raise_for_status()
        return resp.content
    page = _get_browser_page()
    page.goto(url, wait_until="domcontentloaded")
    for _ in range(24):  # wait up to 2 min for the challenge to clear
        if "just a moment" not in page.title().lower():
            break
        time.sleep(5)
    else:
        raise RuntimeError(f"Cloudflare challenge did not clear for {label}")
    body = page.evaluate(
        "url => fetch(url, {credentials:'include'}).then(r => "
        "{ if (!r.ok) throw new Error('HTTP '+r.status); return r.text(); })",
        url,
    )
    return body.encode()


def redact(url: str) -> str:
    """Strip query strings and userinfo so private tokens never leak."""
    url = re.sub(r"//[^/@]+@", "//", url)
    return url.split("?")[0]


def feed_label(url: str, is_secret: bool, secret_name: str = "") -> str:
    if is_secret:
        return f"secret:{secret_name}"
    return redact(url)


def load_feeds():
    feeds = []
    for line in (ROOT / "feeds.txt").read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("secret:"):
            name = line.split(":", 1)[1].strip()
            url = os.environ.get(name)
            if not url:
                print(f"WARNING: secret {name} not set in environment; skipping",
                      file=sys.stderr)
                continue
            feeds.append((url, feed_label(url, True, name)))
        else:
            feeds.append((line, feed_label(line, False)))
    return feeds


def norm_url(url: str) -> str:
    return redact(url).rstrip("/").lower()


def main():
    covered = json.loads((ROOT / "state" / "covered.json").read_text())
    covered_urls = {norm_url(i["url"]) for i in covered.get("items", [])}

    items, unreachable = [], []
    for url, label in load_feeds():
        try:
            parsed = feedparser.parse(fetch_url(url, label))
        except Exception as e:
            print(f"WARNING: feed unreachable: {label}: {type(e).__name__}",
                  file=sys.stderr)
            unreachable.append(label)
            continue
        pub = parsed.feed.get("title", label)
        for e in parsed.entries:
            link = e.get("link", "")
            if not link or norm_url(link) in covered_urls:
                continue
            content = ""
            if e.get("content"):
                content = e["content"][0].get("value", "")
            elif e.get("summary"):
                content = e.get("summary", "")
            items.append({
                "url": redact(link),
                "title": e.get("title", "(untitled)"),
                "feed": pub,
                "date": e.get("published", e.get("updated", "")),
                "content": content,
                "truncated": len(content) < 1500,
            })
    json.dump({"items": items, "unreachable_feeds": unreachable},
              sys.stdout, indent=2)


if __name__ == "__main__":
    main()
