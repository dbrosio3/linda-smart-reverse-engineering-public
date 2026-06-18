# World Cup Goal Lights

Goal watcher for the local Linda Smart Tuya bulbs. It watches a pluggable match
data provider and runs a short flag-color animation on the LAN bulbs via
TinyTuya.

## Setup

From the repo root:

```bash
source .venv/bin/activate
```

The default provider is ESPN's public JSON site API and does not need an API
key. Copy `.env.example` to local ignored `.env` when you need optional
paid/fallback providers or a private lamp order:

```bash
cp .env.example .env
FOOTBALL_DATA_KEY="YOUR_FOOTBALL_DATA_KEY"
API_FOOTBALL_KEY="YOUR_API_FOOTBALL_KEY"
GOAL_LIGHT_VERTICAL_LAYOUT=TOP_DEVICE_SELECTOR,MIDDLE_DEVICE_SELECTOR,BOTTOM_DEVICE_SELECTOR
```

The script loads `.env` automatically. `football-data` and API-Football are
still available with `--provider football-data` and `--provider api-football`.

`devices.json` must be present locally. It is ignored by git because it contains
Tuya local keys.

## Safe Tests

Run a dry test without touching the bulbs:

```bash
python scripts/world_cup_goal_lights.py test-team Argentina --dry-run
```

Replay the bundled sample:

```bash
python scripts/world_cup_goal_lights.py events-json world-cup/samples/api_football_goal_events.json --dry-run
```

Run a real local light test:

```bash
python scripts/world_cup_goal_lights.py test-team Argentina \
  --from-devices-json devices.json \
  --nowait \
  --finish restore
```

The vertical flag layout is configured locally:

```text
top    first selector from GOAL_LIGHT_VERTICAL_LAYOUT
middle second selector from GOAL_LIGHT_VERTICAL_LAYOUT
bottom third selector from GOAL_LIGHT_VERTICAL_LAYOUT
```

Set the real selectors in your ignored local `.env`. Each selector can be a
device IP, device ID, or device name from `devices.json`:

```bash
GOAL_LIGHT_VERTICAL_LAYOUT=TOP_DEVICE_SELECTOR,MIDDLE_DEVICE_SELECTOR,BOTTOM_DEVICE_SELECTOR
```

The default celebration mode is `flag`, which keeps one flag stripe per lamp,
adds a short power strobe for impact, then uses a smooth hue flutter. For
Argentina, the three lamps show sky blue / white-with-yellow-sun / sky blue.
Use `--celebration-mode chase` to restore the earlier rotating animation.

Flutter tuning:

```bash
python scripts/world_cup_goal_lights.py test-team Argentina \
  --from-devices-json devices.json \
  --hue-flutter-degrees 3 \
  --hue-flutter-period-seconds 6 \
  --flutter-frame-seconds 0.10 \
  --impact-strobe-pulses 2 \
  --impact-strobe-mode power \
  --mixed-warm-blue-scale 0.65 \
  --hold-seconds 4 \
  --nowait \
  --finish restore
```

Use `--impact-strobe-pulses 0` to disable the opening hit. Use
`--flutter-effect none --impact-strobe-pulses 0` for a static flag. If you want
the older brightness flutter, use `--flutter-effect brightness --flutter-depth
0.25`.

Impact strobe uses `--impact-strobe-stagger 0` by default, so off/on commands
are sent to the three lamps as close together as TinyTuya allows.

For an extra-smooth, barely-there shimmer:

```bash
python scripts/world_cup_goal_lights.py test-team Argentina \
  --from-devices-json devices.json \
  --hue-flutter-degrees 2 \
  --hue-flutter-period-seconds 8 \
  --flutter-frame-seconds 0.08 \
  --stagger 0.01 \
  --nowait \
  --finish restore
```

If warm mixed colors look pinkish, lower the mixed warm blue scale:

```bash
python scripts/world_cup_goal_lights.py test-team Spain \
  --from-devices-json devices.json \
  --mixed-warm-blue-scale 0.55 \
  --nowait \
  --finish restore
```

Use `--mixed-warm-blue-scale 1` to disable this correction.

## Match Usage

List fixtures for a day. The default provider is ESPN, using sport `soccer` and
league `fifa.world`.

```bash
python scripts/world_cup_goal_lights.py list-fixtures 2026-06-11
```

List live fixtures without polling per-match event data:

```bash
python scripts/world_cup_goal_lights.py list-live
```

## Daily Operation

Start the tournament watcher in the background from the repo root. ESPN is the
default provider and needs no API key.

```bash
mkdir -p world-cup/logs
nohup python -u scripts/world_cup_goal_lights.py watch-tournament \
  --state-file world-cup/.goal_lights_state.json \
  --finish restore \
  --nowait \
  > world-cup/logs/goal-lights.log 2>&1 &
echo $! > world-cup/goal-lights.pid
```

Check logs:

```bash
tail -f world-cup/logs/goal-lights.log
```

Stop the watcher:

```bash
kill "$(cat world-cup/goal-lights.pid)"
```

Force a manual goal through the already-running watcher. The command writes a
small JSON file into `world-cup/commands/`; `watch-tournament` checks that inbox
even while it is sleeping between matches, processes the goal, and archives the
command under `world-cup/commands/processed/`.

