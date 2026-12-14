#!/usr/bin/env python3
"""Enable the feeds in feeds/feeds.json on a MISP instance.

Reads the feed list, checks which ones already exist (GET /feeds/index),
adds the missing ones (POST /feeds/add) and, unless --no-fetch is given,
triggers a first pull for each new feed (POST /feeds/fetchFromFeed/<id>).

Needs a MISP API key with feed permissions. Set MISP_URL and MISP_API_KEY
in the environment or pass --misp-url / --api-key. --dry-run prints what
it would do without touching the server.

Usage:
    python scripts/enable_feeds.py
    python scripts/enable_feeds.py --dry-run
    python scripts/enable_feeds.py --misp-url http://localhost:18080 --api-key KEY
"""

import argparse
import json
import os
import sys

import requests

DEFAULT_FEEDS = os.path.join(os.path.dirname(__file__), "..", "feeds", "feeds.json")


def load_feeds(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data.get("feeds", [])


def api(session, method, url, payload=None):
    resp = session.request(method, url, json=payload, timeout=60)
    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        detail = resp.text[:300]
        raise SystemExit(f"MISP API error {resp.status_code} on {method} {url}: {detail}") from exc
    if not resp.text.strip():
        return {}
    return resp.json()


def main():
    parser = argparse.ArgumentParser(description="Enable MISP feeds from feeds.json")
    parser.add_argument("--feeds", default=DEFAULT_FEEDS, help="path to feeds.json")
    parser.add_argument("--misp-url", default=os.environ.get("MISP_URL", "http://localhost:18080"))
    parser.add_argument("--api-key", default=os.environ.get("MISP_API_KEY", ""))
    parser.add_argument("--dry-run", action="store_true", help="print actions, change nothing")
    parser.add_argument("--no-fetch", action="store_true", help="add feeds but do not pull them yet")
    args = parser.parse_args()

    if not args.api_key and not args.dry_run:
        raise SystemExit("Set MISP_API_KEY or pass --api-key (or use --dry-run).")

    feeds = load_feeds(args.feeds)
    base = args.misp_url.rstrip("/")
    print(f"{len(feeds)} feeds in {args.feeds}")

    if args.dry_run:
        for feed in feeds:
            print(f"  would add: {feed['name']} ({feed['source_format']}) <- {feed['url']}")
        print("Dry run, nothing changed.")
        return 0

    session = requests.Session()
    session.headers.update(
        {
            "Authorization": args.api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
    )

    existing = api(session, "GET", f"{base}/feeds/index")
    existing_names = {f["Feed"]["name"] for f in existing.get("response", [])}
    print(f"{len(existing_names)} feeds already on the server.")

    added = 0
    for feed in feeds:
        if feed["name"] in existing_names:
            print(f"  skip (exists): {feed['name']}")
            continue
        body = {
            "Feed": {
                "name": feed["name"],
                "provider": feed["provider"],
                "url": feed["url"],
                "source_format": feed["source_format"],
                "enabled": feed.get("enabled", True),
                "distribution": feed.get("distribution", 0),
                "input_source": "network",
            }
        }
        created = api(session, "POST", f"{base}/feeds/add", body)
        feed_id = created.get("Feed", {}).get("id")
        print(f"  added: {feed['name']} (id {feed_id})")
        added += 1
        if feed_id and not args.no_fetch:
            api(session, "POST", f"{base}/feeds/fetchFromFeed/{feed_id}")
            print(f"    first pull triggered for feed {feed_id}")

    print(f"Done. {added} feed(s) added.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
