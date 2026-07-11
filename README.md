# reader-digest

Config + state for two Devin Automations that digest my Substack subscriptions:

- **Daily digest** — every day 7:00 AM America/New_York: two-level summaries of
  everything new across subscriptions, delivered by email.
- **Weekly briefing** — Saturday 6:00 AM America/New_York: top ≤5 must-reads of
  the week ranked against `heuristics.md`, plus exactly 3 related articles
  discovered outside my subscriptions.

## Files

| Path | Purpose |
|---|---|
| `feeds.txt` | Optional EXTRA feeds only. The Substack subscription list is discovered dynamically each run via `substack.com/api/v1/subscriptions` using the `SUBSTACK_SID` secret — subscribing/unsubscribing on Substack is all that's needed. Private feed URLs referenced as `secret:NAME`. |
| `heuristics.md` | Owner-edited ranking criteria for the weekly briefing. |
| `state/covered.json` | Authoritative dedup state: every item ever digested or recommended. Updated + committed by each run. |
| `state/subscriptions.json` | Feed-list cache written on each successful live discovery; used as fallback when discovery is unavailable. |
| `digests/YYYY-MM-DD.md` | The daily digest bodies (L1 + L2), committed by each daily run; the weekly run reads these for L2 overviews. |
| `runbooks/daily.md`, `runbooks/weekly.md` | Step-by-step instructions the Automation sessions follow. |
| `scripts/` | Helper scripts (feed fetch + dedup, state update, Resend email). |

## Secrets (Devin Secrets)

- `SUBSTACK_SID` — Substack session cookie (`substack.sid`). Used to discover
  the live subscription list and unlock paid full content. Expires after a few
  months; refresh by logging in via Devin's browser and re-saving the cookie.
- `RESEND_API_KEY` — Resend API key for email delivery.
- `DIGEST_TO` — recipient email address.
- `DIGEST_FROM` — verified sender (optional; defaults to onboarding@resend.dev).

## Fetching notes

- Feeds are fetched with browser-impersonated HTTP (`curl_cffi`), which works
  for custom-domain publications.
- `*.substack.com` serves a Cloudflare challenge to datacenter IPs;
  `scripts/fetch_new_items.py` falls back to Devin's real Chrome (CDP) with
  `SUBSTACK_SID` injected, and if the challenge won't clear there either, to
  the r.jina.ai reader proxy via the public posts API (no cookie is sent to
  the proxy, so paid posts arrive as public previews).
- If live subscription discovery fails (missing/expired `SUBSTACK_SID` or
  Cloudflare), the run uses the cached `state/subscriptions.json` and reports
  it in the email footer instead of failing.

## Failure handling

- Unreachable feeds are skipped and listed in the email footer; the run never
  fails because of one feed.
- Missed runs self-heal: dedup is by `state/covered.json`, not time windows,
  so the next run covers the gap.
- Zero new items → no email is sent.
