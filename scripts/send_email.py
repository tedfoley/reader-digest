#!/usr/bin/env python3
"""Send an email via the Resend API.

Usage: python scripts/send_email.py --subject "..." --html-file body.html

Env vars (from Devin Secrets):
  RESEND_API_KEY   Resend API key
  DIGEST_TO        recipient email address
  DIGEST_FROM      verified sender, e.g. "Reader Digest <digest@yourdomain>"
                   (defaults to onboarding@resend.dev for testing)
"""
import argparse
import os
import sys

import requests


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--subject", required=True)
    p.add_argument("--html-file", required=True)
    args = p.parse_args()

    api_key = os.environ["RESEND_API_KEY"]
    to = os.environ["DIGEST_TO"]
    sender = os.environ.get("DIGEST_FROM", "Reader Digest <onboarding@resend.dev>")

    with open(args.html_file) as f:
        html = f.read()

    resp = requests.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"from": sender, "to": [to], "subject": args.subject, "html": html},
        timeout=30,
    )
    if resp.status_code >= 300:
        print(f"Resend error {resp.status_code}: {resp.text}", file=sys.stderr)
        sys.exit(1)
    print(f"Sent: {resp.json().get('id')}")


if __name__ == "__main__":
    main()
