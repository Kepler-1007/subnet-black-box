# Subnet Black Box — Demo Video Script (2–3 minutes)

Format: screen recording, terminal + browser, English voiceover.
Total runtime target: **2:30**. Every command shown is real and runs offline
except Scene 6, which uses pre-recorded live SN64 data.

Prep before recording:

```bash
cd subnet-black-box
rm -f blackbox.db incident-report.md incident-report.html
# terminal font large, dark theme; browser ready to open incident-report.html
```

---

## Scene 1 — The problem (0:00–0:25)

**Visual:** A subnet dashboard / metagraph table scrolling, then freeze.
Cut to a black terminal with a blinking cursor.

**Voiceover:**
> "Every Bittensor subnet is a fleet of AI agents — miners serving models,
> validators scoring them. When a validator silently hangs, or a miner's
> incentive collapses overnight, everyone asks the same question: what
> happened, and when? Dashboards only show you now. The chain state that
> would answer it has already scrolled away."

## Scene 2 — One command, full replay (0:25–0:50)

**Visual:** Type and run:

```bash
python -m blackbox demo
```

Let the four anomaly lines print. Highlight them one by one.

**Voiceover:**
> "Subnet Black Box is a flight recorder for your subnet. One command
> replays a recorded incident — no network, no API key, Python standard
> library only. It found four things: two validators with near-identical
> weights, a miner whose incentive and emission collapsed, and a validator
> that stopped updating entirely."

## Scene 3 — The story in the timeline (0:50–1:35)

**Visual:** Open `incident-report.html` in the browser. Scroll slowly:
anomaly cards → metric sparklines (pause on UID 7's incentive cliff) →
unified timeline. Zoom on the log lines interleaved with chain events.

**Voiceover:**
> "Here's the incident report. Validator UID 2 set weights at block
> 9,000,300 — then its log shows connection timeouts, an unhandled
> exception, and silence. On chain, its last update froze. Miner UID 7 was
> a top performer until its log shows CUDA out of memory — and in the very
> next snapshot, incentive fell from 0.076 to 0.004. You can see the cliff
> right here. Chain events and log lines, one timeline, evidence attached.
> From 'something broke last night' to a located cause in about a minute."

## Scene 4 — Weight-copying risk flag (1:35–1:55)

**Visual:** Back to the report's weight-similarity card; highlight
"min similarity 0.9999" and the risk-flag disclaimer.

**Voiceover:**
> "And these two validators? Weight vectors 99.99% identical. Black Box
> clusters validators by weight similarity and flags it — as a risk to
> investigate, not an accusation. Honest validators can converge. But now
> you have the evidence to ask the question."

## Scene 5 — Alerting (1:55–2:10)

**Visual:** Terminal:

```bash
python -m blackbox analyze --webhook https://your-endpoint/hook
```

Show the "Webhook alert sent" line; cut to a chat window receiving the JSON.

**Voiceover:**
> "Run the recorder next to your validator, analyze on a schedule, and
> anomalies page you over a webhook — before lost dividends tell you
> something died."

## Scene 6 — Real chain data (2:10–2:40)

**Visual:** Terminal with the live store:

```bash
python -m blackbox --db live.db analyze --netuid 64
```

Highlight the SN64 cluster line: 14 validators, min similarity 0.9972.

**Voiceover:**
> "This isn't just a sample. We recorded subnet 64 — Chutes — live from
> finney. First finding: all fourteen weight-setting validators form one
> cluster, pairwise similarity above 0.997. Invisible on a dashboard.
> Obvious in a recording."

## Scene 7 — Close (2:40–2:55)

**Visual:** README on GitHub, scroll to the dashboard-vs-Black-Box table.
End card: repo URL.

**Voiceover:**
> "Dashboards are speedometers. Subnet Black Box is the flight recorder —
> for subnet owners, validators, miners, and agent developers who need to
> debug infrastructure they can't afford to guess about. It's open source,
> stdlib-only at the core, and the demo you just saw runs offline in one
> command."

---

## Recording notes

- Keep each command's output on screen ≥ 2 seconds after it prints.
- Scene 3 is the heart: do not rush the sparkline cliff or the timeline.
- If runtime must shrink, cut Scene 5 to one line; never cut Scene 6 —
  the live SN64 finding is the credibility anchor.
- Captions on: many judges watch muted. Burn in the anomaly lines.
