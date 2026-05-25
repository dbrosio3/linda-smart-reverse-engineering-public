# World Cup Live Match Event Streaming & Polling Strategy

## 1. The API Landscape
* **API-SPORTS:** 100 free requests/day. Live data refreshes every 15s. Requires polling.
* **Sportmonks:** Offers native Webhooks (instant push), but mostly locked behind premium/add-on tiers.
* **OpenLigaDB / TheSportsDB:** Completely free but community-sourced; latency is too high (1-5+ mins) for instant reactions.

## 2. Match-Window Dynamic Polling Strategy
To achieve near-instant reactions without blowing your free daily quota, allocate your 100 requests **only** when the ball is in play.

* **Full Match Coverage (100 mins):** Poll exactly **once every 60 seconds**.
* **High-Intensity Window (45 mins):** Poll exactly **once every 27 seconds**.

### State-Machine Execution Loop
1. **Pre-Match State:** (Idle) Poll once every 30 minutes just to confirm kickoff times.
2. **Match Alive State:** Wake up 5 minutes before kickoff. Poll every **15–20 seconds**.
3. **High-Intensity Burst State:** The moment *any* event changes (card, sub, VAR), temporarily crank polling up to **every 3–5 seconds** for the next 120 seconds to catch fast goal adjustments and assist confirmations.

## 3. Implementation Checklist
* **Schedule Sync:** Set up a script to pull the day's matches every morning (`GET /fixtures?date=YYYY-MM-DD`) so your worker knows exactly when to sleep and wake up.
* **Deduplication Filter:** Pipe payloads into an in-memory cache (like Redis or a simple JS `Set`). Check the `event_id` or timestamp to ensure you only trigger your action on *new* events.
* **Target JSON Mapping:** Parse `type === 'Goal'` and filter out non-essential event logs.

## 4. Implemented Local Prototype

Implemented in:

```text
scripts/world_cup_goal_lights.py
world-cup/README.md
world-cup/samples/api_football_goal_events.json
```

Current behavior:

* Uses API-Football v3 endpoints:
  * `GET /fixtures?date=YYYY-MM-DD&league=1&season=2026`
  * `GET /fixtures?live=1`
  * `GET /fixtures/events?fixture=FIXTURE_ID`
* Triggers only `type == "Goal"` events and skips non-goals like cards and
  missed penalties.
* Dedupes events in memory, with optional persisted state via
  `--state-file world-cup/.goal_lights_state.json`.
* Enters burst polling after any new timeline event by default:
  `--burst-poll-seconds 5 --burst-seconds 120`.
* Does not replay already-present goals on first poll unless
  `--replay-existing` is passed.
* Maps the scoring country/team to flag colors, then sends a short local Tuya
  HSV animation to the Linda Smart bulbs through `devices.json`.
* Orders the lamps as a vertical flag stack using local selectors from the
  ignored `.env` value `GOAL_LIGHT_VERTICAL_LAYOUT`.
* Uses `--celebration-mode flag` by default, so each lamp holds one solid
  top/middle/bottom flag color. Flag mode now starts with power strobe
  impact, then uses smoother hue flutter through `--hue-flutter-degrees` and
  `--hue-flutter-period-seconds`.
* Supports middle-stripe accent blends for flags whose central symbols would be
  lost in three lights, for example Argentina as sky / white-yellow / sky.
  `--celebration-mode chase` keeps the original rotating palette available.
* Applies `--mixed-warm-blue-scale` calibration to trim blue only in warm mixed
  colors, reducing pink drift without changing pure red, green, blue, yellow or
  white tests.
* Supports `--dry-run`, `test-team`, and `events-json` so the pipeline can be
  tested without touching the bulbs or spending API quota.

Recommended first real test:

```bash
python scripts/world_cup_goal_lights.py test-team Argentina \
  --from-devices-json devices.json \
  --hue-flutter-degrees 3 \
  --hue-flutter-period-seconds 6 \
  --impact-strobe-pulses 2 \
  --impact-strobe-mode power \
  --mixed-warm-blue-scale 0.65 \
  --hold-seconds 4 \
  --nowait \
  --finish restore
```

Recommended match mode:

```bash
export API_FOOTBALL_KEY="YOUR_API_KEY"

python scripts/world_cup_goal_lights.py watch-fixture FIXTURE_ID \
  --poll-seconds 20 \
  --burst-poll-seconds 5 \
  --burst-seconds 120 \
  --hold-seconds 4 \
  --hue-flutter-degrees 3 \
  --hue-flutter-period-seconds 6 \
  --impact-strobe-pulses 2 \
  --impact-strobe-mode power \
  --mixed-warm-blue-scale 0.65 \
  --state-file world-cup/.goal_lights_state.json \
  --finish restore \
  --nowait
```
