# Weekly briefing runbook (Saturdays)

Repo: `reader-digest`. Work on `main`; commit and push directly to `main`.

## Steps

1. Setup: clone/pull latest `main`; `pip install -r requirements.txt`.
   Check `RESEND_API_KEY`, `DIGEST_TO`, `DIGEST_FROM` (optional) are set in
   the environment; if not, try loading
   `/run/repo_secrets/reader-digest/.env.secrets`. If `RESEND_API_KEY` or
   `DIGEST_TO` is still missing, message the user and stop.
2. Load the week: entries from `state/covered.json` with `date` in the last
   7 days, plus their L2 overviews from the week's `digests/*.md` files.
3. Rank against `heuristics.md` (read the current version — the owner edits
   it). Output **"Top reads this week"**: at most 5 items, each with 2–3
   sentences on WHY it clears the bar, explicitly referencing the heuristic(s)
   it satisfies.
4. Discovery: from this week's themes + `heuristics.md`, search the open web
   and Substack for **exactly 3** related articles from publications NOT in
   the current subscription list (as discovered dynamically by
   `scripts/fetch_new_items.py`, or `state/subscriptions.json` if discovery
   is unavailable) nor in `feeds.txt`. Exclude anything already in `state/covered.json`. For each:
   L1 (one line, ≤25 words) + one sentence on why it's relevant.
   - v2 stub: Twitter/X discovery is OUT OF SCOPE for v1 (logged-out X is
     unreliable). Do not attempt it.
5. Compose and send one HTML email, subject `Weekly briefing — {YYYY-MM-DD}`:
   top reads section, then discoveries, all linked to originals. Send with
   `python scripts/send_email.py`.
6. Log the 3 discovery picks to `state/covered.json` (via
   `scripts/update_state.py`, with their L1 as `one_line_summary`) so they are
   never re-recommended. Commit and push to `main`.
7. Update session notes: date, top-read count, discovery picks.
