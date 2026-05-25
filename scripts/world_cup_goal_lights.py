#!/usr/bin/env python3
"""Trigger Linda Smart bulbs with flag colors when World Cup goals arrive."""

from __future__ import annotations

import argparse
import colorsys
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol

warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL")

try:
    import tinytuya
except ImportError:  # pragma: no cover - dry-run mode can run without it.
    tinytuya = None


API_BASE_URL = "https://v3.football.api-sports.io"
FOOTBALL_DATA_BASE_URL = "https://api.football-data.org/v4"
ESPN_SITE_API_BASE_URL = "https://site.api.espn.com/apis/site/v2"
WORLD_CUP_LEAGUE_ID = "1"
WORLD_CUP_COMPETITION_CODE = "WC"
ESPN_SPORT = "soccer"
ESPN_WORLD_CUP_LEAGUE = "fifa.world"
ESPN_WORLD_CUP_DATES = "20260611-20260719"
WORLD_CUP_SEASON = "2026"
DEFAULT_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
DEFAULT_COMMAND_DIR = Path(__file__).resolve().parents[1] / "world-cup" / "commands"
DEFAULT_PROVIDER = "espn"

DP_POWER = "20"
DP_MODE = "21"
DP_COLOR = "24"
RESTORE_DPS = {"20", "21", "22", "23", "24", "25", "26"}

GOAL_DETAILS = {"Normal Goal", "Own Goal", "Penalty"}
NON_GOAL_DETAILS = {"Missed Penalty"}
LIVE_STATUSES = {"1H", "HT", "2H", "ET", "BT", "P", "SUSP", "INT", "LIVE"}

VERTICAL_LAYOUT_ENV = "GOAL_LIGHT_VERTICAL_LAYOUT"
DRY_RUN_VERTICAL_LAYOUT = ("dry-top", "dry-middle", "dry-bottom")
POSITION_NAMES = ("top", "middle", "bottom")


FLAG_PALETTES: dict[str, list[tuple[int, int, int]]] = {
    "algeria": [(0, 98, 51), (255, 255, 255), (210, 16, 52)],
    "argentina": [(116, 172, 223), (255, 255, 255), (246, 180, 14)],
    "australia": [(1, 33, 105), (255, 255, 255), (0, 82, 147)],
    "austria": [(237, 41, 57), (255, 255, 255)],
    "belgium": [(0, 0, 0), (253, 218, 36), (239, 51, 64)],
    "brazil": [(0, 156, 59), (255, 223, 0), (0, 39, 118)],
    "canada": [(255, 0, 0), (255, 255, 255)],
    "chile": [(213, 43, 30), (255, 255, 255), (0, 57, 166)],
    "colombia": [(252, 209, 22), (0, 56, 147), (206, 17, 38)],
    "costa rica": [(0, 43, 127), (255, 255, 255), (206, 17, 38)],
    "croatia": [(255, 255, 255), (255, 0, 0), (23, 23, 150)],
    "denmark": [(198, 12, 48), (255, 255, 255)],
    "ecuador": [(255, 221, 0), (3, 78, 162), (237, 28, 36)],
    "egypt": [(206, 17, 38), (255, 255, 255), (0, 0, 0)],
    "england": [(255, 255, 255), (200, 16, 46)],
    "france": [(0, 35, 149), (255, 255, 255), (237, 41, 57)],
    "germany": [(0, 0, 0), (221, 0, 0), (255, 206, 0)],
    "ghana": [(206, 17, 38), (252, 209, 22), (0, 107, 63)],
    "greece": [(13, 94, 175), (255, 255, 255)],
    "iran": [(35, 159, 64), (255, 255, 255), (218, 0, 0)],
    "italy": [(0, 146, 70), (255, 255, 255), (206, 43, 55)],
    "ivory coast": [(247, 127, 0), (255, 255, 255), (0, 158, 96)],
    "cote d'ivoire": [(247, 127, 0), (255, 255, 255), (0, 158, 96)],
    "japan": [(255, 255, 255), (188, 0, 45)],
    "mexico": [(0, 104, 71), (255, 255, 255), (206, 17, 38)],
    "morocco": [(193, 39, 45), (0, 98, 51)],
    "netherlands": [(174, 28, 40), (255, 255, 255), (33, 70, 139)],
    "new zealand": [(1, 33, 105), (255, 255, 255), (204, 20, 43)],
    "nigeria": [(0, 135, 81), (255, 255, 255)],
    "norway": [(186, 12, 47), (255, 255, 255), (0, 32, 91)],
    "panama": [(255, 255, 255), (0, 82, 156), (210, 16, 52)],
    "paraguay": [(213, 43, 30), (255, 255, 255), (0, 56, 168)],
    "peru": [(217, 16, 35), (255, 255, 255)],
    "poland": [(255, 255, 255), (220, 20, 60)],
    "portugal": [(0, 102, 0), (255, 0, 0), (255, 204, 0)],
    "qatar": [(141, 27, 61), (255, 255, 255)],
    "saudi arabia": [(0, 108, 53), (255, 255, 255)],
    "scotland": [(0, 94, 184), (255, 255, 255)],
    "senegal": [(0, 133, 63), (253, 239, 66), (227, 27, 35)],
    "serbia": [(199, 54, 59), (12, 64, 118), (255, 255, 255)],
    "south africa": [(0, 119, 73), (255, 184, 28), (0, 20, 137), (222, 56, 49)],
    "south korea": [(255, 255, 255), (205, 46, 58), (0, 71, 160)],
    "korea republic": [(255, 255, 255), (205, 46, 58), (0, 71, 160)],
    "spain": [(170, 21, 27), (241, 191, 0)],
    "sweden": [(0, 106, 167), (254, 204, 0)],
    "switzerland": [(218, 41, 28), (255, 255, 255)],
    "tunisia": [(231, 0, 19), (255, 255, 255)],
    "turkey": [(227, 10, 23), (255, 255, 255)],
    "ukraine": [(0, 87, 184), (255, 221, 0)],
    "united states": [(178, 34, 52), (255, 255, 255), (60, 59, 110)],
    "usa": [(178, 34, 52), (255, 255, 255), (60, 59, 110)],
    "uruguay": [(0, 56, 168), (255, 255, 255), (252, 209, 22)],
    "wales": [(255, 255, 255), (0, 176, 80), (200, 16, 46)],
}

FLAG_STACKS: dict[str, list[tuple[int, int, int]]] = {
    "algeria": [(0, 98, 51), (255, 255, 255), (210, 16, 52)],
    "argentina": [(116, 172, 223), (255, 255, 255), (116, 172, 223)],
    "australia": [(1, 33, 105), (255, 255, 255), (204, 20, 43)],
    "austria": [(237, 41, 57), (255, 255, 255), (237, 41, 57)],
    "belgium": [(0, 0, 0), (253, 218, 36), (239, 51, 64)],
    "brazil": [(0, 156, 59), (255, 223, 0), (0, 39, 118)],
    "canada": [(255, 0, 0), (255, 255, 255), (255, 0, 0)],
    "chile": [(0, 57, 166), (255, 255, 255), (213, 43, 30)],
    "colombia": [(252, 209, 22), (0, 56, 147), (206, 17, 38)],
    "costa rica": [(0, 43, 127), (206, 17, 38), (0, 43, 127)],
    "croatia": [(255, 0, 0), (255, 255, 255), (23, 23, 150)],
    "denmark": [(198, 12, 48), (255, 255, 255), (198, 12, 48)],
    "ecuador": [(255, 221, 0), (3, 78, 162), (237, 28, 36)],
    "egypt": [(206, 17, 38), (255, 255, 255), (0, 0, 0)],
    "england": [(255, 255, 255), (200, 16, 46), (255, 255, 255)],
    "france": [(0, 35, 149), (255, 255, 255), (237, 41, 57)],
    "germany": [(0, 0, 0), (221, 0, 0), (255, 206, 0)],
    "ghana": [(206, 17, 38), (252, 209, 22), (0, 107, 63)],
    "greece": [(13, 94, 175), (255, 255, 255), (13, 94, 175)],
    "iran": [(35, 159, 64), (255, 255, 255), (218, 0, 0)],
    "italy": [(0, 146, 70), (255, 255, 255), (206, 43, 55)],
    "ivory coast": [(247, 127, 0), (255, 255, 255), (0, 158, 96)],
    "cote d'ivoire": [(247, 127, 0), (255, 255, 255), (0, 158, 96)],
    "japan": [(255, 255, 255), (188, 0, 45), (255, 255, 255)],
    "mexico": [(0, 104, 71), (255, 255, 255), (206, 17, 38)],
    "morocco": [(193, 39, 45), (0, 98, 51), (193, 39, 45)],
    "netherlands": [(174, 28, 40), (255, 255, 255), (33, 70, 139)],
    "new zealand": [(1, 33, 105), (255, 255, 255), (204, 20, 43)],
    "nigeria": [(0, 135, 81), (255, 255, 255), (0, 135, 81)],
    "norway": [(186, 12, 47), (255, 255, 255), (0, 32, 91)],
    "panama": [(255, 255, 255), (0, 82, 156), (210, 16, 52)],
    "paraguay": [(213, 43, 30), (255, 255, 255), (0, 56, 168)],
    "peru": [(217, 16, 35), (255, 255, 255), (217, 16, 35)],
    "poland": [(255, 255, 255), (255, 255, 255), (220, 20, 60)],
    "portugal": [(0, 102, 0), (255, 204, 0), (255, 0, 0)],
    "qatar": [(141, 27, 61), (255, 255, 255), (141, 27, 61)],
    "saudi arabia": [(0, 108, 53), (255, 255, 255), (0, 108, 53)],
    "scotland": [(0, 94, 184), (255, 255, 255), (0, 94, 184)],
    "senegal": [(0, 133, 63), (253, 239, 66), (227, 27, 35)],
    "serbia": [(199, 54, 59), (12, 64, 118), (255, 255, 255)],
    "south africa": [(222, 56, 49), (0, 119, 73), (0, 20, 137)],
    "south korea": [(255, 255, 255), (205, 46, 58), (0, 71, 160)],
    "korea republic": [(255, 255, 255), (205, 46, 58), (0, 71, 160)],
    "spain": [(170, 21, 27), (241, 191, 0), (170, 21, 27)],
    "sweden": [(0, 106, 167), (254, 204, 0), (0, 106, 167)],
    "switzerland": [(218, 41, 28), (255, 255, 255), (218, 41, 28)],
    "tunisia": [(231, 0, 19), (255, 255, 255), (231, 0, 19)],
    "turkey": [(227, 10, 23), (255, 255, 255), (227, 10, 23)],
    "ukraine": [(0, 87, 184), (0, 87, 184), (255, 221, 0)],
    "united states": [(178, 34, 52), (255, 255, 255), (60, 59, 110)],
    "usa": [(178, 34, 52), (255, 255, 255), (60, 59, 110)],
    "uruguay": [(0, 56, 168), (255, 255, 255), (0, 56, 168)],
    "wales": [(255, 255, 255), (200, 16, 46), (0, 176, 80)],
}

FLAG_ACCENTS: dict[str, dict[int, tuple[int, int, int]]] = {
    "argentina": {1: (246, 180, 14)},
    "costa rica": {1: (255, 255, 255)},
    "croatia": {1: (255, 0, 0)},
    "mexico": {1: (196, 154, 87)},
    "paraguay": {1: (252, 209, 22)},
    "peru": {1: (214, 168, 63)},
    "portugal": {1: (255, 204, 0)},
    "spain": {1: (198, 0, 43)},
    "uruguay": {1: (252, 209, 22)},
}

FALLBACK_PALETTE = [(255, 255, 255), (255, 215, 0)]
FALLBACK_STACK = [(255, 255, 255), (255, 215, 0), (255, 255, 255)]


@dataclass
class Target:
    name: str
    device_id: str
    ip: str
    version: str
    bulb: Any


@dataclass(frozen=True)
class Team:
    id: int | None
    name: str


@dataclass(frozen=True)
class FixtureContext:
    id: int
    home: Team | None = None
    away: Team | None = None