```bash
python scripts/world_cup_goal_lights.py force-goal Argentina
python scripts/world_cup_goal_lights.py force-goal France --minute 80 --player "Kylian Mbappe"
```

Restart after code changes:

```bash
kill "$(cat world-cup/goal-lights.pid)"
nohup python -u scripts/world_cup_goal_lights.py watch-tournament \
  --state-file world-cup/.goal_lights_state.json \
  --finish restore \
  --nowait \
  > world-cup/logs/goal-lights.log 2>&1 &
echo $! > world-cup/goal-lights.pid
```

Watch one provider match ID. This is the quota-friendly mode because it polls
only that match.

```bash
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

Watch all live World Cup fixtures:

```bash
python scripts/world_cup_goal_lights.py watch-live \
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

Watch the full tournament schedule. This discovers ESPN's 2026 World Cup
schedule, sleeps while no match is near kickoff, starts polling 5 minutes before
each match, keeps polling through the match window, and continues briefly after
full time for late provider updates.

```bash
python -u scripts/world_cup_goal_lights.py watch-tournament \
  --pre-match-minutes 5 \
  --match-window-minutes 150 \
  --post-match-minutes 20 \
  --discovery-poll-seconds 1800 \
  --poll-seconds 15 \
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

By default, the first poll primes the dedupe cache without firing old goals. Add
`--replay-existing` only when you intentionally want to replay goals that are
already in the API response.

## End-to-End Tests

Simulate score changes through the same dedupe and light-controller pipeline:

```bash
python scripts/world_cup_goal_lights.py simulate-match \
  --dry-run \
  --score-sequence 0-0,1-0,1-1 \
  --step-seconds 0
```

Run the same simulation against the real lamps:

```bash
python scripts/world_cup_goal_lights.py simulate-match \
  --from-devices-json devices.json \
  --score-sequence 0-0,1-0,1-1 \
  --step-seconds 3 \
  --finish restore \
  --nowait
```

Replay ESPN's 2022 final summary through the ESPN adapter:

```bash
python scripts/world_cup_goal_lights.py watch-fixture 633850 \
  --provider espn \
  --once \
  --dry-run \
  --replay-existing
```

Provider selection:

```bash
python scripts/world_cup_goal_lights.py list-fixtures 2026-06-11 \
  --provider espn \
  --espn-sport soccer \
  --espn-league fifa.world

python scripts/world_cup_goal_lights.py list-fixtures 2026-06-11 \
  --provider football-data \
  --competition WC \
  --season 2026

python scripts/world_cup_goal_lights.py list-fixtures 2026-06-11 \
  --provider api-football \
  --league 1 \
  --season 2026
```

## Palette Overrides

Built-in palettes and three-lamp flag stacks cover common national teams.
Unknown teams fall back to white/gold/white. To override or add a team, create
a local JSON file:

```json
{
  "Argentina": ["#74acdf", "#ffffff", "#74acdf", "#f6b40e"],
  "My Team": [[12, 34, 56], "#ffffff", "#abcdef", "#ffcc00"]
}
```

Then pass:

```bash
python scripts/world_cup_goal_lights.py watch-fixture FIXTURE_ID --palette-file my-palettes.json
```

In `flag` mode, the first three colors become top/middle/bottom. A fourth color
becomes a pulsing middle-stripe accent. In `chase` mode, the colors become the
rotating palette.

## Notes

- The vertical layout is applied by local selectors from
  `GOAL_LIGHT_VERTICAL_LAYOUT`. Device IDs and local keys stay in the ignored
  local `devices.json`.
- A `#000000` flag stripe turns that lamp off, which is clearer than trying to
  encode black through Tuya HSV color mode.
- Some flags use a middle-stripe accent blend to suggest central symbols that would
  otherwise disappear on a three-lamp stack, such as Argentina's sun or
  Uruguay's sun.
- `--impact-strobe-mode power` toggles DP 20 off/on so the on frames keep the
  exact calibrated color. Use `--impact-strobe-mode brightness` only if you want
  the older HSV-value dimming behavior.
- Goal dedupe uses provider-normalized goal keys. ESPN and football-data can
  derive stable keys from score increases, so score-only data can still trigger
  without goal-scorer event access.
- ESPN `summary` key events are used when they line up with the visible score,
  which gives better minute/player labels. If key events are absent or noisy,
  the provider falls back to score-derived goal triggers.
- Any provider event-state change starts a burst window by default:
  `--burst-poll-seconds 5 --burst-seconds 120`. Use `--burst-seconds 0` to
  disable this and stick to the regular poll interval.
- Own goals default to the opponent as the scoring side. Use
  `--own-goal-mode event-team` if a live payload proves the API already reports
  the benefiting team.
- `--finish restore` is the default and should be used for matches. The script
  fetches each bulb state before a goal animation, aborts if any restore state
  cannot be captured, fetches the post-effect state right before restoring, and
  then applies the captured DPS. Use `--finish leave` only while manually
  calibrating colors.
- With `--debug-frames`, restore logs show `stage=capture`,
  `stage=before-restore`, `stage=apply`, and `stage=after-restore` so you can
  confirm that restore uses the actual pre-goal state rather than a default.
- To inspect live bulb state without triggering an animation or restore, run
  `python scripts/light_status.py --from-devices-json devices.json`. It decodes
  power, mode, brightness, hue, saturation, color value, and white temperature.
