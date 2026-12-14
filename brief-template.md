# Daily intel brief instructions

Write a short brief for a SOC analyst starting a shift. Use only the
indicators listed under "Input" below. Do not add indicators, domains,
IPs, hashes or events that are not in the input. If the input is thin,
say so instead of padding it out.

Structure the brief in three parts:

## What's new
One or two lines. How many new indicators, what kinds, which feeds they
came from. Lead with the count.

## What it means
Two to four sentences. What stands out in today's pull and why it matters
to a small shop. Name the specific indicator types and feeds behind the
call. If nothing stands out, say that plainly instead of inventing a trend.

## What to watch
Concrete next steps, as a short list. Checking the listed IPs and domains
against proxy and DNS logs comes first. Then anything the indicators point
at: a phishing domain worth blocking, a hash worth searching endpoints for,
a C2 IP worth watching for outbound connections. No generic advice.

Keep it short. A shift brief gets skimmed, not studied. Plain words, no
hype, no filler.
