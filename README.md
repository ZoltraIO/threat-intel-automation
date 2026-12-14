# Daily threat intel brief

I built this because I wanted a reason to open MISP every morning. MISP
is the Malware Information Sharing Platform, an open source tool for
sharing threat indicators. Feeds pour indicators in on their own, but
nobody reads a raw feed. A short brief is the thing that gets read, so I
made a pipeline that writes one.

Once it is running, it works like this. MISP pulls from three free feeds.
fetch_indicators.py pulls attributes from events published in the last 24
hours through a publish_timestamp filter, and brief.py turns the pull
into a brief. It lands in briefs/ at 07:00. It opens with what's new. The
rest is what the pull means and what to watch for. Ollama writes the
summary. If Ollama is down the brief still lands, indicators only, with
a note saying the summary is missing.

## Why MISP

I picked MISP over OpenCTI. Feed ingestion is built in, and the MISP
stack fit my laptop better than the heavier setup OpenCTI needs around
the app. OpenCTI graphs relationships better. A daily brief needs a clean
list and a short summary, so the lighter stack fits the job. I work in
MISP JSON because that is the format I already trade with people in
security operations centers, SOCs for short, and it is what I wanted
the pipeline to speak.

The working stack is five services: the database, the cache, the app,
the modules and the web server. My compose file adds two more, a one-shot
init container and the brief runner. The official docker images are
pinned, core and nginx on v3.0.0, modules on v3.1.7.

## How it fits together

Feeds go into MISP. fetch_indicators.py pulls the last 24 hours of
attributes through the MISP API. It dedupes by type and value, then
groups by indicator type, so the model gets a clean list. The prompt caps at 120 indicators. Big feed days get cut with
a note. Full list stays in the data file. brief.py sends the prompt
to Ollama and writes briefs/daily-brief-YYYY-MM-DD.md.

The cron example in cron/daily-brief.cron.example runs fetch and brief
at 07:00. Feed ingestion runs on MISP's own schedule, hourly by default
through FETCH_FEED_INTERVAL=1h in the compose file, so the cron job
picks up whatever MISP already pulled.

## Feeds

Three, all free, all checked live on 2026-12-11:

- CIRCL OSINT Feed, native MISP format. CIRCL runs MISP, so this is the
  reference feed.
- Feodo Tracker IP Blocklist, botnet C2 IPs as CSV. C2 means command and
  control.
- ET Compromised IPs from Proofpoint's Emerging Threats ruleset.

One thing I caught while building this. abuse.ch moved URLhaus and
ThreatFox behind a free Auth-Key on 2026-10-21, and the old URLs in
MISP's built-in feed list return 410 now. 410 means Gone, the resource
is permanently removed. feeds/feeds.json has the details and the fix.
Don't enable the stock URLhaus or ThreatFox entries until their URLs
are updated.

## How to run it

You need Docker Engine 25+, Compose 2.17+, about 4 GB RAM and 20 GB
disk. Copy .env.example to .env and change the passwords. Then start
the stack:

```
docker compose pull
docker compose up -d
```

Wait for MISP to come up before you do anything else. Login at
http://localhost:18080. The default login is admin@admin.test /
admin. Change that too.

The scripts need an API key. Create one in MISP under Administration >
Users > Auth Keys, then put it in .env as MISP_API_KEY or export it in
your shell. enable_feeds.py and the brief container both read it from
the environment, and enable_feeds.py exits without one. Then:

```
python scripts/enable_feeds.py
docker compose run --rm brief
```

Ports bind to loopback only and there is no TLS here. Don't expose it
beyond localhost without a reverse proxy.

The LLM runs on Ollama, model llama3.1:8b. Ollama has to be serving on
the host first, run `ollama serve` if it isn't already, then pull the
model once with `ollama pull llama3.1:8b`. That download is about
4.7 GB. The brief container reaches Ollama at host.docker.internal:11434.
My Mac is nearly full so I haven't run the model there yet, tbh. The brief
still works without it, indicators only.

## What to look at

If you're hiring, start with examples/example-brief-2026-12-11.md. It
is a hand-written format mock, not pipeline output. The indicators in
it are fake, built from the bundled fixture data, and the summary prose
is illustrative, not model output. Read it for shape, not findings.
feeds/feeds.json is the input. scripts/brief.py is where the fallback
lives. Ollama going down and an empty pull both degrade gracefully,
with a note in the brief either way. A failed MISP pull is the
exception. fetch exits on an API error and writes no indicators file,
so no brief lands at all.

## What I didn't test

no Docker in the environment I built this in, so the stack never booted
here. The MISP API calls are written from the API docs and the feed URLs
were checked live, but the full loop, feed pull to fetch to LLM brief,
hasn't run end to end yet. The indicators-only fallback exists in code
for when Ollama is unreachable. Like the rest of the loop it is
untested. First run on a real machine will shake something out, and that
run is the next step.
