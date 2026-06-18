#!/usr/bin/env python3
"""TinyTuya helper for a local Tuya RGB/CCT bulb."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import tinytuya


def json_print(data: Any) -> None:
    print(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True))


def load_from_devices_json(path: str | None, requested: str | None) -> dict[str, Any] | None:
    if not path:
        return None
    data = json.loads(Path(path).read_text())
    devices = data if isinstance(data, list) else data.get("devices", [])
    if not devices:
        raise SystemExit(f"No devices found in {path}")
    if requested:
        for dev in devices:
            if requested in {dev.get("id"), dev.get("name"), dev.get("ip")}:
                return dev
        raise SystemExit(f"Device {requested!r} not found in {path}")
    if len(devices) > 1:
        names = ", ".join(f"{d.get('name')}:{d.get('id')}" for d in devices)
        raise SystemExit(f"Multiple devices found; use --device. Found: {names}")
    return devices[0]


def build_device(args: argparse.Namespace) -> tinytuya.BulbDevice:
    from_file = load_from_devices_json(args.from_devices_json, args.device)
    device_id = args.device_id or os.getenv("TUYA_DEVICE_ID") or (from_file or {}).get("id")
    ip = args.ip or os.getenv("TUYA_DEVICE_IP") or (from_file or {}).get("ip")
    local_key = args.local_key or os.getenv("TUYA_LOCAL_KEY") or (from_file or {}).get("key")
    version = args.version or os.getenv("TUYA_VERSION") or (from_file or {}).get("version") or "3.3"

    missing = [name for name, value in {
        "device_id": device_id,
        "ip": ip,
        "local_key": local_key,
    }.items() if not value]
    if missing:
        raise SystemExit(f"Missing {', '.join(missing)}. Use args, env vars, or devices.json.")

    dev = tinytuya.BulbDevice(device_id, ip, local_key)
    dev.set_version(float(version))
    dev.set_socketPersistent(args.persist)
    if args.socket_timeout is not None:
        dev.set_socketTimeout(args.socket_timeout)
    if args.socket_retries is not None:
        dev.set_socketRetryLimit(args.socket_retries)
    if args.socket_retry_delay is not None:
        dev.set_socketRetryDelay(args.socket_retry_delay)
    return dev


def add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--device-id", help="Tuya device id")
    parser.add_argument("--ip", help="Device IP address")
    parser.add_argument("--local-key", help="Tuya local key")
    parser.add_argument("--version", default=None, help="Tuya protocol version, e.g. 3.3")
    parser.add_argument("--from-devices-json", help="Path to TinyTuya devices.json")
    parser.add_argument("--device", help="Device id/name/ip to select from devices.json")
    parser.add_argument("--persist", action="store_true", help="Keep TCP socket open")
    parser.add_argument("--socket-timeout", type=float, help="TinyTuya socket timeout in seconds")
    parser.add_argument("--socket-retries", type=int, help="TinyTuya socket retry limit")
    parser.add_argument("--socket-retry-delay", type=float, help="TinyTuya delay between socket retries in seconds")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_common_args(parser)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status")
    sub.add_parser("dps")
    sub.add_parser("on")
    sub.add_parser("off")

    rgb = sub.add_parser("rgb")
    rgb.add_argument("red", type=int)
    rgb.add_argument("green", type=int)
    rgb.add_argument("blue", type=int)

    white = sub.add_parser("white")
    white.add_argument("--brightness", type=int, default=1000)
    white.add_argument("--temperature", type=int, default=500)

    brightness = sub.add_parser("brightness")
    brightness.add_argument("value", type=int)

    mode = sub.add_parser("mode")
    mode.add_argument("value", choices=["white", "colour", "scene", "music"])

    args = parser.parse_args()
    dev = build_device(args)

    if args.command == "status":
        json_print(dev.status())
    elif args.command == "dps":
        json_print(dev.detect_available_dps())
    elif args.command == "on":
        json_print(dev.turn_on())
    elif args.command == "off":
        json_print(dev.turn_off())
    elif args.command == "rgb":
        json_print(dev.set_colour(args.red, args.green, args.blue))
    elif args.command == "white":
        json_print(dev.set_white(args.brightness, args.temperature))
    elif args.command == "brightness":
        json_print(dev.set_brightness(args.value))
    elif args.command == "mode":
        json_print(dev.set_mode(args.value))
    else:
        parser.error("unknown command")
    return 0


if __name__ == "__main__":
    sys.exit(main())
