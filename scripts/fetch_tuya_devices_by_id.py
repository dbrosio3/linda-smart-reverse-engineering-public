#!/usr/bin/env python3
"""Fetch Tuya devices one by one and write TinyTuya devices.json.

This is useful when Tuya allows GET /devices/{id} but denies
GET /users/{uid}/devices, which makes `python -m tinytuya wizard` fail after it
has already proven the Device ID and region are correct.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import tinytuya


def load_json(path: Path) -> Any:
    return json.loads(path.read_text())


def load_snapshot(path: Path | None) -> dict[str, dict[str, Any]]:
    if not path or not path.exists():
        return {}
    data = load_json(path)
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        entries = data.get("devices", data.get("DeviceList", []))
        if not entries and all(isinstance(v, dict) for v in data.values()):
            entries = list(data.values())
    else:
        entries = []

    by_id: dict[str, dict[str, Any]] = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        dev_id = item.get("id") or item.get("gwId") or item.get("device_id")
        if dev_id:
            by_id[dev_id] = item
    return by_id


def snapshot_ip_and_version(snapshot_item: dict[str, Any] | None) -> tuple[str, str]:
    if not snapshot_item:
        return "", ""
    ip = snapshot_item.get("ip") or snapshot_item.get("Address") or ""
    version = snapshot_item.get("version") or snapshot_item.get("ver") or snapshot_item.get("Version") or ""
    data = snapshot_item.get("data")
    if isinstance(data, dict):
        ip = ip or data.get("ip", "")
        version = version or data.get("version", "")
    return str(ip), str(version)


def build_device(result: dict[str, Any], snapshot_item: dict[str, Any] | None) -> dict[str, Any]:
    ip, version = snapshot_ip_and_version(snapshot_item)
    item = {
        "name": result.get("name", "").strip(),
        "id": result["id"],
        "key": result.get("local_key", ""),
        "ip": ip,
        "version": version or "3.5",
        "product_id": result.get("product_id", ""),
        "product_name": result.get("product_name", ""),
        "category": result.get("category", ""),
        "uuid": result.get("uuid", ""),
        "sub": result.get("sub", False),
    }
    return {k: v for k, v in item.items() if v not in ("", None)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device_ids", nargs="+", help="Tuya Device ID / Virtual ID values")
    parser.add_argument("--credentials", default="tinytuya.json", help="TinyTuya credentials file")
    parser.add_argument("--snapshot", default="snapshot.json", help="TinyTuya snapshot file for LAN IPs")
    parser.add_argument("--region", help="Override region from credentials, e.g. us or us-e")
    parser.add_argument("--output", default="devices.json", help="Output TinyTuya device file")
    args = parser.parse_args()

    credentials = load_json(Path(args.credentials))
    snapshot = load_snapshot(Path(args.snapshot))
    region = args.region or credentials.get("apiRegion")

    cloud = tinytuya.Cloud(
        apiRegion=region,
        apiKey=credentials.get("apiKey"),
        apiSecret=credentials.get("apiSecret"),
        apiDeviceID=args.device_ids[0],
    )
    if cloud.error:
        print(cloud.error, file=sys.stderr)
        return 1

    devices = []
    for dev_id in args.device_ids:
        response = cloud._tuyaplatform(f"devices/{dev_id}")  # noqa: SLF001 - TinyTuya has no public wrapper for this.
        if not response.get("success"):
            print(f"{dev_id}: {response}", file=sys.stderr)
            continue
        result = response["result"]
        devices.append(build_device(result, snapshot.get(dev_id)))

    if not devices:
        print("No devices fetched.", file=sys.stderr)
        return 1

    output = Path(args.output)
    output.write_text(json.dumps(devices, indent=4, ensure_ascii=True) + "\n")
    print(f"Wrote {len(devices)} device(s) to {output}")
    print("The output contains local keys; keep it private.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
