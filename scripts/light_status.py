#!/usr/bin/env python3
"""Fetch and decode the current state of local Tuya bulbs."""

from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path
from typing import Any

warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL")

from light_dance import (  # noqa: E402
    DP_COLOR,
    DP_MODE,
    DP_POWER,
    Target,
    choose_devices,
    load_devices,
    make_target,
    status_dps,
)


DP_WHITE_BRIGHTNESS = "22"
DP_WHITE_TEMPERATURE = "23"
DP_SCENE = "25"
DP_COUNTDOWN = "26"


def parse_hsv16(value: Any) -> dict[str, int] | None:
    """Parse Tuya colour_data_v2, encoded as HHHHSSSSVVVV hex."""
    if not isinstance(value, str):
        return None

    payload = value.strip()
    if len(payload) != 12:
        return None

    try:
        return {
            "hue": int(payload[0:4], 16),
            "saturation": int(payload[4:8], 16),
            "value": int(payload[8:12], 16),
        }
    except ValueError:
        return None


def int_or_none(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def active_brightness(dps: dict[str, Any], hsv: dict[str, int] | None) -> tuple[int | None, str | None]:
    mode = dps.get(DP_MODE)
    white_brightness = int_or_none(dps.get(DP_WHITE_BRIGHTNESS))

    if mode == "colour" and hsv:
        return hsv["value"], "colour_data_v2.value"
    if mode == "white" and white_brightness is not None:
        return white_brightness, "bright_value_v2"
    if white_brightness is not None:
        return white_brightness, "bright_value_v2"
    if hsv:
        return hsv["value"], "colour_data_v2.value"
    return None, None


def summarize_state(target: Target, dps: dict[str, Any], *, include_raw: bool) -> dict[str, Any]:
    hsv = parse_hsv16(dps.get(DP_COLOR))
    brightness, brightness_source = active_brightness(dps, hsv)

    summary: dict[str, Any] = {
        "name": target.name,
        "ip": target.ip,
        "device_id": target.device_id,
        "power": dps.get(DP_POWER),
        "mode": dps.get(DP_MODE),
        "brightness": brightness,
        "brightness_source": brightness_source,
        "hue": hsv["hue"] if hsv else None,
        "saturation": hsv["saturation"] if hsv else None,
        "color_value": hsv["value"] if hsv else None,
        "color_payload": dps.get(DP_COLOR),
        "white_brightness": int_or_none(dps.get(DP_WHITE_BRIGHTNESS)),
        "white_temperature": int_or_none(dps.get(DP_WHITE_TEMPERATURE)),
        "scene": dps.get(DP_SCENE),
        "countdown": int_or_none(dps.get(DP_COUNTDOWN)),
    }
    if include_raw:
        summary["raw_dps"] = dps
    return summary


def fetch_state(target: Target, *, include_raw: bool) -> dict[str, Any]:
    return summarize_state(target, status_dps(target), include_raw=include_raw)


def fetch_states(targets: list[Target], *, include_raw: bool) -> list[dict[str, Any]]:
    states = []
    for target in targets:
        try:
            states.append(fetch_state(target, include_raw=include_raw))
        except Exception as exc:
            states.append(
                {
                    "name": target.name,
                    "ip": target.ip,
                    "device_id": target.device_id,
                    "error": str(exc),
                }
            )
    return states


def format_cell(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "ON" if value else "OFF"
    return str(value)


def print_table(states: list[dict[str, Any]]) -> None:
    columns = [
        ("name", "Name"),
        ("ip", "IP"),
        ("power", "Power"),
        ("mode", "Mode"),
        ("brightness", "Brightness"),
        ("hue", "Hue"),
        ("saturation", "Sat"),
        ("color_value", "Color V"),
        ("white_temperature", "Temp"),
        ("error", "Error"),
    ]
    rows = [[format_cell(state.get(key)) for key, _ in columns] for state in states]
    widths = [
        max(len(header), *(len(row[index]) for row in rows)) if rows else len(header)
        for index, (_, header) in enumerate(columns)
    ]
    header = "  ".join(label.ljust(widths[index]) for index, (_, label) in enumerate(columns))
    divider = "  ".join("-" * width for width in widths)
    print(header)
    print(divider)
    for row in rows:
        print("  ".join(value.ljust(widths[index]) for index, value in enumerate(row)))


def tune_socket(target: Target, args: argparse.Namespace) -> None:
    if args.socket_timeout is not None:
        target.bulb.set_socketTimeout(args.socket_timeout)
    if args.socket_retries is not None:
        target.bulb.set_socketRetryLimit(args.socket_retries)
    if args.socket_retry_delay is not None:
        target.bulb.set_socketRetryDelay(args.socket_retry_delay)


def build_targets(args: argparse.Namespace) -> list[Target]:
    devices = choose_devices(load_devices(Path(args.from_devices_json)), args.device)
    targets = [make_target(device) for device in devices]
    for target in targets:
        tune_socket(target, args)
    return targets


def close_targets(targets: list[Target]) -> None:
    for target in targets:
        try:
            target.bulb.close()
        except Exception:
            pass


def print_states(states: list[dict[str, Any]], *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(states, indent=2, sort_keys=True, ensure_ascii=True))
    else:
        print_table(states)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-devices-json", default="devices.json", help="TinyTuya devices.json path")
    parser.add_argument("--device", action="append", default=[], help="Device id, IP, or name. Repeatable. Defaults to all.")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a table")
    parser.add_argument("--include-raw", action="store_true", help="Include raw DPS in JSON output")
    parser.add_argument("--watch", type=float, help="Poll repeatedly every N seconds until interrupted")
    parser.add_argument("--socket-timeout", type=float, help="TinyTuya socket timeout in seconds")
    parser.add_argument("--socket-retries", type=int, help="TinyTuya socket retry limit")
    parser.add_argument("--socket-retry-delay", type=float, help="TinyTuya delay between socket retries in seconds")
    args = parser.parse_args()

    targets = build_targets(args)
    try:
        while True:
            states = fetch_states(targets, include_raw=args.include_raw)
            if args.watch:
                print(time.strftime("# %Y-%m-%d %H:%M:%S"))
            print_states(states, as_json=args.json)
            if not args.watch:
                break
            time.sleep(max(0.1, args.watch))
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
    finally:
        close_targets(targets)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
