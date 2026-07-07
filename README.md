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
| `feeds.txt` | One feed URL per line. Paid feeds referenced as `secret:NAME` (Devin Secret holds the private URL — never committed). |
| `heuristics.md` | Owner-edited ranking criteria for the weekly briefing. |
| `state/covered.json` | Authoritative dedup state: every item ever digested or recommended. Updated + committed by each run. |
| `digests/YYYY-MM-DD.md` | The daily digest bodies (L1 + L2), committed by each daily run; the weekly run reads these for L2 overviews. |
| `runbooks/daily.md`, `runbooks/weekly.md` | Step-by-step instructions the Automation sessions follow. |
| `scripts/` | Helper scripts (feed fetch + dedup, state update, Resend email). |

## Secrets (Devin Secrets)

- `RESEND_API_KEY` — Resend API key for email delivery.
- `DIGEST_TO` — recipient email address.
- `DIGEST_FROM` — verified sender (optional; defaults to onboarding@resend.dev).
- `READER_DIGEST_FEED_<PUB>` — one per paid publication; value is the full
  private authenticated feed URL from Substack. Referenced from `feeds.txt`
  as `secret:READER_DIGEST_FEED_<PUB>`.

## Failure handling

- Unreachable feeds are skipped and listed in the email footer; the run never
  fails because of one feed.
- Missed runs self-heal: dedup is by `state/covered.json`, not time windows,
  so the next run covers the gap.
- Zero new items → no email is sent.
