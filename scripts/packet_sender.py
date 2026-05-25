#!/usr/bin/env python3
"""Send a single Tuya DPS value using TinyTuya."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

import tinytuya


def parse_json_value(raw: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device-id", default=os.getenv("TUYA_DEVICE_ID"), required=False)
    parser.add_argument("--ip", default=os.getenv("TUYA_DEVICE_IP"), required=False)
    parser.add_argument("--local-key", default=os.getenv("TUYA_LOCAL_KEY"), required=False)
    parser.add_argument("--version", default=os.getenv("TUYA_VERSION", "3.3"))
    parser.add_argument("--dp", type=int, required=True, help="DPS id to set")
    parser.add_argument("--value", required=True, help="JSON value, e.g. true, 500, or '\"white\"'")
    args = parser.parse_args()

    missing = [k for k in ("device_id", "ip", "local_key") if not getattr(args, k)]
    if missing:
        raise SystemExit(f"Missing {', '.join(missing)}. Use args or TUYA_* env vars.")

    value = parse_json_value(args.value)
    dev = tinytuya.Device(args.device_id, args.ip, args.local_key, version=float(args.version))
    result = dev.set_value(args.dp, value)
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

