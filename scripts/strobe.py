#!/usr/bin/env python3
"""Run a bounded on/off strobe over local Tuya bulbs."""

from __future__ import annotations

import argparse
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL")

from light_dance import (  # noqa: E402
    DP_POWER,
    RESTORE_DPS,
    Target,
    choose_devices,
    load_devices,
    make_target,
    restore,
    status_dps,
)


DEFAULT_MIN_PHASE_SECONDS = 0.10
DEFAULT_MAX_TOTAL_CPS = 30.0


def estimated_cycle_seconds(target_count: int, on_seconds: float, off_seconds: float, stagger: float) -> float:
    stagger_time = max(0, target_count - 1) * max(0.0, stagger)
    return on_seconds + off_seconds + (2 * stagger_time)


def estimated_total_cps(target_count: int, cycle_seconds: float) -> float:
    if cycle_seconds <= 0:
        return float("inf")
    return (target_count * 2) / cycle_seconds


def validate_timing(args: argparse.Namespace, target_count: int) -> None:
    if args.cycles < 1:
        raise SystemExit("--cycles must be >= 1")
    if args.on_seconds <= 0 or args.off_seconds <= 0:
        raise SystemExit("--on-seconds and --off-seconds must be > 0")
    if args.stagger < 0:
        raise SystemExit("--stagger must be >= 0")

    fastest_phase = min(args.on_seconds, args.off_seconds)
    if fastest_phase < args.min_phase_seconds and not args.force_fast:
        raise SystemExit(
            f"Refusing {fastest_phase:.3f}s phase below guardrail "
            f"{args.min_phase_seconds:.3f}s. Increase the phase time or pass "
            "--force-fast if you really want to test it."
        )

    cycle_seconds = estimated_cycle_seconds(target_count, args.on_seconds, args.off_seconds, args.stagger)
    total_cps = estimated_total_cps(target_count, cycle_seconds)
    if total_cps > args.max_total_cps and not args.force_fast:
        raise SystemExit(
            f"Refusing estimated {total_cps:.1f} commands/sec above guardrail "
            f"{args.max_total_cps:.1f}. Increase timings/stagger or pass "
            "--force-fast if you really want to test it."
        )


def capture_states(targets: list[Target]) -> dict[str, dict[str, object]]:
    states = {}
    for target in targets:
        try:
            states[target.device_id] = status_dps(target)
        except Exception as exc:
            print(f"Warning: could not capture state for {target.name} ({target.ip}): {exc}", file=sys.stderr)
    return states


def phase(targets: list[Target], value: bool, nowait: bool, dry_run: bool, stagger: float) -> int:
    commands = 0
    for index, target in enumerate(targets):
        if dry_run:
            print(f"{target.name} ({target.ip}) DP {DP_POWER} -> {value}")
        else:
            target.bulb.set_value(DP_POWER, value, nowait=nowait)
        commands += 1
        if stagger > 0 and index < len(targets) - 1:
            time.sleep(stagger)
    return commands


def set_power(targets: list[Target], value: bool, nowait: bool) -> None:
    for target in targets:
        try:
            target.bulb.set_value(DP_POWER, value, nowait=nowait)
        except Exception as exc:
            print(f"Warning: could not set {target.name} ({target.ip}) to {value}: {exc}", file=sys.stderr)


def close_targets(targets: list[Target]) -> None:
    for target in targets:
        try:
            target.bulb.close()
        except Exception:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-devices-json", default="devices.json", help="TinyTuya devices.json path")
    parser.add_argument("--device", action="append", default=[], help="Device id, IP, or name. Repeatable. Defaults to all.")
    parser.add_argument("--cycles", type=int, default=10, help="Number of on/off cycles")
    parser.add_argument("--on-seconds", type=float, default=0.25, help="Seconds to hold the on phase")
    parser.add_argument("--off-seconds", type=float, default=0.25, help="Seconds to hold the off phase")
    parser.add_argument("--stagger", type=float, default=0.03, help="Pause between lamps inside each phase")
    parser.add_argument("--nowait", action="store_true", help="Send frames without waiting for replies")
    parser.add_argument("--dry-run", action="store_true", help="Print actions without connecting to bulbs")
    parser.add_argument("--no-persist", action="store_true", help="Do not keep TCP sockets open")
    parser.add_argument(
        "--finish",
        choices=("restore", "off", "on", "leave"),
        default="restore",
        help="What to do after the strobe",
    )
    parser.add_argument(
        "--min-phase-seconds",
        type=float,
        default=DEFAULT_MIN_PHASE_SECONDS,
        help="Safety guardrail for on/off phase length",
    )
    parser.add_argument(
        "--max-total-cps",
        type=float,
        default=DEFAULT_MAX_TOTAL_CPS,
        help="Safety guardrail for estimated commands per second across all bulbs",
    )
    parser.add_argument("--force-fast", action="store_true", help="Bypass timing guardrails")
    args = parser.parse_args()

    devices = choose_devices(load_devices(Path(args.from_devices_json)), args.device)
    validate_timing(args, len(devices))

    targets = [make_target(device) for device in devices]
    for target in targets:
        target.bulb.set_socketPersistent(not args.no_persist)

    cycle_seconds = estimated_cycle_seconds(len(targets), args.on_seconds, args.off_seconds, args.stagger)
    total_cps = estimated_total_cps(len(targets), cycle_seconds)

    print("Targets:")
    for target in targets:
        print(f"  - {target.name} ({target.ip}, v{target.version})")
    print(
        f"Timing: ~{1 / cycle_seconds:.2f} Hz, "
        f"~{total_cps:.1f} commands/sec total, "
        f"{args.cycles} cycles"
    )

    initial_states = {} if args.dry_run or args.finish != "restore" else capture_states(targets)
    commands = 0
    started = time.monotonic()

    try:
        for _ in range(args.cycles):
            commands += phase(targets, True, args.nowait, args.dry_run, args.stagger)
            time.sleep(args.on_seconds)
            commands += phase(targets, False, args.nowait, args.dry_run, args.stagger)
            time.sleep(args.off_seconds)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
    finally:
        if not args.dry_run:
            if args.finish == "restore":
                restore(targets, initial_states)
            elif args.finish == "off":
                set_power(targets, False, args.nowait)
            elif args.finish == "on":
                set_power(targets, True, args.nowait)
        close_targets(targets)

    elapsed = max(time.monotonic() - started, 0.001)
    print(f"Sent {commands} strobe command(s) in {elapsed:.2f}s (~{commands / elapsed:.1f}/sec).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