@dataclass(frozen=True)
class FixtureSnapshot:
    id: int
    date: str
    status: str
    home: Team | None = None
    away: Team | None = None
    home_score: int | None = None
    away_score: int | None = None
    league: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GoalEvent:
    key: str
    fixture_id: int
    team: Team
    minute: str
    player: str
    detail: str
    raw: dict[str, Any]


@dataclass(frozen=True)
class FixturePoll:
    context: FixtureContext
    goals: list[GoalEvent]
    change_keys: set[str]


class MatchProvider(Protocol):
    name: str

    def fixtures_for_date(self, date: str) -> list[FixtureSnapshot]:
        ...

    def live_fixtures(self) -> list[FixtureSnapshot]:
        ...

    def poll_fixture(self, fixture_id: int, own_goal_mode: str) -> FixturePoll:
        ...


class ApiFootballClient:
    def __init__(self, api_key: str, base_url: str = API_BASE_URL, timeout: float = 10.0) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def get(self, endpoint: str, params: dict[str, str]) -> list[dict[str, Any]]:
        query = urllib.parse.urlencode(params)
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        if query:
            url = f"{url}?{query}"
        request = urllib.request.Request(
            url,
            headers={
                "x-apisports-key": self.api_key,
                "Accept": "application/json",
                "User-Agent": "linda-smart-goal-lights/1.0",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"API-Football HTTP {exc.code}: {body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"API-Football network error: {exc.reason}") from exc

        errors = payload.get("errors")
        if errors:
            raise RuntimeError(f"API-Football returned errors: {errors}")

        response_data = payload.get("response", [])
        if not isinstance(response_data, list):
            raise RuntimeError(f"Unexpected API-Football response shape: {payload}")
        return response_data

    def fixtures_for_date(self, date: str, league: str, season: str) -> list[dict[str, Any]]:
        return self.get("fixtures", {"date": date, "league": league, "season": season})

    def live_fixtures(self, league: str) -> list[dict[str, Any]]:
        return self.get("fixtures", {"live": league})

    def fixture(self, fixture_id: int) -> dict[str, Any] | None:
        fixtures = self.get("fixtures", {"id": str(fixture_id)})
        return fixtures[0] if fixtures else None

    def events(self, fixture_id: int) -> list[dict[str, Any]]:
        return self.get("fixtures/events", {"fixture": str(fixture_id)})


class FootballDataClient:
    def __init__(self, api_key: str, base_url: str = FOOTBALL_DATA_BASE_URL, timeout: float = 10.0) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def get(self, endpoint: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        query = urllib.parse.urlencode(params or {})
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        if query:
            url = f"{url}?{query}"
        request = urllib.request.Request(
            url,
            headers={
                "X-Auth-Token": self.api_key,
                "Accept": "application/json",
                "User-Agent": "linda-smart-goal-lights/1.0",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"football-data HTTP {exc.code}: {body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"football-data network error: {exc.reason}") from exc

        if not isinstance(payload, dict):
            raise RuntimeError(f"Unexpected football-data response shape: {payload}")
        return payload

    def competition_matches(
        self,
        competition: str,
        *,
        season: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {
            key: value
            for key, value in {
                "season": season,
                "dateFrom": date_from,
                "dateTo": date_to,
                "status": status,
            }.items()
            if value
        }
        payload = self.get(f"competitions/{competition}/matches", params)
        matches = payload.get("matches", [])
        if not isinstance(matches, list):
            raise RuntimeError(f"Unexpected football-data matches shape: {payload}")
        return matches

    def live_matches(self, competition: str) -> list[dict[str, Any]]:
        payload = self.get("matches", {"competitions": competition, "status": "LIVE"})
        matches = payload.get("matches", [])
        if not isinstance(matches, list):
            raise RuntimeError(f"Unexpected football-data live matches shape: {payload}")
        return matches

    def match(self, match_id: int) -> dict[str, Any] | None:
        payload = self.get(f"matches/{match_id}")
        match = payload.get("match") or payload
        if not isinstance(match, dict):
            raise RuntimeError(f"Unexpected football-data match shape: {payload}")
        return match


class EspnClient:
    def __init__(
        self,
        *,
        base_url: str = ESPN_SITE_API_BASE_URL,
        sport: str = ESPN_SPORT,
        league: str = ESPN_WORLD_CUP_LEAGUE,
        timeout: float = 10.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.sport = sport
        self.league = league
        self.timeout = timeout

    def get(self, resource: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        query = urllib.parse.urlencode(params or {})
        url = f"{self.base_url}/sports/{self.sport}/{self.league}/{resource.lstrip('/')}"
        if query:
            url = f"{url}?{query}"
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "linda-smart-goal-lights/1.0",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"ESPN HTTP {exc.code}: {body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"ESPN network error: {exc.reason}") from exc

        if not isinstance(payload, dict):
            raise RuntimeError(f"Unexpected ESPN response shape: {payload}")
        return payload

    def scoreboard(self, dates: str, *, limit: int = 200) -> list[dict[str, Any]]:
        payload = self.get("scoreboard", {"dates": dates, "limit": str(limit)})
        events = payload.get("events", [])
        if not isinstance(events, list):
            raise RuntimeError(f"Unexpected ESPN scoreboard shape: {payload}")
        return events

    def summary(self, event_id: int) -> dict[str, Any]:
        return self.get("summary", {"event": str(event_id)})


class GoalLightController:
    def __init__(
        self,
        targets: list[Target],
        *,
        brightness: int,
        cycles: int,
        delay: float,
        stagger: float,
        hold_seconds: float,
        flutter_effect: str,
        flutter_depth: float,
        flutter_frame_seconds: float,
        hue_flutter_degrees: float,
        hue_flutter_period_seconds: float,
        impact_strobe_pulses: int,
        impact_strobe_mode: str,
        impact_strobe_stagger: float,
        impact_strobe_depth: float,
        impact_strobe_frame_seconds: float,
        mixed_warm_blue_scale: float,
        debug_frames: bool,
        celebration_mode: str,
        nowait: bool,
        finish: str,
        dry_run: bool,
    ) -> None:
        self.targets = targets
        self.brightness = brightness
        self.cycles = cycles
        self.delay = delay
        self.stagger = stagger
        self.hold_seconds = hold_seconds
        self.flutter_effect = flutter_effect
        self.flutter_depth = max(0.0, min(0.9, flutter_depth))
        self.flutter_frame_seconds = max(0.05, flutter_frame_seconds)
        self.hue_flutter_degrees = max(0.0, hue_flutter_degrees)
        self.hue_flutter_period_seconds = max(0.5, hue_flutter_period_seconds)
        self.impact_strobe_pulses = max(0, impact_strobe_pulses)
        self.impact_strobe_mode = impact_strobe_mode
        self.impact_strobe_stagger = max(0.0, impact_strobe_stagger)
        self.impact_strobe_depth = max(0.0, min(0.95, impact_strobe_depth))
        self.impact_strobe_frame_seconds = max(0.04, impact_strobe_frame_seconds)
        self.mixed_warm_blue_scale = max(0.0, min(1.0, mixed_warm_blue_scale))
        self.debug_frames = debug_frames
        self.celebration_mode = celebration_mode
        self.nowait = nowait
        self.finish = finish
        self.dry_run = dry_run

    def celebrate(self, event: GoalEvent) -> None:
        palette = palette_for_team(event.team.name)
        stack = flag_stack_for_team(event.team.name)
        accents = flag_accents_for_team(event.team.name)
        display_colors = stack if self.celebration_mode == "flag" else palette
        colors = (
            flag_stack_label(display_colors, accents)
            if self.celebration_mode == "flag"
            else ", ".join(color_label(color) for color in display_colors)
        )
        print(
            f"GOAL {event.minute} {event.team.name}: {event.player or 'unknown player'} "
            f"({event.detail}) -> {self.celebration_mode} {colors}",
            flush=True,
        )

        if self.dry_run:
            dry_colors = stack if self.celebration_mode == "flag" else palette
            for target_index, target in enumerate(self.targets or dry_run_targets()):
                color = dry_colors[target_index % len(dry_colors)]
                label = POSITION_NAMES[target_index] if target_index < len(POSITION_NAMES) else f"lamp {target_index + 1}"
                accent = accents.get(target_index % len(dry_colors)) if self.celebration_mode == "flag" else None
                print(f"  dry-run {label}: {target.name} -> {stripe_label(color, accent)}")
            if self.celebration_mode == "flag" and self.flutter_depth > 0 and self.hold_seconds > 0:
                low = int(self.brightness * (1.0 - self.flutter_depth))
                print(
                    f"  dry-run brightness flutter: brightness {low}-{self.brightness}, "
                    f"frame {self.flutter_frame_seconds:.2f}s, hold {self.hold_seconds:.1f}s"
                )
            if self.celebration_mode == "flag" and self.uses_hue_flutter() and self.hold_seconds > 0:
                print(
                    f"  dry-run hue flutter: +/-{self.hue_flutter_degrees:.1f}deg, "
                    f"period {self.hue_flutter_period_seconds:.1f}s, "
                    f"frame {self.flutter_frame_seconds:.2f}s, hold {self.hold_seconds:.1f}s"
                )
            if (
                self.celebration_mode == "flag"
                and accents
                and self.flutter_effect != "none"
                and self.hold_seconds > 0
            ):
                print(
                    f"  dry-run accent blend: brightness {self.brightness}, "
                    f"frame {self.flutter_frame_seconds:.2f}s, hold {self.hold_seconds:.1f}s"
                )
            if self.celebration_mode == "flag" and self.impact_strobe_pulses > 0:
                low = int(self.brightness * (1.0 - self.impact_strobe_depth))
                if self.impact_strobe_mode == "power":
                    print(
                        f"  dry-run impact strobe: {self.impact_strobe_pulses} power pulse(s), "
                        f"on brightness {self.brightness}, frame {self.impact_strobe_frame_seconds:.2f}s"
                    )
                else:
                    print(
                        f"  dry-run impact strobe: {self.impact_strobe_pulses} brightness pulse(s), "
                        f"brightness {low}-{self.brightness}, frame {self.impact_strobe_frame_seconds:.2f}s"
                    )
            if self.mixed_warm_blue_scale != 1.0:
                print(f"  dry-run calibration: mixed warm blue scale {self.mixed_warm_blue_scale:.2f}")
            return

        initial_states = {}
        if self.finish == "restore":
            initial_states = capture_states(self.targets, debug=self.debug_frames)
            missing_restore_targets = [
                target for target in self.targets if target.device_id not in initial_states
            ]
            if missing_restore_targets:
                missing = ", ".join(f"{target.name} ({target.ip})" for target in missing_restore_targets)
                raise RuntimeError(f"Could not capture restore state for: {missing}. Aborting before changing lights.")

        try:
            if self.celebration_mode == "flag":
                self._show_flag_stack(stack, accents)
            else:
                self._run_animation(palette)
        finally:
            if self.finish == "restore":
                restore(self.targets, initial_states, debug=self.debug_frames, fetch_before=True)
            elif self.finish == "off":
                turn_off(self.targets)

    def _show_flag_stack(
        self,
        stack: list[tuple[int, int, int]],
        accents: dict[int, tuple[int, int, int]],
    ) -> None:
        if self.impact_strobe_pulses > 0:
            self._run_impact_strobe(stack, accents)

        should_animate = self.hold_seconds > 0 and (
            self.uses_brightness_flutter()
            or self.uses_hue_flutter()
            or (bool(accents) and self.flutter_effect != "none")
        )
        if not should_animate:
            self._send_flag_frame(stack, accents, 0, {}, stage="static")
            if self.hold_seconds > 0:
                time.sleep(self.hold_seconds)
            return

        frame_count = max(1, int(math.ceil(self.hold_seconds / self.flutter_frame_seconds)))
        started_at = time.monotonic()
        last_sent: dict[int, tuple[tuple[int, int, int], int]] = {}
        for frame in range(frame_count):
            elapsed_seconds = time.monotonic() - started_at
            self._send_flag_frame(stack, accents, frame, last_sent, elapsed_seconds=elapsed_seconds, stage="flutter")
            next_frame_at = started_at + ((frame + 1) * self.flutter_frame_seconds)
            time.sleep(max(0.0, next_frame_at - time.monotonic()))

    def _run_impact_strobe(
        self,
        stack: list[tuple[int, int, int]],
        accents: dict[int, tuple[int, int, int]],
    ) -> None:
        low_brightness = max(10, int(self.brightness * (1.0 - self.impact_strobe_depth)))
        last_sent: dict[int, tuple[tuple[int, int, int], int]] = {}
        for pulse in range(self.impact_strobe_pulses):
            self._send_flag_frame(
                stack,
                accents,
                0,
                last_sent,
                brightness_override=self.brightness,
                stage=f"impact-{pulse + 1}-high",
                freeze_motion=True,
                frame_stagger=self.impact_strobe_stagger,
            )
            time.sleep(self.impact_strobe_frame_seconds)
            if self.impact_strobe_mode == "power":
                self._send_power_frame(False, stage=f"impact-{pulse + 1}-off")
                last_sent.clear()
            else:
                self._send_flag_frame(
                    stack,
                    accents,
                    0,
                    last_sent,
                    brightness_override=low_brightness,
                    stage=f"impact-{pulse + 1}-low",
                    freeze_motion=True,
                    frame_stagger=self.impact_strobe_stagger,
                )
            time.sleep(self.impact_strobe_frame_seconds)
        self._send_flag_frame(
            stack,
            accents,
            0,
            last_sent,
            brightness_override=self.brightness,
            stage="impact-final-high",
            freeze_motion=True,
            frame_stagger=self.impact_strobe_stagger,
        )

    def _send_power_frame(self, power: bool, *, stage: str) -> None:
        for target_index, target in enumerate(self.targets):
            self.debug_power_frame(stage=stage, target_index=target_index, target=target, power=power)
            target.bulb.set_multiple_values({DP_POWER: power}, nowait=self.nowait)
            if self.impact_strobe_stagger > 0 and target_index < len(self.targets) - 1:
                time.sleep(self.impact_strobe_stagger)

    def _send_flag_frame(
        self,
        stack: list[tuple[int, int, int]],
        accents: dict[int, tuple[int, int, int]],
        frame: int,
        last_sent: dict[int, tuple[tuple[int, int, int], int]],
        brightness_override: int | None = None,
        elapsed_seconds: float | None = None,
        stage: str = "frame",
        freeze_motion: bool = False,
        frame_stagger: float | None = None,
    ) -> None:
        effective_stagger = self.stagger if frame_stagger is None else frame_stagger
        for target_index, target in enumerate(self.targets):
            stripe_index = target_index % len(stack)
            base_color = stack[stripe_index]
            accent_color = accents.get(stripe_index)
            stripe_rgb = stripe_color(base_color, accent_color, 0 if freeze_motion else frame, None if freeze_motion else elapsed_seconds)
            hue_shift = (
                flutter_hue_degrees(
                    self.hue_flutter_degrees,
                    elapsed_seconds if elapsed_seconds is not None else frame * self.flutter_frame_seconds,
                    target_index,
                    self.hue_flutter_period_seconds,
                )
                if self.uses_hue_flutter() and brightness_override is None and not freeze_motion
                else 0.0
            )
            hue_rgb = hue_flutter_color(stripe_rgb, hue_shift)
            color = calibrate_color(hue_rgb, self.mixed_warm_blue_scale)
            brightness = (
                brightness_override
                if brightness_override is not None
                else flutter_brightness(self.brightness, self.flutter_depth, frame, target_index)
                if self.uses_brightness_flutter()
                else self.brightness
            )
            signature = (color, 0 if is_black(color) else brightness)
            payload = (
                "off"
                if is_black(color)
                else rgb_to_tuya_hsv16(*color, brightness=brightness)
            )
            self.debug_frame(
                stage=stage,
                target_index=target_index,
                target=target,
                base_color=base_color,
                accent_color=accent_color,
                stripe_color=stripe_rgb,
                hue_shift=hue_shift,
                hue_color=hue_rgb,
                calibrated_color=color,
                brightness=brightness,
                payload=payload,
                skipped=last_sent.get(target_index) == signature,
            )
            if last_sent.get(target_index) == signature:
                continue
            set_color(target, color, brightness, self.nowait)
            last_sent[target_index] = signature
            if effective_stagger > 0 and target_index < len(self.targets) - 1:
                time.sleep(effective_stagger)

    def uses_brightness_flutter(self) -> bool:
        return self.flutter_effect in {"brightness", "both"} and self.flutter_depth > 0

    def uses_hue_flutter(self) -> bool:
        return self.flutter_effect in {"hue", "both"} and self.hue_flutter_degrees > 0

    def debug_frame(
        self,
        *,
        stage: str,
        target_index: int,
        target: Target,
        base_color: tuple[int, int, int],
        accent_color: tuple[int, int, int] | None,
        stripe_color: tuple[int, int, int],
        hue_shift: float,
        hue_color: tuple[int, int, int],
        calibrated_color: tuple[int, int, int],
        brightness: int,
        payload: str,
        skipped: bool,
    ) -> None:
        if not self.debug_frames:
            return
        position = POSITION_NAMES[target_index] if target_index < len(POSITION_NAMES) else f"lamp {target_index + 1}"
        accent = color_label(accent_color) if accent_color else "none"
        print(
            "DEBUG frame "
            f"stage={stage} pos={position} ip={target.ip} "
            f"base={color_label(base_color)} accent={accent} "
            f"stripe={color_label(stripe_color)} hue_shift={hue_shift:.2f} "
            f"hue_rgb={color_label(hue_color)} calibrated={color_label(calibrated_color)} "
            f"brightness={brightness} payload={payload} skipped={skipped}",
            flush=True,
        )

    def debug_power_frame(
        self,
        *,
        stage: str,
        target_index: int,
        target: Target,
        power: bool,
    ) -> None:
        if not self.debug_frames:
            return
        position = POSITION_NAMES[target_index] if target_index < len(POSITION_NAMES) else f"lamp {target_index + 1}"
        print(
            "DEBUG power "
            f"stage={stage} pos={position} ip={target.ip} power={power} payload={{'{DP_POWER}': {power}}}",
            flush=True,
        )

    def _run_animation(self, palette: list[tuple[int, int, int]]) -> None:
        for cycle in range(self.cycles):
            for frame in range(max(len(palette), len(self.targets))):
                for target_index, target in enumerate(self.targets):
                    color = palette[(frame + target_index + cycle) % len(palette)]
                    set_color(target, color, self.brightness, self.nowait)
                    if self.stagger > 0 and target_index < len(self.targets) - 1:
                        time.sleep(self.stagger)
                if self.delay > 0:
                    time.sleep(self.delay)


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


def parse_selector_list(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


def device_selectors(device: dict[str, Any]) -> set[str]:
    return {
        str(value)
        for value in (device.get("id"), device.get("ip"), device.get("name"))
        if value
    }


def vertical_layout_selectors(args: argparse.Namespace) -> tuple[str, ...]:
    explicit = getattr(args, "vertical_layout", None)
    return parse_selector_list(explicit or os.getenv(VERTICAL_LAYOUT_ENV))


def order_devices(devices: list[dict[str, Any]], layout: str, vertical_layout: tuple[str, ...]) -> list[dict[str, Any]]:
    if layout == "devices-json":
        return devices

    if not vertical_layout:
        return devices

    layout_index = {selector: index for index, selector in enumerate(vertical_layout)}
    original_index = {id(device): index for index, device in enumerate(devices)}
    return sorted(
        devices,
        key=lambda device: (
            min((layout_index.get(selector, len(layout_index)) for selector in device_selectors(device)), default=len(layout_index)),
            original_index[id(device)],
        ),
    )


def make_target(device: dict[str, Any]) -> Target:
    if tinytuya is None:
        raise SystemExit("tinytuya is not installed. Install requirements or use --dry-run.")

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


def dry_run_targets() -> list[Target]:
    return [
        Target(name="Top lamp", device_id="dry-1", ip=DRY_RUN_VERTICAL_LAYOUT[0], version="3.5", bulb=None),
        Target(name="Middle lamp", device_id="dry-2", ip=DRY_RUN_VERTICAL_LAYOUT[1], version="3.5", bulb=None),
        Target(name="Bottom lamp", device_id="dry-3", ip=DRY_RUN_VERTICAL_LAYOUT[2], version="3.5", bulb=None),
    ]


def rgb_to_tuya_hsv16(red: int, green: int, blue: int, brightness: int) -> str:
    h, s, _ = colorsys.rgb_to_hsv(red / 255.0, green / 255.0, blue / 255.0)
    hue = int(round(h * 360)) % 360
    sat = int(round(s * 1000))
    val = max(10, min(1000, int(brightness)))
    return f"{hue:04x}{sat:04x}{val:04x}"


def rgb_to_hex(color: tuple[int, int, int]) -> str:
    return f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}"


def is_black(color: tuple[int, int, int]) -> bool:
    return max(color) <= 5


def color_label(color: tuple[int, int, int]) -> str:
    if is_black(color):
        return "#000000/off"
    return rgb_to_hex(color)


def stripe_label(base: tuple[int, int, int], accent: tuple[int, int, int] | None = None) -> str:
    if not accent:
        return color_label(base)
    return f"{color_label(base)}/{color_label(accent)}"


def flag_stack_label(
    stack: list[tuple[int, int, int]],
    accents: dict[int, tuple[int, int, int]],
) -> str:
    labels = []
    for index, color in enumerate(stack):
        labels.append(stripe_label(color, accents.get(index)))
    return ", ".join(labels)


def stripe_color(
    base: tuple[int, int, int],
    accent: tuple[int, int, int] | None,
    frame: int,
    elapsed_seconds: float | None = None,
) -> tuple[int, int, int]:
    if not accent:
        return base
    time_value = elapsed_seconds if elapsed_seconds is not None else frame * 0.10
    mix = 0.25 + (0.5 * ((math.sin(((time_value / 3.2) * math.tau) - 0.8) + 1.0) / 2.0))
    return blend_colors(base, accent, mix)


def blend_colors(
    a: tuple[int, int, int],
    b: tuple[int, int, int],
    mix: float,
) -> tuple[int, int, int]:
    mix = max(0.0, min(1.0, mix))
    return tuple(int(round((a[index] * (1.0 - mix)) + (b[index] * mix))) for index in range(3))  # type: ignore[return-value]


def hue_flutter_color(color: tuple[int, int, int], shift_degrees: float) -> tuple[int, int, int]:
    if shift_degrees == 0 or is_black(color):
        return color
    h, s, v = colorsys.rgb_to_hsv(color[0] / 255.0, color[1] / 255.0, color[2] / 255.0)
    if s < 0.08:
        return color
    shifted_hue = (h + (shift_degrees / 360.0)) % 1.0
    r, g, b = colorsys.hsv_to_rgb(shifted_hue, s, v)
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def calibrate_color(color: tuple[int, int, int], mixed_warm_blue_scale: float) -> tuple[int, int, int]:
    if mixed_warm_blue_scale >= 0.999 or is_black(color):
        return color

    red, green, blue = color
    if red <= 0 or blue <= 0:
        return color

    channel_spread = max(color) - min(color)
    if channel_spread < 35:
        return color

    red_is_dominant = red >= green and red >= blue
    yellow_or_orange_mix = red > 0 and green > 0 and red >= blue and green >= blue
    if not (red_is_dominant or yellow_or_orange_mix):
        return color

    corrected_blue = int(round(blue * mixed_warm_blue_scale))
    return (red, green, corrected_blue)


def flutter_hue_degrees(
    max_degrees: float,
    elapsed_seconds: float,
    target_index: int,
    period_seconds: float,
) -> float:
    if max_degrees <= 0:
        return 0.0
    return max_degrees * math.sin(((elapsed_seconds / period_seconds) * math.tau) + (target_index * 0.9))


def flutter_brightness(base_brightness: int, depth: float, frame: int, target_index: int) -> int:
    if depth <= 0:
        return base_brightness
    wave = (math.sin((frame * 0.95) + (target_index * 1.35)) + 1.0) / 2.0
    multiplier = 1.0 - depth + (depth * wave)
    return max(10, min(1000, int(round(base_brightness * multiplier))))


def set_color(target: Target, rgb: tuple[int, int, int], brightness: int, nowait: bool) -> None:
    if is_black(rgb):
        target.bulb.set_multiple_values({DP_POWER: False}, nowait=nowait)
        return

    target.bulb.set_multiple_values(
        {
            DP_POWER: True,
            DP_MODE: "colour",
            DP_COLOR: rgb_to_tuya_hsv16(*rgb, brightness=brightness),
        },
        nowait=nowait,
    )


def status_dps(target: Target) -> dict[str, Any]:
    status = target.bulb.status()
    dps = status.get("dps", {}) if isinstance(status, dict) else {}
    if not dps:
        raise RuntimeError(f"No DPS returned by {target.ip}: {status}")
    return {str(k): v for k, v in dps.items()}


def capture_states(targets: list[Target], *, debug: bool = False) -> dict[str, dict[str, Any]]:
    states = {}
    for index, target in enumerate(targets):
        try:
            states[target.device_id] = status_dps(target)
            debug_restore_state("capture", index, target, states[target.device_id], debug=debug)
        except Exception as exc:
            print(f"Warning: could not capture state for {target.name} ({target.ip}): {exc}", file=sys.stderr)
    return states


def restore(
    targets: list[Target],
    states: dict[str, dict[str, Any]],
    *,
    debug: bool = False,
    fetch_before: bool = True,
) -> None:
    for index, target in enumerate(targets):
        dps = states.get(target.device_id)
        if not dps:
            print(f"Warning: no captured restore state for {target.name} ({target.ip}); leaving as-is", file=sys.stderr)
            continue

        if fetch_before:
            try:
                debug_restore_state("before-restore", index, target, status_dps(target), debug=debug)
            except Exception as exc:
                print(f"Warning: could not fetch pre-restore state for {target.name} ({target.ip}): {exc}", file=sys.stderr)

        values = {dp: dps[dp] for dp in RESTORE_DPS if dp in dps}
        if values:
            try:
                debug_restore_apply(index, target, values, debug=debug)
                target.bulb.set_multiple_values(values)
                if debug:
                    try:
                        debug_restore_state("after-restore", index, target, status_dps(target), debug=debug)
                    except Exception as exc:
                        print(f"Warning: could not fetch post-restore state for {target.name} ({target.ip}): {exc}", file=sys.stderr)
            except Exception as exc:
                print(f"Warning: could not restore {target.name} ({target.ip}): {exc}", file=sys.stderr)
        else:
            print(f"Warning: captured restore state had no restorable DPS for {target.name} ({target.ip})", file=sys.stderr)


def debug_restore_state(stage: str, target_index: int, target: Target, dps: dict[str, Any], *, debug: bool) -> None:
    if not debug:
        return
    position = POSITION_NAMES[target_index] if target_index < len(POSITION_NAMES) else f"lamp {target_index + 1}"
    restorable = {dp: dps.get(dp) for dp in sorted(RESTORE_DPS) if dp in dps}
    print(
        f"DEBUG restore stage={stage} pos={position} ip={target.ip} dps={json.dumps(restorable, sort_keys=True)}",
        flush=True,
    )


def debug_restore_apply(target_index: int, target: Target, values: dict[str, Any], *, debug: bool) -> None:
    if not debug:
        return
    position = POSITION_NAMES[target_index] if target_index < len(POSITION_NAMES) else f"lamp {target_index + 1}"
    print(
        f"DEBUG restore stage=apply pos={position} ip={target.ip} values={json.dumps(values, sort_keys=True)}",
        flush=True,
    )


def turn_off(targets: list[Target]) -> None:
    for target in targets:
        try:
            target.bulb.set_value(DP_POWER, False)
        except Exception as exc:
            print(f"Warning: could not turn off {target.name} ({target.ip}): {exc}", file=sys.stderr)


def normalize_team_name(name: str) -> str:
    return " ".join(name.lower().replace("&", "and").split())


def palette_for_team(team_name: str) -> list[tuple[int, int, int]]:
    normalized = normalize_team_name(team_name)
    return FLAG_PALETTES.get(normalized, FALLBACK_PALETTE)


def flag_stack_for_team(team_name: str) -> list[tuple[int, int, int]]:
    normalized = normalize_team_name(team_name)
    if normalized in FLAG_STACKS:
        return FLAG_STACKS[normalized]
    return stack_from_palette(FLAG_PALETTES.get(normalized, FALLBACK_STACK))


def flag_accents_for_team(team_name: str) -> dict[int, tuple[int, int, int]]:
    return FLAG_ACCENTS.get(normalize_team_name(team_name), {})


def stack_from_palette(colors: list[tuple[int, int, int]]) -> list[tuple[int, int, int]]:
    if not colors:
        return FALLBACK_STACK
    if len(colors) == 1:
        return [colors[0], colors[0], colors[0]]
    if len(colors) == 2:
        return [colors[0], colors[1], colors[0]]
    return colors[:3]


def load_palette_overrides(path: Path | None) -> None:
    if not path:
        return
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise SystemExit("Palette override file must be a JSON object keyed by team name")

    for team_name, colors in data.items():
        if not isinstance(colors, list) or not colors:
            raise SystemExit(f"Palette for {team_name!r} must be a non-empty list")
        parsed_colors = [parse_color(color) for color in colors]
        normalized = normalize_team_name(team_name)
        FLAG_PALETTES[normalized] = parsed_colors
        FLAG_STACKS[normalized] = stack_from_palette(parsed_colors[:3])
        if len(parsed_colors) >= 4:
            FLAG_ACCENTS[normalized] = {1: parsed_colors[3]}
        else:
            FLAG_ACCENTS.pop(normalized, None)


def parse_color(value: Any) -> tuple[int, int, int]:
    if isinstance(value, str):
        value = value.strip()
        if value.startswith("#") and len(value) == 7:
            return (int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16))
        raise SystemExit(f"Unsupported color string {value!r}; use #rrggbb")
    if isinstance(value, list) and len(value) == 3:
        rgb = tuple(int(part) for part in value)
        if all(0 <= part <= 255 for part in rgb):
            return rgb  # type: ignore[return-value]
    raise SystemExit(f"Unsupported color value {value!r}; use #rrggbb or [r, g, b]")


def maybe_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def normalized_name(value: str | None) -> str:
    return " ".join((value or "").casefold().replace("-", " ").split())


def team_from_payload(payload: dict[str, Any] | None) -> Team | None:
    if not payload:
        return None
    name = payload.get("name")
    if not name:
        return None
    return Team(id=maybe_int(payload.get("id")), name=str(name))


def team_from_football_data(payload: dict[str, Any] | None) -> Team | None:
    if not payload:
        return None
    name = payload.get("name") or payload.get("shortName") or payload.get("tla")
    if not name:
        return None
    return Team(id=maybe_int(payload.get("id")), name=str(name))


def team_from_espn(payload: dict[str, Any] | None) -> Team | None:
    if not payload:
        return None
    name = payload.get("displayName") or payload.get("name") or payload.get("shortDisplayName") or payload.get("abbreviation")
    if not name:
        return None
    return Team(id=maybe_int(payload.get("id")), name=str(name))


def fixture_context_from_fixture(fixture: dict[str, Any]) -> FixtureContext:
    fixture_id = int(fixture.get("fixture", {}).get("id"))
    teams = fixture.get("teams", {})
    return FixtureContext(
        id=fixture_id,
        home=team_from_payload(teams.get("home")),
        away=team_from_payload(teams.get("away")),
    )


def fixture_context_for_event(fixture_id: int, fixture: dict[str, Any] | None) -> FixtureContext:
    if fixture:
        return fixture_context_from_fixture(fixture)
    return FixtureContext(id=fixture_id)


def fixture_context_from_football_data(match: dict[str, Any]) -> FixtureContext:
    return FixtureContext(
        id=int(match.get("id")),
        home=team_from_football_data(match.get("homeTeam")),
        away=team_from_football_data(match.get("awayTeam")),
    )


def espn_competition_from_event(event: dict[str, Any]) -> dict[str, Any]:
    competitions = event.get("competitions") or []
    if competitions and isinstance(competitions[0], dict):
        return competitions[0]
    return event


def espn_competition_from_summary(summary: dict[str, Any]) -> dict[str, Any]:
    header = summary.get("header") or {}
    competitions = header.get("competitions") or []
    if competitions and isinstance(competitions[0], dict):
        return competitions[0]
    return {}


def espn_competitor_by_side(competition: dict[str, Any], side: str) -> dict[str, Any] | None:
    for competitor in competition.get("competitors") or []:
        if competitor.get("homeAway") == side:
            return competitor
    return None


def fixture_context_from_espn_event(event: dict[str, Any]) -> FixtureContext:
    competition = espn_competition_from_event(event)
    home = espn_competitor_by_side(competition, "home") or {}
    away = espn_competitor_by_side(competition, "away") or {}
    return FixtureContext(
        id=int(event.get("id") or competition.get("id")),
        home=team_from_espn(home.get("team")),
        away=team_from_espn(away.get("team")),
    )


def fixture_context_from_espn_summary(summary: dict[str, Any], event_id: int) -> FixtureContext:
    competition = espn_competition_from_summary(summary)
    home = espn_competitor_by_side(competition, "home") or {}
    away = espn_competitor_by_side(competition, "away") or {}
    return FixtureContext(
        id=event_id,
        home=team_from_espn(home.get("team")),
        away=team_from_espn(away.get("team")),
    )


def fixture_snapshot_from_api_football(fixture: dict[str, Any]) -> FixtureSnapshot:
    context = fixture_context_from_fixture(fixture)
    fixture_data = fixture.get("fixture", {})
    status = (fixture_data.get("status") or {}).get("short") or "?"
    goals = fixture.get("goals") or {}
    league = fixture.get("league") or {}
    return FixtureSnapshot(
        id=context.id,
        date=str(fixture_data.get("date") or ""),
        status=str(status),
        home=context.home,
        away=context.away,
        home_score=maybe_int(goals.get("home")),
        away_score=maybe_int(goals.get("away")),
        league=str(league.get("name") or ""),
        raw=fixture,
    )


def current_football_data_score(match: dict[str, Any]) -> tuple[int | None, int | None]:
    score = match.get("score") or {}
    candidates = []
    for key in ("fullTime", "regularTime", "extraTime", "halfTime"):
        value = score.get(key) or {}
        home = maybe_int(value.get("home"))
        away = maybe_int(value.get("away"))
        if home is not None and away is not None:
            candidates.append((home, away))
    if not candidates:
        return None, None
    return max(candidates, key=lambda pair: pair[0] + pair[1])


def fixture_snapshot_from_football_data(match: dict[str, Any]) -> FixtureSnapshot:
    context = fixture_context_from_football_data(match)
    competition = match.get("competition") or {}
    home_score, away_score = current_football_data_score(match)
    return FixtureSnapshot(
        id=context.id,
        date=str(match.get("utcDate") or ""),
        status=str(match.get("status") or "?"),
        home=context.home,
        away=context.away,
        home_score=home_score,
        away_score=away_score,
        league=str(competition.get("name") or ""),
        raw=match,
    )


def espn_status(competition: dict[str, Any], event: dict[str, Any] | None = None) -> str:
    status = competition.get("status") or (event or {}).get("status") or {}
    status_type = status.get("type") or {}
    return str(
        status_type.get("state")
        or status_type.get("name")
        or status_type.get("description")
        or status.get("name")
        or "?"
    )


def fixture_snapshot_from_espn_event(event: dict[str, Any]) -> FixtureSnapshot:
    context = fixture_context_from_espn_event(event)
    competition = espn_competition_from_event(event)
    league = event.get("league") or {}
    home = espn_competitor_by_side(competition, "home") or {}
    away = espn_competitor_by_side(competition, "away") or {}
    return FixtureSnapshot(
        id=context.id,
        date=str(event.get("date") or competition.get("date") or ""),
        status=espn_status(competition, event),
        home=context.home,
        away=context.away,
        home_score=maybe_int(home.get("score")),
        away_score=maybe_int(away.get("score")),
        league=str(league.get("name") or league.get("abbreviation") or ESPN_WORLD_CUP_LEAGUE),
        raw=event,
    )


def fixture_snapshot_from_espn_summary(summary: dict[str, Any], event_id: int) -> FixtureSnapshot:
    context = fixture_context_from_espn_summary(summary, event_id)
    header = summary.get("header") or {}
    competition = espn_competition_from_summary(summary)
    league = header.get("league") or {}
    home = espn_competitor_by_side(competition, "home") or {}
    away = espn_competitor_by_side(competition, "away") or {}
    return FixtureSnapshot(
        id=context.id,
        date=str(competition.get("date") or ""),
        status=espn_status(competition),
        home=context.home,
        away=context.away,
        home_score=maybe_int(home.get("score")),
        away_score=maybe_int(away.get("score")),
        league=str(league.get("name") or league.get("abbreviation") or ESPN_WORLD_CUP_LEAGUE),
        raw=summary,
    )


def fixture_context_from_snapshot(snapshot: FixtureSnapshot) -> FixtureContext:
    return FixtureContext(id=snapshot.id, home=snapshot.home, away=snapshot.away)


def team_side(team: Team | None, context: FixtureContext) -> str | None:
    if not team:
        return None
    if context.home:
        if team.id is not None and team.id == context.home.id:
            return "home"
        if normalized_name(team.name) == normalized_name(context.home.name):
            return "home"
    if context.away:
        if team.id is not None and team.id == context.away.id:
            return "away"
        if normalized_name(team.name) == normalized_name(context.away.name):
            return "away"
    return None


def team_for_side(side: str, context: FixtureContext) -> Team | None:
    if side == "home":
        return context.home
    if side == "away":
        return context.away
    return None


def scoring_team_for_event(event: dict[str, Any], context: FixtureContext, own_goal_mode: str) -> Team | None:
    event_team = team_from_payload(event.get("team"))
    detail = str(event.get("detail") or "")

    if detail != "Own Goal" or own_goal_mode == "event-team":
        return event_team

    if own_goal_mode == "opponent" and event_team and context.home and context.away:
        if event_team.id is not None and event_team.id == context.home.id:
            return context.away
        if event_team.id is not None and event_team.id == context.away.id:
            return context.home
        if event_team.name == context.home.name:
            return context.away
        if event_team.name == context.away.name:
            return context.home

    return event_team


def is_goal_event(event: dict[str, Any]) -> bool:
    if event.get("type") != "Goal":
        return False
    detail = str(event.get("detail") or "")
    if detail in NON_GOAL_DETAILS:
        return False
    return not GOAL_DETAILS or detail in GOAL_DETAILS


def event_key(fixture_id: int, event: dict[str, Any]) -> str:
    time_data = event.get("time") or {}
    team = event.get("team") or {}
    player = event.get("player") or {}
    parts = [
        str(fixture_id),
        str(time_data.get("elapsed")),
        str(time_data.get("extra")),
        str(team.get("id") or team.get("name")),
        str(player.get("id") or player.get("name")),
        str(event.get("type")),
        str(event.get("detail")),
    ]
    return "|".join(parts)


def timeline_event_key(fixture_id: int, event: dict[str, Any]) -> str:
    assist = event.get("assist") or {}
    return "|".join(
        [
            event_key(fixture_id, event),
            str(assist.get("id") or assist.get("name")),
            str(event.get("comments")),
        ]
    )


def minute_label(event: dict[str, Any]) -> str:
    time_data = event.get("time") or {}
    elapsed = time_data.get("elapsed")
    extra = time_data.get("extra")
    if elapsed is None:
        return "?"
    if extra is None:
        return f"{elapsed}'"
    return f"{elapsed}+{extra}'"


def goal_from_event(
    fixture_id: int,
    event: dict[str, Any],
    context: FixtureContext,
    own_goal_mode: str,
) -> GoalEvent | None:
    if not is_goal_event(event):
        return None

    team = scoring_team_for_event(event, context, own_goal_mode)
    if not team:
        return None

    player = (event.get("player") or {}).get("name") or ""
    return GoalEvent(
        key=event_key(fixture_id, event),
        fixture_id=fixture_id,
        team=team,
        minute=minute_label(event),
        player=str(player),
        detail=str(event.get("detail") or "Goal"),
        raw=event,
    )


def goals_from_events(
    fixture_id: int,
    events: list[dict[str, Any]],
    context: FixtureContext,
    own_goal_mode: str,
) -> list[GoalEvent]:
    goals = []
    for event in events:
        goal = goal_from_event(fixture_id, event, context, own_goal_mode)
        if goal:
            goals.append(goal)
    return goals


def score_goal_key(provider: str, fixture_id: int, side: str, goal_number: int) -> str:
    return f"{provider}|{fixture_id}|score|{side}|{goal_number}"


def score_derived_goals(
    provider: str,
    fixture_id: int,
    context: FixtureContext,
    home_score: int | None,
    away_score: int | None,
    raw: dict[str, Any],
) -> list[GoalEvent]:
    goals = []
    for side, score in (("home", home_score), ("away", away_score)):
        team = team_for_side(side, context)
        if not team or not score:
            continue
        for goal_number in range(1, score + 1):
            goals.append(
                GoalEvent(
                    key=score_goal_key(provider, fixture_id, side, goal_number),
                    fixture_id=fixture_id,
                    team=team,
                    minute="?",
                    player="",
                    detail="Score Change",
                    raw={"provider": provider, "side": side, "goal_number": goal_number, "match": raw},
                )
            )
    return goals


def football_data_goal_detail(goal: dict[str, Any]) -> str:
    goal_type = str(goal.get("type") or "").upper()
    if goal_type in {"PENALTY", "PENALTY_GOAL"}:
        return "Penalty"
    if goal_type in {"OWN", "OWN_GOAL"}:
        return "Own Goal"
    return "Normal Goal"


def football_data_goal_minute(goal: dict[str, Any]) -> str:
    minute = goal.get("minute")
    injury_time = goal.get("injuryTime")
    if minute is None:
        return "?"
    if injury_time is None:
        return f"{minute}'"
    return f"{minute}+{injury_time}'"


def opponent_side(side: str) -> str:
    return "away" if side == "home" else "home"


def football_data_timeline_goals(
    fixture_id: int,
    match: dict[str, Any],
    context: FixtureContext,
    own_goal_mode: str,
) -> list[GoalEvent] | None:
    timeline = match.get("goals") or []
    if not isinstance(timeline, list) or not timeline:
        return None

    home_score, away_score = current_football_data_score(match)
    if home_score is not None and away_score is not None and len(timeline) != home_score + away_score:
        return None

    goals = []
    counts = {"home": 0, "away": 0}
    for goal in timeline:
        if not isinstance(goal, dict):
            return None
        detail = football_data_goal_detail(goal)
        team = team_from_football_data(goal.get("team"))
        side = team_side(team, context)
        if detail == "Own Goal" and own_goal_mode == "opponent" and side:
            side = opponent_side(side)
        if not side:
            return None
        scoring_team = team_for_side(side, context)
        if not scoring_team:
            return None
        counts[side] += 1
        scorer = goal.get("scorer") or {}
        player = scorer.get("name") or scorer.get("shortName") or ""
        goals.append(
            GoalEvent(
                key=score_goal_key("football-data", fixture_id, side, counts[side]),
                fixture_id=fixture_id,
                team=scoring_team,
                minute=football_data_goal_minute(goal),
                player=str(player),
                detail=detail,
                raw=goal,
            )
        )

    return goals


def goals_from_football_data_match(
    match: dict[str, Any],
    context: FixtureContext,
    own_goal_mode: str,
) -> list[GoalEvent]:
    fixture_id = context.id
    timeline_goals = football_data_timeline_goals(fixture_id, match, context, own_goal_mode)
    if timeline_goals is not None:
        return timeline_goals
    home_score, away_score = current_football_data_score(match)
    return score_derived_goals("football-data", fixture_id, context, home_score, away_score, match)


def espn_goal_detail(key_event: dict[str, Any]) -> str:
    type_text = str((key_event.get("type") or {}).get("text") or "")
    if "own" in type_text.casefold():
        return "Own Goal"
    if "penalty" in type_text.casefold():
        return "Penalty"
    return "Normal Goal"


def espn_goal_minute(key_event: dict[str, Any]) -> str:
    clock = key_event.get("clock") or {}
    return str(clock.get("displayValue") or "?")


def is_espn_goal_event(key_event: dict[str, Any]) -> bool:
    type_text = str((key_event.get("type") or {}).get("text") or "")
    folded = type_text.casefold()
    return "goal" in folded or "penalty - scored" in folded


def espn_goal_player(key_event: dict[str, Any]) -> str:
    text = str(key_event.get("text") or "")
    if ". " not in text:
        return ""
    after_score = text.split(". ", 1)[1]
    if " (" in after_score:
        return after_score.split(" (", 1)[0].strip()
    return ""


def espn_key_event_goals(
    event_id: int,
    summary: dict[str, Any],
    context: FixtureContext,
    own_goal_mode: str,
) -> list[GoalEvent] | None:
    key_events = summary.get("keyEvents") or []
    if not isinstance(key_events, list):
        return None

    goals = []
    counts = {"home": 0, "away": 0}
    for key_event in key_events:
        if not isinstance(key_event, dict) or not is_espn_goal_event(key_event):
            continue
        detail = espn_goal_detail(key_event)
        team = team_from_espn(key_event.get("team"))
        side = team_side(team, context)
        if detail == "Own Goal" and own_goal_mode == "opponent" and side:
            side = opponent_side(side)
        if not side:
            return None
        scoring_team = team_for_side(side, context)
        if not scoring_team:
            return None
        counts[side] += 1
        goals.append(
            GoalEvent(
                key=score_goal_key("espn", event_id, side, counts[side]),
                fixture_id=event_id,
                team=scoring_team,
                minute=espn_goal_minute(key_event),
                player=espn_goal_player(key_event),
                detail=detail,
                raw=key_event,
            )
        )

    return goals if goals else None


def goals_from_espn_summary(
    event_id: int,
    summary: dict[str, Any],
    context: FixtureContext,
    own_goal_mode: str,
) -> list[GoalEvent]:
    snapshot = fixture_snapshot_from_espn_summary(summary, event_id)
    key_event_goals = espn_key_event_goals(event_id, summary, context, own_goal_mode)
    if (
        key_event_goals is not None
        and snapshot.home_score is not None
        and snapshot.away_score is not None
        and len(key_event_goals) == snapshot.home_score + snapshot.away_score
    ):
        return key_event_goals
    return score_derived_goals("espn", event_id, context, snapshot.home_score, snapshot.away_score, summary)


class EspnProvider:
    name = "espn"

    def __init__(self, client: EspnClient, *, live_dates: str) -> None:
        self.client = client
        self.live_dates = live_dates

    def fixtures_for_date(self, date: str) -> list[FixtureSnapshot]:
        espn_date = date.replace("-", "")
        return [fixture_snapshot_from_espn_event(event) for event in self.client.scoreboard(espn_date)]

    def live_fixtures(self) -> list[FixtureSnapshot]:
        return [fixture_snapshot_from_espn_event(event) for event in self.client.scoreboard(self.live_dates)]

    def poll_fixture(self, fixture_id: int, own_goal_mode: str) -> FixturePoll:
        summary = self.client.summary(fixture_id)
        context = fixture_context_from_espn_summary(summary, fixture_id)
        goals = goals_from_espn_summary(fixture_id, summary, context, own_goal_mode)
        change_keys = {goal.key for goal in goals}
        return FixturePoll(context=context, goals=goals, change_keys=change_keys)


class ApiFootballProvider:
    name = "api-football"

    def __init__(self, client: ApiFootballClient, *, league: str, season: str) -> None:
        self.client = client
        self.league = league
        self.season = season

    def fixtures_for_date(self, date: str) -> list[FixtureSnapshot]:
        return [fixture_snapshot_from_api_football(item) for item in self.client.fixtures_for_date(date, self.league, self.season)]

    def live_fixtures(self) -> list[FixtureSnapshot]:
        return [fixture_snapshot_from_api_football(item) for item in self.client.live_fixtures(self.league)]

    def poll_fixture(self, fixture_id: int, own_goal_mode: str) -> FixturePoll:
        fixture = self.client.fixture(fixture_id)
        context = fixture_context_for_event(fixture_id, fixture)
        events = self.client.events(fixture_id)
        goals = goals_from_events(fixture_id, events, context, own_goal_mode)
        change_keys = {timeline_event_key(fixture_id, event) for event in events}
        return FixturePoll(context=context, goals=goals, change_keys=change_keys)


class FootballDataProvider:
    name = "football-data"

    def __init__(self, client: FootballDataClient, *, competition: str, season: str) -> None:
        self.client = client
        self.competition = competition
        self.season = season

    def fixtures_for_date(self, date: str) -> list[FixtureSnapshot]:
        matches = self.client.competition_matches(
            self.competition,
            season=self.season,
            date_from=date,
            date_to=date,
        )
        return [fixture_snapshot_from_football_data(match) for match in matches]

    def live_fixtures(self) -> list[FixtureSnapshot]:
        matches = self.client.live_matches(self.competition)
        return [fixture_snapshot_from_football_data(match) for match in matches]

    def poll_fixture(self, fixture_id: int, own_goal_mode: str) -> FixturePoll:
        match = self.client.match(fixture_id)
        if not match:
            return FixturePoll(context=FixtureContext(id=fixture_id), goals=[], change_keys=set())
        context = fixture_context_from_football_data(match)
        goals = goals_from_football_data_match(match, context, own_goal_mode)
        change_keys = {goal.key for goal in goals}
        return FixturePoll(context=context, goals=goals, change_keys=change_keys)


def load_state(path: Path | None) -> set[str]:
    if not path or not path.exists():
        return set()
    data = json.loads(path.read_text())
    seen = data.get("seen_goal_events", []) if isinstance(data, dict) else []
    return {str(key) for key in seen}


def save_state(path: Path | None, seen: set[str]) -> None:
    if not path:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"seen_goal_events": sorted(seen)}, indent=2, ensure_ascii=True) + "\n")


def fixture_is_live(fixture: FixtureSnapshot) -> bool:
    return fixture.status in LIVE_STATUSES or fixture.status in {"IN_PLAY", "PAUSED", "in"}


def fixture_team_name(team: Team | None) -> str:
    return team.name if team else "?"


def fixture_score_label(fixture: FixtureSnapshot) -> str:
    if fixture.home_score is None or fixture.away_score is None:
        return "vs"
    return f"{fixture.home_score}-{fixture.away_score}"


def print_fixture_list(fixtures: list[FixtureSnapshot]) -> None:
    if not fixtures:
        print("No fixtures found.")
        return
    for fixture in fixtures:
        home = fixture_team_name(fixture.home)
        away = fixture_team_name(fixture.away)
        score = fixture_score_label(fixture)
        print(f"{fixture.id}: {fixture.date} [{fixture.status}] {home} {score} {away}")


def print_live_fixture_list(fixtures: list[FixtureSnapshot]) -> None:
    if not fixtures:
        print("No live fixtures found.")
        return
    for fixture in fixtures:
        home = fixture_team_name(fixture.home)
        away = fixture_team_name(fixture.away)
        score = fixture_score_label(fixture)
        league_label = f" ({fixture.league})" if fixture.league else ""
        print(f"{fixture.id}: [{fixture.status}] {home} {score} {away}{league_label}")


def parse_fixture_datetime(value: str) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def fixture_watch_window(
    fixture: FixtureSnapshot,
    *,
    pre_match_minutes: float,
    match_window_minutes: float,
    post_match_minutes: float,
) -> tuple[datetime, datetime] | None:
    kickoff = parse_fixture_datetime(fixture.date)
    if not kickoff:
        return None
    start = kickoff - timedelta(minutes=pre_match_minutes)
    end = kickoff + timedelta(minutes=match_window_minutes + post_match_minutes)
    return start, end


def fixture_is_in_watch_window(
    fixture: FixtureSnapshot,
    *,
    now: datetime,
    pre_match_minutes: float,
    match_window_minutes: float,
    post_match_minutes: float,
) -> bool:
    if fixture_is_live(fixture):
        return True
    window = fixture_watch_window(
        fixture,
        pre_match_minutes=pre_match_minutes,
        match_window_minutes=match_window_minutes,
        post_match_minutes=post_match_minutes,
    )
    if not window:
        return False
    start, end = window
    return start <= now <= end


def seconds_until_next_watch_window(
    fixtures: list[FixtureSnapshot],
    *,
    now: datetime,
    pre_match_minutes: float,
) -> float | None:
    starts = []
    for fixture in fixtures:
        kickoff = parse_fixture_datetime(fixture.date)
        if not kickoff:
            continue
        start = kickoff - timedelta(minutes=pre_match_minutes)
        if start > now:
            starts.append(start)
    if not starts:
        return None
    return max(1.0, (min(starts) - now).total_seconds())


def parse_score_sequence(sequence: str) -> list[tuple[int, int]]:
    scores = []
    for raw_part in sequence.split(","):
        part = raw_part.strip()
        if not part:
            continue
        separator = "-" if "-" in part else ":"
        if separator not in part:
            raise SystemExit(f"Invalid score {part!r}; use forms like 0-0,1-0,1-1")
        home, away = part.split(separator, 1)
        scores.append((int(home.strip()), int(away.strip())))
    if not scores:
        raise SystemExit("Score sequence is empty")
    return scores


def command_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def enqueue_goal_command(
    command_dir: Path,
    *,
    team: str,
    fixture_id: int,
    minute: str,
    player: str,
    detail: str,
) -> Path:
    command_dir.mkdir(parents=True, exist_ok=True)
    command_id = uuid.uuid4().hex
    payload = {
        "id": command_id,
        "type": "goal",
        "team": team,
        "fixture_id": fixture_id,
        "minute": minute,
        "player": player,
        "detail": detail,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    final_path = command_dir / f"{command_timestamp()}-{command_id}.json"
    tmp_path = command_dir / f".{final_path.name}.tmp"
    tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n")
    tmp_path.replace(final_path)
    return final_path


def archive_command_file(path: Path, status: str) -> None:
    archive_dir = path.parent / status
    archive_dir.mkdir(parents=True, exist_ok=True)
    destination = archive_dir / path.name
    if destination.exists():
        destination = archive_dir / f"{path.stem}-{uuid.uuid4().hex}{path.suffix}"
    path.replace(destination)


def goal_from_command_payload(path: Path, payload: dict[str, Any]) -> GoalEvent:
    command_id = str(payload.get("id") or path.stem)
    team_name = str(payload.get("team") or "").strip()
    if not team_name:
        raise ValueError("goal command is missing team")
    return GoalEvent(
        key=f"command|{command_id}",
        fixture_id=maybe_int(payload.get("fixture_id")) or 0,
        team=Team(id=maybe_int(payload.get("team_id")), name=team_name),
        minute=str(payload.get("minute") or "forced"),
        player=str(payload.get("player") or "manual trigger"),
        detail=str(payload.get("detail") or "Forced Goal"),
        raw=payload,
    )


def process_command_file(
    path: Path,
    *,
    controller: GoalLightController,
    seen: set[str],
    state_file: Path | None,
) -> int:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError("command payload must be a JSON object")

    command_type = payload.get("type")
    if command_type != "goal":
        raise ValueError(f"unsupported command type {command_type!r}")

    goal = goal_from_command_payload(path, payload)
    triggered = process_goals([goal], seen, controller, replay_existing=True, first_poll=False)
    save_state(state_file, seen)
    archive_command_file(path, "processed")
    print(f"Command goal processed: {goal.team.name} ({triggered} trigger).", flush=True)
    return triggered


def process_command_queue(
    command_dir: Path,
    *,
    controller: GoalLightController,
    seen: set[str],
    state_file: Path | None,
) -> int:
    if not command_dir.exists():
        return 0

    total = 0
    for path in sorted(command_dir.glob("*.json")):
        try:
            total += process_command_file(path, controller=controller, seen=seen, state_file=state_file)
        except Exception as exc:
            print(f"Warning: command {path.name} failed: {exc}", file=sys.stderr, flush=True)
            try:
                archive_command_file(path, "failed")
            except Exception as archive_exc:
                print(f"Warning: could not archive failed command {path}: {archive_exc}", file=sys.stderr, flush=True)
    return total


def sleep_with_command_poll(
    args: argparse.Namespace,
    *,
    controller: GoalLightController,
    seen: set[str],
    seconds: float,
) -> None:
    deadline = time.monotonic() + max(0.0, seconds)
    while True:
        process_command_queue(args.command_dir, controller=controller, seen=seen, state_file=args.state_file)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(max(0.5, args.command_poll_seconds), remaining))


def load_events_json(path: Path) -> tuple[int, FixtureContext, list[dict[str, Any]]]:
    data = json.loads(path.read_text())

    fixture_id = data.get("fixture_id")
    fixture_payload = data.get("fixture")
    if fixture_payload and not fixture_id:
        fixture_id = (fixture_payload.get("fixture") or {}).get("id")
    if not fixture_id:
        fixture_id = 0

    if "response" in data and isinstance(data["response"], list):
        events = data["response"]
    elif "events" in data and isinstance(data["events"], list):
        events = data["events"]
    elif isinstance(data, list):
        events = data
    else:
        raise SystemExit(f"Could not find events in {path}")

    context = fixture_context_for_event(int(fixture_id), fixture_payload)
    return int(fixture_id), context, events


def strip_dotenv_comment(value: str) -> str:
    in_single = False
    in_double = False
    for index, char in enumerate(value):
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif char == "#" and not in_single and not in_double and (index == 0 or value[index - 1].isspace()):
            return value[:index].rstrip()
    return value.strip()


def parse_dotenv_value(value: str) -> str:
    value = strip_dotenv_comment(value)
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def load_env_file(path: Path | None) -> None:
    if not path or not path.exists():
        return
    for line_number, raw_line in enumerate(path.read_text().splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        if "=" not in line:
            raise SystemExit(f"Invalid .env line {line_number} in {path}: expected KEY=value")
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            raise SystemExit(f"Invalid .env line {line_number} in {path}: missing key")
        os.environ.setdefault(key, parse_dotenv_value(value))


def env_api_football_key() -> str | None:
    return os.getenv("API_FOOTBALL_KEY") or os.getenv("APISPORTS_KEY") or os.getenv("X_APISPORTS_KEY")


def env_football_data_key() -> str | None:
    return os.getenv("FOOTBALL_DATA_KEY") or os.getenv("FOOTBALL_DATA_TOKEN") or os.getenv("FOOTBALL_DATA_API_KEY")


def build_provider(args: argparse.Namespace) -> MatchProvider:
    load_env_file(args.env_file)
    if args.provider == "espn":
        client = EspnClient(
            base_url=args.api_base_url or ESPN_SITE_API_BASE_URL,
            sport=args.espn_sport,
            league=args.espn_league,
            timeout=args.api_timeout,
        )
        return EspnProvider(client, live_dates=args.espn_live_dates)

    if args.provider == "api-football":
        api_key = args.api_key or env_api_football_key()
        if not api_key:
            raise SystemExit(f"Missing API-Football key. Set API_FOOTBALL_KEY in {args.env_file} or pass --api-key.")
        client = ApiFootballClient(
            api_key=api_key,
            base_url=args.api_base_url or API_BASE_URL,
            timeout=args.api_timeout,
        )
        return ApiFootballProvider(client, league=args.league, season=args.season)

    if args.provider == "football-data":
        api_key = args.api_key or env_football_data_key()
        if not api_key:
            raise SystemExit(f"Missing football-data key. Set FOOTBALL_DATA_KEY in {args.env_file} or pass --api-key.")
        client = FootballDataClient(
            api_key=api_key,
            base_url=args.api_base_url or FOOTBALL_DATA_BASE_URL,
            timeout=args.api_timeout,
        )
        return FootballDataProvider(client, competition=args.competition, season=args.season)

    raise SystemExit(f"Unsupported provider: {args.provider}")


def load_targets(args: argparse.Namespace) -> list[Target]:
    load_env_file(getattr(args, "env_file", DEFAULT_ENV_FILE))
    if args.dry_run:
        return dry_run_targets()

    vertical_layout = vertical_layout_selectors(args)
    devices = order_devices(choose_devices(load_devices(Path(args.from_devices_json)), args.device), args.layout, vertical_layout)
    targets = [make_target(device) for device in devices]
    print("Targets:")
    for index, target in enumerate(targets):
        has_vertical_layout = bool(vertical_layout)
        position = (
            POSITION_NAMES[index]
            if args.layout == "vertical" and has_vertical_layout and index < len(POSITION_NAMES)
            else f"#{index + 1}"
        )
        print(f"  - {position}: {target.name} ({target.ip}, v{target.version})")
    return targets


def process_goals(
    goals: list[GoalEvent],
    seen: set[str],
    controller: GoalLightController,
    *,
    replay_existing: bool,
    first_poll: bool,
) -> int:
    triggered = 0
    for goal in goals:
        already_seen = goal.key in seen
        seen.add(goal.key)
        if already_seen:
            continue
        if first_poll and not replay_existing:
            continue
        controller.celebrate(goal)
        triggered += 1
    return triggered


def command_list_fixtures(args: argparse.Namespace) -> int:
    provider = build_provider(args)
    try:
        fixtures = provider.fixtures_for_date(args.date)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
    print_fixture_list(fixtures)
    return 0


def command_list_live(args: argparse.Namespace) -> int:
    provider = build_provider(args)
    try:
        fixtures = provider.live_fixtures()
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
    print_live_fixture_list([fixture for fixture in fixtures if fixture_is_live(fixture)])
    return 0


def command_test_team(args: argparse.Namespace) -> int:
    load_palette_overrides(args.palette_file)
    targets = load_targets(args)
    controller = make_controller(args, targets)
    event = GoalEvent(
        key=f"manual|{args.test_team}",
        fixture_id=0,
        team=Team(id=None, name=args.test_team),
        minute="test",
        player="manual trigger",
        detail="Manual Test",
        raw={},
    )
    controller.celebrate(event)
    return 0


def command_events_json(args: argparse.Namespace) -> int:
    load_palette_overrides(args.palette_file)
    fixture_id, context, events = load_events_json(args.events_json)
    goals = goals_from_events(fixture_id, events, context, args.own_goal_mode)
    targets = load_targets(args)
    controller = make_controller(args, targets)
    seen: set[str] = set()
    triggered = process_goals(goals, seen, controller, replay_existing=True, first_poll=False)
    print(f"Processed {len(events)} events, triggered {triggered} goal celebration(s).")
    return 0


def command_watch_fixture(args: argparse.Namespace) -> int:
    load_palette_overrides(args.palette_file)
    provider = build_provider(args)
    targets = load_targets(args)
    controller = make_controller(args, targets)
    seen = load_state(args.state_file)
    last_event_keys: set[str] | None = None
    burst_until = 0.0
    first_poll = True
    cycles = 0

    print(f"Watching {provider.name} fixture {args.fixture_id} every {args.poll_seconds}s.")
    while True:
        try:
            poll = provider.poll_fixture(args.fixture_id, args.own_goal_mode)
            current_event_keys = poll.change_keys
            if last_event_keys is not None:
                new_event_count = len(current_event_keys - last_event_keys)
                if new_event_count:
                    burst_until = maybe_start_burst(args, burst_until, new_event_count)
            last_event_keys = current_event_keys

            goals = poll.goals
            triggered = process_goals(
                goals,
                seen,
                controller,
                replay_existing=args.replay_existing,
                first_poll=first_poll,
            )
            save_state(args.state_file, seen)
        except Exception as exc:
            if args.once or args.fail_fast:
                raise
            print(f"Warning: polling failed: {exc}", file=sys.stderr)
            triggered = 0

        if args.once:
            print(f"Checked once: {len(goals)} goal(s), {triggered} new trigger(s).")
            return 0

        first_poll = False
        cycles += 1
        if args.max_cycles and cycles >= args.max_cycles:
            print(f"Stopped after {cycles} cycles.")
            return 0
        time.sleep(next_poll_seconds(args, burst_until))


def command_watch_live(args: argparse.Namespace) -> int:
    load_palette_overrides(args.palette_file)
    provider = build_provider(args)
    targets = load_targets(args)
    controller = make_controller(args, targets)
    seen = load_state(args.state_file)
    primed_fixtures: set[int] = set()
    last_event_keys_by_fixture: dict[int, set[str]] = {}
    burst_until_by_fixture: dict[int, float] = {}
    cycles = 0

    print(f"Watching live {provider.name} fixtures every {args.poll_seconds}s.")
    while True:
        try:
            fixtures = provider.live_fixtures()
            live_fixtures = [fixture for fixture in fixtures if fixture_is_live(fixture)]
            if live_fixtures:
                labels = [format_fixture_label(fixture_context_from_snapshot(fixture)) for fixture in live_fixtures]
                print(f"Live: {', '.join(labels)}", flush=True)

            for fixture in live_fixtures:
                poll = provider.poll_fixture(fixture.id, args.own_goal_mode)
                context = poll.context
                current_event_keys = poll.change_keys
                last_event_keys = last_event_keys_by_fixture.get(fixture.id)
                if last_event_keys is not None:
                    new_event_count = len(current_event_keys - last_event_keys)
                    if new_event_count:
                        burst_until_by_fixture[fixture.id] = maybe_start_burst(
                            args,
                            burst_until_by_fixture.get(fixture.id, 0.0),
                            new_event_count,
                        )
                last_event_keys_by_fixture[fixture.id] = current_event_keys

                goals = poll.goals
                first_poll_for_fixture = fixture.id not in primed_fixtures
                triggered = process_goals(
                    goals,
                    seen,
                    controller,
                    replay_existing=args.replay_existing,
                    first_poll=first_poll_for_fixture,
                )
                if triggered:
                    save_state(args.state_file, seen)
                primed_fixtures.add(fixture.id)

            save_state(args.state_file, seen)
        except Exception as exc:
            if args.once or args.fail_fast:
                raise
            print(f"Warning: polling failed: {exc}", file=sys.stderr)
            live_fixtures = []

        if args.once:
            print(f"Checked once: {len(live_fixtures)} live fixture(s).")
            return 0

        cycles += 1
        if args.max_cycles and cycles >= args.max_cycles:
            print(f"Stopped after {cycles} cycles.")
            return 0
        burst_until = max(burst_until_by_fixture.values(), default=0.0)
        time.sleep(next_poll_seconds(args, burst_until))


def command_watch_tournament(args: argparse.Namespace) -> int:
    load_palette_overrides(args.palette_file)
    provider = build_provider(args)
    targets = load_targets(args)
    controller = make_controller(args, targets)
    seen = load_state(args.state_file)
    primed_fixtures: set[int] = set()
    last_event_keys_by_fixture: dict[int, set[str]] = {}
    burst_until_by_fixture: dict[int, float] = {}
    cycles = 0

    print(
        f"Watching {provider.name} tournament schedule. "
        f"Window: -{args.pre_match_minutes}m to +{args.match_window_minutes + args.post_match_minutes}m.",
        flush=True,
    )
    while True:
        active_fixtures: list[FixtureSnapshot] = []
        fixtures: list[FixtureSnapshot] = []
        try:
            process_command_queue(args.command_dir, controller=controller, seen=seen, state_file=args.state_file)
            fixtures = provider.live_fixtures()
            now = datetime.now(timezone.utc)
            active_fixtures = [
                fixture
                for fixture in fixtures
                if fixture_is_in_watch_window(
                    fixture,
                    now=now,
                    pre_match_minutes=args.pre_match_minutes,
                    match_window_minutes=args.match_window_minutes,
                    post_match_minutes=args.post_match_minutes,
                )
            ]

            if active_fixtures:
                labels = [format_fixture_label(fixture_context_from_snapshot(fixture)) for fixture in active_fixtures]
                print(f"Active watch window: {', '.join(labels)}", flush=True)

            for fixture in active_fixtures:
                poll = provider.poll_fixture(fixture.id, args.own_goal_mode)
                current_event_keys = poll.change_keys
                last_event_keys = last_event_keys_by_fixture.get(fixture.id)
                if last_event_keys is not None:
                    new_event_count = len(current_event_keys - last_event_keys)
                    if new_event_count:
                        burst_until_by_fixture[fixture.id] = maybe_start_burst(
                            args,
                            burst_until_by_fixture.get(fixture.id, 0.0),
                            new_event_count,
                        )
                last_event_keys_by_fixture[fixture.id] = current_event_keys

                goals = poll.goals
                first_poll_for_fixture = fixture.id not in primed_fixtures
                triggered = process_goals(
                    goals,
                    seen,
                    controller,
                    replay_existing=args.replay_existing,
                    first_poll=first_poll_for_fixture,
                )
                if triggered:
                    save_state(args.state_file, seen)
                primed_fixtures.add(fixture.id)

            save_state(args.state_file, seen)
        except Exception as exc:
            if args.once or args.fail_fast:
                raise
            print(f"Warning: tournament polling failed: {exc}", file=sys.stderr)

        if args.once:
            print(f"Checked once: {len(active_fixtures)} active fixture(s).")
            return 0

        cycles += 1
        if args.max_cycles and cycles >= args.max_cycles:
            print(f"Stopped after {cycles} cycles.")
            return 0

        burst_until = max(burst_until_by_fixture.values(), default=0.0)
        if active_fixtures:
            sleep_seconds = next_poll_seconds(args, burst_until)
        else:
            next_window_seconds = seconds_until_next_watch_window(
                fixtures,
                now=datetime.now(timezone.utc),
                pre_match_minutes=args.pre_match_minutes,
            )
            sleep_seconds = min(
                args.discovery_poll_seconds,
                next_window_seconds if next_window_seconds is not None else args.discovery_poll_seconds,
            )
            print(f"No active match window; sleeping {sleep_seconds:.0f}s.", flush=True)
        sleep_with_command_poll(args, controller=controller, seen=seen, seconds=max(1.0, sleep_seconds))


def command_simulate_match(args: argparse.Namespace) -> int:
    load_palette_overrides(args.palette_file)
    targets = load_targets(args)
    controller = make_controller(args, targets)
    seen = load_state(args.state_file)
    context = FixtureContext(
        id=args.fixture_id,
        home=Team(id=1, name=args.home),
        away=Team(id=2, name=args.away),
    )
    scores = parse_score_sequence(args.score_sequence)

    print(f"Simulating {args.home} vs {args.away}: {args.score_sequence}", flush=True)
    total_triggered = 0
    for index, (home_score, away_score) in enumerate(scores, start=1):
        goals = score_derived_goals(
            "simulation",
            args.fixture_id,
            context,
            home_score,
            away_score,
            {"home_score": home_score, "away_score": away_score, "step": index},
        )
        triggered = process_goals(goals, seen, controller, replay_existing=True, first_poll=False)
        total_triggered += triggered
        save_state(args.state_file, seen)
        print(f"Simulation step {index}: {args.home} {home_score}-{away_score} {args.away}; {triggered} new trigger(s).")
        if index < len(scores) and args.step_seconds > 0:
            time.sleep(args.step_seconds)

    print(f"Simulation finished: {total_triggered} goal trigger(s).")
    return 0


def command_force_goal(args: argparse.Namespace) -> int:
    path = enqueue_goal_command(
        args.command_dir,
        team=args.team,
        fixture_id=args.fixture_id,
        minute=args.minute,
        player=args.player,
        detail=args.detail,
    )
    print(f"Queued forced goal for {args.team}: {path}")
    return 0


def format_fixture_label(context: FixtureContext) -> str:
    home = context.home.name if context.home else "?"
    away = context.away.name if context.away else "?"
    return f"{context.id} {home} vs {away}"


def maybe_start_burst(args: argparse.Namespace, current_burst_until: float, new_event_count: int) -> float:
    if args.burst_seconds <= 0:
        return current_burst_until
    burst_until = max(current_burst_until, time.time() + args.burst_seconds)
    print(
        f"Provider event state changed ({new_event_count} new); "
        f"burst polling every {args.burst_poll_seconds}s for {args.burst_seconds}s.",
        flush=True,
    )
    return burst_until


def next_poll_seconds(args: argparse.Namespace, burst_until: float) -> float:
    if burst_until > time.time():
        return args.burst_poll_seconds
    return args.poll_seconds


def make_controller(args: argparse.Namespace, targets: list[Target]) -> GoalLightController:
    return GoalLightController(
        targets,
        brightness=args.brightness,
        cycles=args.cycles,
        delay=args.delay,
        stagger=args.stagger,
        hold_seconds=args.hold_seconds,
        flutter_effect=args.flutter_effect,
        flutter_depth=args.flutter_depth,
        flutter_frame_seconds=args.flutter_frame_seconds,
        hue_flutter_degrees=args.hue_flutter_degrees,
        hue_flutter_period_seconds=args.hue_flutter_period_seconds,
        impact_strobe_pulses=args.impact_strobe_pulses,
        impact_strobe_mode=args.impact_strobe_mode,
        impact_strobe_stagger=args.impact_strobe_stagger,
        impact_strobe_depth=args.impact_strobe_depth,
        impact_strobe_frame_seconds=args.impact_strobe_frame_seconds,
        mixed_warm_blue_scale=args.mixed_warm_blue_scale,
        debug_frames=args.debug_frames,
        celebration_mode=args.celebration_mode,
        nowait=args.nowait,
        finish=args.finish,
        dry_run=args.dry_run,
    )


def add_env_file_arg(parser: argparse.ArgumentParser, help_text: str = "Optional .env file to load before reading env vars") -> None:
    if any("--env-file" in action.option_strings for action in parser._actions):
        return
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE, help=help_text)


def add_api_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--provider",
        choices=("espn", "football-data", "api-football"),
        default=DEFAULT_PROVIDER,
        help="Match data provider adapter",
    )
    parser.add_argument("--api-key", help="Provider API key. Defaults to FOOTBALL_DATA_KEY or API_FOOTBALL_KEY.")
    add_env_file_arg(parser)
    parser.add_argument("--api-base-url", help="Override provider base URL")
    parser.add_argument("--api-timeout", type=float, default=10.0, help="API request timeout in seconds")
    parser.add_argument("--competition", default=WORLD_CUP_COMPETITION_CODE, help="football-data competition code")
    parser.add_argument("--league", default=WORLD_CUP_LEAGUE_ID, help="API-Football league ID or all")
    parser.add_argument("--season", default=WORLD_CUP_SEASON, help="Tournament season")
    parser.add_argument("--espn-sport", default=ESPN_SPORT, help="ESPN sport slug")
    parser.add_argument("--espn-league", default=ESPN_WORLD_CUP_LEAGUE, help="ESPN league slug")
    parser.add_argument(
        "--espn-live-dates",
        default=ESPN_WORLD_CUP_DATES,
        help="ESPN date or date range for live fixture discovery, YYYYMMDD or YYYYMMDD-YYYYMMDD",
    )


def add_light_args(parser: argparse.ArgumentParser) -> None:
    add_env_file_arg(parser, "Optional .env file for local light settings")
    parser.add_argument("--from-devices-json", default="devices.json", help="TinyTuya devices.json path")
    parser.add_argument("--device", action="append", default=[], help="Device id, IP, or name. Repeatable. Defaults to all.")
    parser.add_argument(
        "--layout",
        choices=("vertical", "devices-json"),
        default="vertical",
        help="Target order. vertical uses --vertical-layout or GOAL_LIGHT_VERTICAL_LAYOUT.",
    )
    parser.add_argument(
        "--vertical-layout",
        help="Comma-separated top,middle,bottom device selectors. Defaults to GOAL_LIGHT_VERTICAL_LAYOUT from .env.",
    )
    parser.add_argument(
        "--celebration-mode",
        choices=("flag", "chase"),
        default="flag",
        help="flag shows a three-light flag with hue flutter and impact strobe; chase rotates the palette.",
    )
    parser.add_argument("--brightness", type=int, default=800, help="Color brightness/value, 10-1000")
    parser.add_argument("--cycles", type=int, default=3, help="Number of animation cycles in chase mode")
    parser.add_argument("--delay", type=float, default=0.25, help="Pause after each chase frame, in seconds")
    parser.add_argument("--stagger", type=float, default=0.015, help="Pause between lamps inside each frame")
    parser.add_argument("--hold-seconds", type=float, default=4.0, help="Seconds to hold the fluttering flag before finish handling")
    parser.add_argument(
        "--flutter-effect",
        choices=("hue", "brightness", "both", "none"),
        default="hue",
        help="Continuous flag motion. hue is smoother; brightness is choppier but punchier.",
    )
    parser.add_argument(
        "--flutter-depth",
        type=float,
        default=0.0,
        help="Brightness variation depth when --flutter-effect brightness/both",
    )
    parser.add_argument(
        "--flutter-frame-seconds",
        type=float,
        default=0.10,
        help="Seconds between continuous flutter frames in flag mode",
    )
    parser.add_argument(
        "--hue-flutter-degrees",
        type=float,
        default=3.0,
        help="Maximum hue shift in degrees when --flutter-effect hue/both",
    )
    parser.add_argument(
        "--hue-flutter-period-seconds",
        type=float,
        default=6.0,
        help="Seconds for one full hue flutter wave. Higher is smoother/slower.",
    )
    parser.add_argument(
        "--impact-strobe-pulses",
        type=int,
        default=2,
        help="Short impact strobe pulses before the flutter. 0 disables.",
    )
    parser.add_argument(
        "--impact-strobe-mode",
        choices=("power", "brightness"),
        default="power",
        help="power toggles lamps off/on; brightness keeps power on and changes HSV value.",
    )
    parser.add_argument(
        "--impact-strobe-stagger",
        type=float,
        default=0.0,
        help="Pause between lamps during impact strobe frames. Default 0 sends as close together as possible.",
    )
    parser.add_argument(
        "--impact-strobe-depth",
        type=float,
        default=0.65,
        help="Brightness drop depth for impact strobe pulses",
    )
    parser.add_argument(
        "--impact-strobe-frame-seconds",
        type=float,
        default=0.08,
        help="Seconds per high/low impact strobe frame",
    )
    parser.add_argument(
        "--mixed-warm-blue-scale",
        type=float,
        default=0.65,
        help="Scale down blue only inside mixed warm colors to reduce pink drift",
    )
    parser.add_argument(
        "--debug-frames",
        action="store_true",
        help="Log per-lamp frame colors, brightness, calibration, and Tuya HSV payloads",
    )
    parser.add_argument("--nowait", action="store_true", help="Send color frames without waiting for replies")
    parser.add_argument(
        "--finish",
        choices=("restore", "off", "leave"),
        default="restore",
        help="What to do after each celebration",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print actions without connecting to bulbs")
    parser.add_argument("--palette-file", type=Path, help="JSON palette override file keyed by team/country name")
    parser.add_argument(
        "--own-goal-mode",
        choices=("opponent", "event-team"),
        default="opponent",
        help="How to interpret Own Goal events. Defaults to opponent as scoring side.",
    )


def add_watch_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--poll-seconds", type=float, default=20.0, help="Seconds between polling cycles")
    parser.add_argument("--burst-seconds", type=float, default=120.0, help="Seconds of fast polling after any new event")
    parser.add_argument("--burst-poll-seconds", type=float, default=5.0, help="Seconds between polls during a burst")
    parser.add_argument("--once", action="store_true", help="Run one polling cycle and exit")
    parser.add_argument("--max-cycles", type=int, help="Stop after this many polling cycles")
    parser.add_argument("--replay-existing", action="store_true", help="Trigger goals already present on the first poll")
    parser.add_argument("--state-file", type=Path, help="Optional JSON file for persisted dedupe state")
    parser.add_argument("--fail-fast", action="store_true", help="Exit instead of retrying after transient polling errors")


def add_tournament_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--pre-match-minutes", type=float, default=5.0, help="Start polling this many minutes before kickoff")
    parser.add_argument("--match-window-minutes", type=float, default=150.0, help="Expected minutes from kickoff to keep polling")
    parser.add_argument("--post-match-minutes", type=float, default=20.0, help="Keep polling this many minutes after the match window")
    parser.add_argument(
        "--discovery-poll-seconds",
        type=float,
        default=1800.0,
        help="Seconds between schedule checks when no match is in the watch window",
    )
    parser.add_argument("--command-dir", type=Path, default=DEFAULT_COMMAND_DIR, help="Directory watched for local force commands")
    parser.add_argument(
        "--command-poll-seconds",
        type=float,
        default=3.0,
        help="Seconds between local command-dir checks while the watcher is sleeping",
    )


def add_simulation_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--home", default="Argentina", help="Home/scoring test team")
    parser.add_argument("--away", default="France", help="Away/scoring test team")
    parser.add_argument(
        "--score-sequence",
        default="0-0,1-0,1-1",
        help="Comma-separated score snapshots, e.g. 0-0,1-0,1-1",
    )
    parser.add_argument("--fixture-id", type=int, default=999999, help="Synthetic fixture ID used for dedupe keys")
    parser.add_argument("--step-seconds", type=float, default=2.0, help="Seconds to wait between score snapshots")


def add_force_goal_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("team", help="Team/country to celebrate, e.g. Argentina")
    parser.add_argument("--fixture-id", type=int, default=999998, help="Synthetic fixture ID for the forced goal")
    parser.add_argument("--minute", default="forced", help="Minute label shown in logs")
    parser.add_argument("--player", default="manual trigger", help="Player label shown in logs")
    parser.add_argument("--detail", default="Forced Goal", help="Goal detail shown in logs")
    parser.add_argument("--command-dir", type=Path, default=DEFAULT_COMMAND_DIR, help="Watcher command inbox directory")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    list_fixtures = sub.add_parser("list-fixtures", help="List World Cup fixtures for a date")
    add_api_args(list_fixtures)
    list_fixtures.add_argument("date", help="Fixture date, YYYY-MM-DD")
    list_fixtures.set_defaults(func=command_list_fixtures)

    list_live = sub.add_parser("list-live", help="List live fixtures without polling event timelines")
    add_api_args(list_live)
    list_live.set_defaults(league="all")
    list_live.set_defaults(func=command_list_live)

    watch_fixture = sub.add_parser("watch-fixture", help="Watch one fixture and trigger on new goal events")
    add_api_args(watch_fixture)
    add_light_args(watch_fixture)
    add_watch_args(watch_fixture)
    watch_fixture.add_argument("fixture_id", type=int, help="Provider fixture/match ID")
    watch_fixture.set_defaults(func=command_watch_fixture)

    watch_live = sub.add_parser("watch-live", help="Watch all live fixtures for a league")
    add_api_args(watch_live)
    add_light_args(watch_live)
    add_watch_args(watch_live)
    watch_live.set_defaults(func=command_watch_live)

    watch_tournament = sub.add_parser("watch-tournament", help="Watch scheduled tournament match windows")
    add_api_args(watch_tournament)
    add_light_args(watch_tournament)
    add_watch_args(watch_tournament)
    add_tournament_args(watch_tournament)
    watch_tournament.set_defaults(func=command_watch_tournament)

    events_json = sub.add_parser("events-json", help="Replay goal events from a saved API response")
    add_light_args(events_json)
    events_json.add_argument("events_json", type=Path, help="JSON file containing response/events")
    events_json.set_defaults(func=command_events_json)

    test_team = sub.add_parser("test-team", help="Trigger a manual celebration for a country/team")
    add_light_args(test_team)
    test_team.add_argument("test_team", help="Country/team name, e.g. Argentina")
    test_team.set_defaults(func=command_test_team)

    simulate_match = sub.add_parser("simulate-match", help="Simulate score changes through the full goal-light pipeline")
    add_light_args(simulate_match)
    add_simulation_args(simulate_match)
    simulate_match.add_argument("--state-file", type=Path, help="Optional JSON file for persisted dedupe state")
    simulate_match.set_defaults(func=command_simulate_match)

    force_goal = sub.add_parser("force-goal", help="Queue a forced goal for a running tournament watcher")
    add_force_goal_args(force_goal)
    force_goal.set_defaults(func=command_force_goal)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
