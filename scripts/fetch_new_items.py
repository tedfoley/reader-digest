#!/usr/bin/env python3
"""Discover Substack subscriptions dynamically and print new items as JSON.

Usage: python scripts/fetch_new_items.py > new_items.json

- The subscription list is fetched live from substack.com/api/v1/subscriptions
  using the SUBSTACK_SID session cookie (Devin Secret) — no static list to
  maintain. Extra non-Substack feeds may be added in feeds.txt (optional).
- Dedup is by URL against state/covered.json (the authoritative state).
- *.substack.com blocks plain HTTP clients from datacenter IPs with a
  Cloudflare challenge, so fetching falls back to Devin's real Chrome via CDP;
  the session cookie is injected there, which also unlocks paid full content.
- Unreachable feeds are skipped and reported in `unreachable_feeds`; they
  never fail the run. The cookie value is never printed.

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
    """Attach to Devin's Chrome over CDP with the Substack session cookie."""
    global _browser_page
    if _browser_page is not None:
        return _browser_page
    from playwright.sync_api import sync_playwright
    port_file = Path.home() / ".browser_data_dir" / "DevToolsActivePort"
    port = port_file.read_text().splitlines()[0].strip()
    pw = sync_playwright().start()
    browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
    ctx = browser.contexts[0]
    sid = os.environ.get("SUBSTACK_SID")
    if sid:
        ctx.add_cookies([{"name": "substack.sid", "value": sid,
                          "domain": ".substack.com", "path": "/",
                          "httpOnly": True, "secure": True}])
    _browser_page = ctx.new_page()
    return _browser_page


def browser_get(url: str, label: str) -> str:
    """Fetch a URL in the real browser, waiting out any Cloudflare challenge.

    Navigates once per host (to clear the challenge), then uses in-page
    fetch() so the raw response body is returned without XML-viewer wrapping.
    """
    from urllib.parse import urlsplit
    page = _get_browser_page()
    host = urlsplit(url).netloc
    if urlsplit(page.url).netloc != host:
        last_err = None
        for _ in range(3):
            try:
                page.goto(f"https://{host}/", wait_until="domcontentloaded",
                          timeout=60000)
                break
            except Exception as e:
                last_err = e
        else:
            raise RuntimeError(f"could not navigate to {host}: {last_err}")
        for _ in range(24):  # wait up to 2 min for the challenge to clear
            if "just a moment" not in page.title().lower():
                break
            time.sleep(5)
        else:
            raise RuntimeError(f"Cloudflare challenge did not clear for {label}")
    # Publications with custom domains redirect (e.g. x.substack.com ->
    # www.x.com); re-anchor the fetch to the final origin to stay same-origin.
    final_host = urlsplit(page.url).netloc or host
    parts = urlsplit(url)
    url = parts._replace(scheme="https", netloc=final_host).geturl()
    return page.evaluate(
        "url => fetch(url, {credentials:'include'}).then(r => "
        "{ if (!r.ok) throw new Error('HTTP '+r.status); return r.text(); })",
        url,
    )


def fetch_url(url: str, label: str) -> bytes:
    """GET a URL; on a Cloudflare 403, fall back to the real browser."""
    try:
        resp = requests.get(url, timeout=TIMEOUT,
                            headers={"User-Agent": "reader-digest/1.0"})
        if resp.status_code != 403:
            resp.raise_for_status()
            return resp.content
    except requests.RequestException as e:
        if not isinstance(e, requests.HTTPError):
            raise
    return browser_get(url, label).encode()


def redact(url: str) -> str:
    """Strip query strings and userinfo so private tokens never leak."""
    url = re.sub(r"//[^/@]+@", "//", url)
    return url.split("?")[0]


def discover_subscriptions():
    """Return [(feed_url, label)] for every current Substack subscription."""
    if not os.environ.get("SUBSTACK_SID"):
        print("WARNING: SUBSTACK_SID not set; skipping dynamic discovery",
              file=sys.stderr)
        return []
    data = json.loads(browser_get(
        "https://substack.com/api/v1/subscriptions?tvOnly=false",
        "substack subscriptions API"))
    feeds = []
    for pub in data.get("publications", []):
        domain = pub.get("custom_domain") or f"{pub['subdomain']}.substack.com"
        url = f"https://{domain.rstrip('/')}/feed"
        feeds.append((url, pub.get("name") or url))
    return feeds


def load_extra_feeds():
    """Optional extra feeds from feeds.txt (non-Substack or manual additions).
    Lines of the form `secret:NAME` resolve the feed URL from env var NAME."""
    path = ROOT / "feeds.txt"
    if not path.exists():
        return []
    feeds = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("secret:"):
            name = line.split(":", 1)[1].strip()
            url = os.environ.get(name)
            if not url:
                print(f"WARNING: secret {name} not set; skipping",
                      file=sys.stderr)
                continue
            feeds.append((url, f"secret:{name}"))
        else:
            feeds.append((line, redact(line)))
    return feeds


def norm_url(url: str) -> str:
    return redact(url).rstrip("/").lower()


def main():
    covered = json.loads((ROOT / "state" / "covered.json").read_text())
    covered_urls = {norm_url(i["url"]) for i in covered.get("items", [])}

    feeds, seen = [], set()
    for url, label in discover_subscriptions() + load_extra_feeds():
        if norm_url(url) in seen:
            continue
        seen.add(norm_url(url))
        feeds.append((url, label))

    items, unreachable = [], []
    for url, label in feeds:
        try:
            parsed = feedparser.parse(fetch_url(url, label))
        except Exception as e:
            print(f"WARNING: feed unreachable: {label}: {type(e).__name__}: "
                  f"{redact(str(e))[:200]}", file=sys.stderr)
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
