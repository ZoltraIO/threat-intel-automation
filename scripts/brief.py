#!/usr/bin/env python3
"""Write the daily intel brief from the indicators fetch_indicators.py saved.

Reads the indicators JSON, builds a prompt from brief-template.md, sends it
to a local Ollama model and writes briefs/daily-brief-YYYY-MM-DD.md.

If Ollama is not reachable, the brief still gets written with the grouped
indicators and a note saying the summary is missing, so the output stays
honest instead of failing silently or inventing text.

Usage:
    python scripts/brief.py --indicators data/indicators.json
    python scripts/brief.py --indicators data/indicators.json --no-llm
    python scripts/brief.py --indicators data/indicators.json --ollama-url http://localhost:11434 --model llama3.1:8b
"""

import argparse
import json
import os
import sys
from datetime import date

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
DEFAULT_TEMPLATE = os.path.join(PROJECT_ROOT, "brief-template.md")

MAX_INDICATORS_IN_PROMPT = 120
OLLAMA_TIMEOUT = 300


def render_indicator_list(grouped, limit=MAX_INDICATORS_IN_PROMPT):
    lines = []
    shown = 0
    for type_name, items in grouped.items():
        lines.append(f"### {type_name} ({len(items)})")
        for item in items:
            if shown >= limit:
                break
            comment = f" -- {item['comment']}" if item.get("comment") else ""
            event = f" (event: {item['event_info']})" if item.get("event_info") else ""
            lines.append(f"- `{item['value']}`{comment}{event}")
            shown += 1
        if shown >= limit:
            break
    total = sum(len(v) for v in grouped.values())
    if total > shown:
        lines.append(f"\n_...and {total - shown} more indicators, see the full list in the data file._")
    return "\n".join(lines)


def build_prompt(template_text, summary):
    indicator_list = render_indicator_list(summary["grouped"])
    counts = ", ".join(f"{k}: {v}" for k, v in summary["by_type"].items())
    prompt = (
        f"{template_text.strip()}\n\n"
        f"## Input for {summary['date']}\n\n"
        f"Source: {summary.get('source', 'MISP')}\n"
        f"Total new indicators: {summary['total_indicators']} ({counts})\n\n"
        f"{indicator_list}\n"
    )
    return prompt


def call_ollama(url, model, prompt):
    resp = requests.post(
        f"{url.rstrip('/')}/api/generate",
        json={"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 0.2}},
        timeout=OLLAMA_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json().get("response", "").strip()


def fallback_brief(summary):
    counts = ", ".join(f"{k}: {v}" for k, v in summary["by_type"].items())
    return (
        f"Ollama did not answer, so there is no model-written summary in this brief. "
        f"The indicators below are still the real pull from MISP.\n\n"
        f"**What's new:** {summary['total_indicators']} new indicators ({counts}).\n\n"
        f"**What it means:** not assessed, the model was unreachable. Read the list and judge it yourself.\n\n"
        f"**What to watch:** check the IPs and domains below against your own environment "
        f"(proxy logs, DNS logs, firewall denies) before anything else.\n"
    )


def main():
    parser = argparse.ArgumentParser(description="Write the daily intel brief")
    parser.add_argument("--indicators", required=True, help="JSON file from fetch_indicators.py")
    parser.add_argument("--template", default=DEFAULT_TEMPLATE)
    parser.add_argument("--out", default="", help="output path, defaults to briefs/daily-brief-<date>.md")
    parser.add_argument("--ollama-url", default=os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    parser.add_argument("--model", default=os.environ.get("OLLAMA_MODEL", "llama3.1:8b"))
    parser.add_argument("--no-llm", action="store_true", help="skip Ollama, write the indicators-only brief")
    args = parser.parse_args()

    with open(args.indicators, encoding="utf-8") as fh:
        summary = json.load(fh)
    with open(args.template, encoding="utf-8") as fh:
        template_text = fh.read()

    brief_date = summary.get("date", date.today().isoformat())
    out_path = args.out or os.path.join(PROJECT_ROOT, "briefs", f"daily-brief-{brief_date}.md")

    if summary["total_indicators"] == 0:
        body = (
            f"# Daily intel brief - {brief_date}\n\n"
            "No new indicators in the last 24 hours. Feeds are quiet today, which is a normal day, not a broken pipeline. "
            "Check the MISP feed status page before assuming otherwise.\n"
        )
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(body)
        print(f"No indicators today. Wrote {out_path}")
        return 0

    prompt = build_prompt(template_text, summary)
    summary_text = ""
    llm_used = False
    if not args.no_llm:
        try:
            summary_text = call_ollama(args.ollama_url, args.model, prompt)
            llm_used = True
        except Exception as exc:  # noqa: BLE001 - any Ollama failure falls back
            print(f"Ollama call failed ({exc}), writing indicators-only brief.")
    if not llm_used:
        summary_text = fallback_brief(summary)

    indicator_list = render_indicator_list(summary["grouped"])
    brief = (
        f"# Daily intel brief - {brief_date}\n\n"
        f"Source: {summary.get('source', 'MISP')}  \n"
        f"New indicators: {summary['total_indicators']}\n\n"
        f"{summary_text}\n\n"
        f"## Indicators\n\n"
        f"{indicator_list}\n"
    )

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(brief)
    print(f"Wrote {out_path} ({'LLM summary' if llm_used else 'indicators only, no LLM'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
