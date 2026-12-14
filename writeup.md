# Daily threat intel brief, automated

I wanted a reason to open MISP every morning. MISP is the Malware
Information Sharing Platform, an open source tool for sharing threat
indicators. Feeds pour indicators in on their own, but nobody reads a
raw feed. So I built a pipeline that turns the last 24 hours of
indicators into a short brief and drops it in briefs/ at 07:00.

## What it is

MISP in Docker, three free feeds, two small Python scripts and a local
Ollama model. Seven services in the compose file. Five are the MISP
stack itself: database, cache, app, modules and web server. Then a
one-shot init container and the brief runner. Everything binds to
loopback only, MISP at http://localhost:18080. No TLS. Don't expose it
beyond localhost without a reverse proxy in front.

Setup lives in the README. This is the story and the proof.

## What it does

Every morning the brief runner pulls attributes published in the last 24
hours through the MISP API. It dedupes by type and value, then groups by
indicator type and hands the list to llama3.1:8b running on Ollama. The
prompt caps at 120 indicators. Big days get cut with a note, and full
list stays in the data file.

The brief has three parts: what's new, what it means, what to watch.
The middle part is the whole point. A sentence saying which IPs matter
and why turns a list into something worth reading.

The fallback is the part I spent the most time on. If Ollama is down,
the brief still lands, indicators only, with a note saying the summary
is missing. If the pull comes back empty, the brief says the feeds are
quiet. Both of those breaks leave a note in the brief. A failed MISP
pull is the exception. fetch_indicators.py exits on an API error and
writes no indicators file, so no brief lands at all.

## What it proves

Building this caught a real thing. abuse.ch moved URLhaus and ThreatFox
behind a free Auth-Key on 2026-10-21. The old URLs in MISP's built-in
feed list return HTTP 410 now, Gone, the resource is permanently
removed. Anyone who enables the stock URLhaus entry gets a dead feed.
feeds/feeds.json documents both dead entries, what replaced them and how
to get a key.

The other thing it shows is less flashy. MISP was my pick over OpenCTI
for this job. Feed ingestion is built in, the stack is lighter on a
laptop, and MISP JSON is the format I already work in. OpenCTI graphs
relationships better. A daily brief needs a clean list and a short
summary, and the lighter stack fits that job.

The official docker images are pinned, core and nginx on v3.0.0,
modules on v3.1.7.

## Trying it with no server

fetch_indicators.py has a --fixture flag that reads the bundled sample
data instead of calling MISP. That is how the indicators in
examples/example-brief-2026-12-11.md were built. That file is a
hand-written format mock, not pipeline output. The summary prose in it
is illustrative, not model output, since no model ran here. A real run
with Ollama down writes the indicators-only fallback instead. Read the
example for shape, not findings.

## Honest limits

No Docker in the environment I built
it in, so the stack never booted here. The MISP API calls are written
from the API docs. The feed URLs were checked live on 2026-12-11.
fetch ran against the fixture data. The full loop, feed pull to
fetch to LLM brief, hasn't run yet, and the indicators-only fallback
exists in code with no run behind it either.

The Ollama model hasn't run on my Mac either, tbh. First run on a real
machine is the next step, and whatever breaks there gets fixed there.
