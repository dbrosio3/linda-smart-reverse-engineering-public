#!/usr/bin/env python3
"""Run a small RGB chase over local Tuya bulbs."""

from __future__ import annotations

import argparse
import colorsys
import json
import sys
import time
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL")

import tinytuya


DP_POWER = "20"
DP_MODE = "21"
DP_COLOR = "24"
RESTORE_DPS = {"20", "21", "22", "23", "24", "25", "26"}

PALETTE = [
    (255, 0, 0),
    (255, 90, 0),
    (255, 220, 0),
    (0, 255, 80),
    (0, 170, 255),
    (60, 0, 255),
    (255, 0, 180),
]


@dataclass
class Target:
    name: str
    device_id: str
    ip: str
    version: str
    bulb: tinytuya.BulbDevice


def load_devices(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text())
    devices = data if isinstance(data, list) else data.get("devices", [])
    if not devices:
        raise SystemExit(f"No devices found in {path}")
    return devices


def choose_devices(devices: list[dict[str, Any]], selectors: list[str]) -> list[dict[str, Any]]:
    if not selectors:
        return devices

    selected = []
    for selector in selectors:
        match = next(
            (
                dev
                for dev in devices
                if selector in {dev.get("id"), dev.get("ip"), dev.get("name")}
            ),
            None,
        )
        if not match:
            raise SystemExit(f"Device {selector!r} not found in devices file")
        selected.append(match)
    return selected


def make_target(device: dict[str, Any]) -> Target:
    missing = [field for field in ("id", "ip", "key") if not device.get(field)]
    if missing:
        raise SystemExit(f"Device entry is missing {', '.join(missing)}: {device.get('name') or device.get('id')}")

    version = str(device.get("version") or "3.5")
    bulb = tinytuya.BulbDevice(device["id"], device["ip"], device["key"])
    bulb.set_version(float(version))
    return Target(
        name=device.get("name") or device["ip"],
        device_id=device["id"],
        ip=device["ip"],
        version=version,
        bulb=bulb,
    )


def rgb_to_tuya_hsv16(red: int, green: int, blue: int, brightness: int) -> str:
    h, s, _ = colorsys.rgb_to_hsv(red / 255.0, green / 255.0, blue / 255.0)
    hue = int(round(h * 360)) % 360
    sat = int(round(s * 1000))
    val = max(10, min(1000, int(brightness)))
    return f"{hue:04x}{sat:04x}{val:04x}"


def status_dps(target: Target) -> dict[str, Any]:
    status = target.bulb.status()
    dps = status.get("dps", {}) if isinstance(status, dict) else {}
    if not dps:
        raise RuntimeError(f"No DPS returned by {target.ip}: {status}")
    return {str(k): v for k, v in dps.items()}


def set_color(target: Target, rgb: tuple[int, int, int], brightness: int, nowait: bool) -> None:
    target.bulb.set_multiple_values(
        {
            DP_POWER: True,
            DP_MODE: "colour",
            DP_COLOR: rgb_to_tuya_hsv16(*rgb, brightness=brightness),
        },
        nowait=nowait,
    )


def restore(targets: list[Target], states: dict[str, dict[str, Any]]) -> None:
    for target in targets:
        dps = states.get(target.device_id)
        if not dps:
            continue
        values = {dp: dps[dp] for dp in RESTORE_DPS if dp in dps}
        if values:
            target.bulb.set_multiple_values(values)


def turn_off(targets: list[Target]) -> None:
    for target in targets:
        target.bulb.set_value(DP_POWER, False)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-devices-json", default="devices.json", help="TinyTuya devices.json path")
    parser.add_argument("--device", action="append", default=[], help="Device id, IP, or name. Repeatable. Defaults to all.")
    parser.add_argument("--cycles", type=int, default=3, help="Number of color cycles")
    parser.add_argument("--delay", type=float, default=0.35, help="Pause after each frame, in seconds")
    parser.add_argument("--stagger", type=float, default=0.12, help="Pause between lamps inside each frame")
    parser.add_argument("--brightness", type=int, default=750, help="Color brightness/value, 10-1000")
    parser.add_argument("--nowait", action="store_true", help="Send color frames without waiting for replies")
    parser.add_argument(
        "--finish",
        choices=("restore", "off", "leave"),
        default="restore",
        help="What to do after the dance",
    )
    args = parser.parse_args()

    devices = choose_devices(load_devices(Path(args.from_devices_json)), args.device)
    targets = [make_target(device) for device in devices]

    print("Targets:")
    for target in targets:
        print(f"  - {target.name} ({target.ip}, v{target.version})")

    initial_states = {target.device_id: status_dps(target) for target in targets}

    try:
        for cycle in range(args.cycles):
            for frame in range(len(PALETTE)):
                for index, target in enumerate(targets):
                    color = PALETTE[(frame + index + cycle) % len(PALETTE)]
                    set_color(target, color, args.brightness, args.nowait)
                    if args.stagger > 0:
                        time.sleep(args.stagger)
                if args.delay > 0:
                    time.sleep(args.delay)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
    finally:
        if args.finish == "restore":
            restore(targets, initial_states)
        elif args.finish == "off":
            turn_off(targets)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
