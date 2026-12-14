#!/usr/bin/env python3
"""Pull the day's new indicators out of MISP.

Queries MISP for attributes in events published in the last 24 hours
(POST /attributes/restSearch, publish_timestamp filter), dedupes by
type + value, groups by indicator type and writes a JSON file that
brief.py turns into the daily brief.

Needs a MISP API key. Set MISP_URL and MISP_API_KEY in the environment
or pass --misp-url / --api-key. --fixture reads the bundled sample data
instead of calling MISP, so the pipeline can be tested with no server.

Usage:
    python scripts/fetch_indicators.py --out data/indicators.json
    python scripts/fetch_indicators.py --since 48h --out data/indicators.json
    python scripts/fetch_indicators.py --fixture --out data/indicators.json
"""

import argparse
import json
import os
import sys
from collections import Counter, OrderedDict
from datetime import date

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "fixtures", "sample_indicators.json")


def group_attributes(attributes):
    """Dedupe by (type, value), keep first-seen event info, group by type."""
    seen = {}
    for attr in attributes:
        key = (attr.get("type"), attr.get("value"))
        if key in seen:
            seen[key]["event_count"] += 1
            continue
        seen[key] = {
            "type": attr.get("type"),
            "value": attr.get("value"),
            "category": attr.get("category"),
            "comment": attr.get("comment", ""),
            "event_id": attr.get("event_id"),
            "event_info": attr.get("event_info", ""),
            "event_count": 1,
        }
    grouped = OrderedDict()
    for item in seen.values():
        grouped.setdefault(item["type"], []).append(item)
    for items in grouped.values():
        items.sort(key=lambda i: i["value"])
    return grouped


def summarize(grouped):
    total = sum(len(v) for v in grouped.values())
    return {
        "date": date.today().isoformat(),
        "total_indicators": total,
        "by_type": Counter({k: len(v) for k, v in grouped.items()}),
        "grouped": grouped,
    }


def fetch_from_misp(base_url, api_key, since):
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
    )
    body = {
        "returnFormat": "json",
        "publish_timestamp": since,
        "includeEventUuid": True,
    }
    resp = session.post(f"{base_url.rstrip('/')}/attributes/restSearch", json=body, timeout=120)
    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        raise SystemExit(
            f"MISP API error {resp.status_code}: {resp.text[:300]}"
        ) from exc
    data = resp.json()
    attributes = data.get("response", {}).get("Attribute", [])
    # Enrich with the event title when the response carries it.
    events = {e.get("id"): e.get("info", "") for e in data.get("response", {}).get("Event", [])}
    for attr in attributes:
        attr["event_info"] = events.get(str(attr.get("event_id")), "")
    return attributes


def fetch_from_fixture(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data.get("attributes", [])


def main():
    parser = argparse.ArgumentParser(description="Fetch today's indicators from MISP")
    parser.add_argument("--misp-url", default=os.environ.get("MISP_URL", "http://localhost:18080"))
    parser.add_argument("--api-key", default=os.environ.get("MISP_API_KEY", ""))
    parser.add_argument("--since", default="24h", help="relative window, e.g. 24h (default) or 48h")
    parser.add_argument("--out", default="data/indicators.json", help="output JSON path")
    parser.add_argument("--fixture", action="store_true", help="use bundled sample data, no MISP call")
    args = parser.parse_args()

    if args.fixture:
        attributes = fetch_from_fixture(FIXTURE)
        source = f"fixture {FIXTURE}"
    else:
        if not args.api_key:
            raise SystemExit("Set MISP_API_KEY or pass --api-key (or use --fixture).")
        attributes = fetch_from_misp(args.misp_url, args.api_key, args.since)
        source = f"MISP at {args.misp_url} (published in last {args.since})"

    grouped = group_attributes(attributes)
    summary = summarize(grouped)
    summary["source"] = source

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    print(f"{summary['total_indicators']} indicators from {source}")
    for type_name, count in summary["by_type"].most_common():
        print(f"  {type_name}: {count}")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
