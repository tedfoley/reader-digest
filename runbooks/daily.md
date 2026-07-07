# Daily digest runbook

Repo: `reader-digest`. Work on `main`; commit and push directly to `main`
(state updates, no PR).

## Steps

1. Setup: clone/pull latest `main`; `pip install -r requirements.txt`.
   Secrets needed (auto-injected as env vars from Devin Secrets):
   `SUBSTACK_SID`, `RESEND_API_KEY`, `DIGEST_TO`, `DIGEST_FROM`, plus any
   `secret:NAME` feeds in `feeds.txt`. Never print secret values or private
   feed URLs anywhere (logs, email, commits). Devin's Chrome browser must be
   available (the script attaches over CDP for Cloudflare-blocked feeds).
2. Collect: `python scripts/fetch_new_items.py > /tmp/new_items.json`.
   The Substack subscription list is discovered dynamically via the API;
   the script returns only items not already in `state/covered.json` (the
   authoritative dedup state — do not rely on session notes for dedup) and a
   list of unreachable feeds.
3. If `items` is empty: send NO email. Still note unreachable feeds in
   session notes, then stop. If discovery was skipped because `SUBSTACK_SID`
   is missing/expired, tell the user it needs refreshing (re-login via
   Devin's browser).
4. Summarize each item from its full text (fetch the article page only if
   `truncated` is true). Deliberately no personalization — full text in,
   summary out:
   - **L1**: one line, ≤25 words.
   - **L2**: ~150-word overview. Prompt yourself specifically to surface
     NOVEL ideas and NOTABLE evidence in the piece — not to recap it.
5. Compose one HTML email:
   - Top: L1 list grouped by publication, each linking to the original.
   - Below: the L2 overviews, each with a link to the original.
   - Footer: if any feeds were unreachable, add e.g.
     "2 feeds unreachable: X, Y" (use redacted labels, never token URLs).
   - Subject: `Reader digest — {YYYY-MM-DD} ({n} items)`.
   Send with `python scripts/send_email.py --subject "..." --html-file body.html`.
6. Persist state:
   - Write the digest body (markdown) to `digests/{YYYY-MM-DD}.md`.
   - Build a JSON list of `{url, title, feed, date, one_line_summary}` and run
     `python scripts/update_state.py items.json`.
   - Commit `state/covered.json` + the digest file to `main` and push.
7. Update session notes (continuity only, not dedup): date, item count,
   unreachable feeds.
