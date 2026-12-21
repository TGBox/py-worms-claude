"""Match records: setup + input log, saved as JSON (F9, replays, turn files, bug reports).

A record is enough to replay a match exactly, because the simulation is deterministic (seed,
named RNG streams, fixed time step, platform-independent maths).
"""

import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.core import mods
from src.core.constants import SIM_DT
from src.core.match import Command, Match, TeamConfig, replay
from src.core.persistence import load_json, migrate, register_migration, save_json
from src.core.scheme import GameScheme
from src.core.terrain import Terrain

RECORD_VERSION = 2  # 2: active mods (plan 2, phase 14)
RECORD_KIND = "record"


@dataclass
class MatchSetup:
    seed: int
    map_name: str
    scheme: dict[str, Any]
    teams: list[dict[str, Any]]  # name, color, is_ai (+ later: profile data)
    mods_hash: str = ""  # fingerprint of the active mods ("" = none)
    mods: list[dict[str, str]] = field(default_factory=list)  # id, name, version

    @classmethod
    def from_match(cls, match: Match, map_name: str) -> "MatchSetup":
        teams = [{"name": t.name, "color": list(t.color), "is_ai": t.is_ai} for t in match.teams]
        setup = cls(match.rng.seed, map_name, match.scheme.to_dict(), teams)
        setup.mods_hash, setup.mods = mods.fingerprint(), mods.summary()
        return setup

    def configs(self) -> list[TeamConfig]:
        return [
            TeamConfig(str(t["name"]), tuple(t["color"]), bool(t["is_ai"]))  # type: ignore[arg-type]
            for t in self.teams
        ]

    def game_scheme(self) -> GameScheme:
        return GameScheme.from_dict(self.scheme)

    def create(self, terrain: Terrain) -> Match:
        mods.require(self.mods_hash, self.mods)  # ModError if other mods are active
        return Match.create(self.configs(), terrain, self.seed, self.game_scheme())


@dataclass
class MatchRecord:
    setup: MatchSetup
    commands: list[Command] = field(default_factory=list)
    ticks: int = 0
    checksum: str = ""  # state_crc after `ticks`

    @classmethod
    def from_match(cls, match: Match, map_name: str) -> "MatchRecord":
        setup = MatchSetup.from_match(match, map_name)
        return cls(setup, list(match.log), match.tick, state_crc(match))

    def to_dict(self) -> dict[str, Any]:
        setup = self.setup
        return {
            "version": RECORD_VERSION,
            "kind": RECORD_KIND,
            "setup": {
                "seed": setup.seed,
                "map": setup.map_name,
                "scheme": setup.scheme,
                "teams": setup.teams,
                "mods_hash": setup.mods_hash,
                "mods": setup.mods,
            },
            "commands": [[c.tick, c.name, list(c.args)] for c in self.commands],
            "ticks": self.ticks,
            "checksum": self.checksum,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MatchRecord":
        data = migrate(RECORD_KIND, data, RECORD_VERSION)
        raw = data["setup"]
        setup = MatchSetup(
            int(raw["seed"]),
            str(raw["map"]),
            dict(raw["scheme"]),
            list(raw["teams"]),
            str(raw.get("mods_hash", "")),
            list(raw.get("mods", [])),
        )
        commands = [Command(int(t), str(n), tuple(a)) for t, n, a in data.get("commands", [])]
        return cls(setup, commands, int(data.get("ticks", 0)), str(data.get("checksum", "")))

    def save(self, path: Path) -> Path:
        save_json(path, self.to_dict())
        return path

    @classmethod
    def load(cls, path: Path) -> "MatchRecord":
        return cls.from_dict(load_json(path))

    def replay(self, terrain: Terrain, ticks: int | None = None) -> Match:
        """A fresh match with the commands applied (AI moves are part of the log)."""
        match = self.setup.create(terrain)
        return replay(match, self.commands, self.ticks if ticks is None else ticks, SIM_DT)


@register_migration(RECORD_KIND, 1)
def _record_without_mods(data: dict[str, Any]) -> dict[str, Any]:
    """Version 1 had no mods: such records need a game without active mods."""
    data["setup"].setdefault("mods_hash", "")
    data["setup"].setdefault("mods", [])
    return data


def _h(value: float) -> str:
    return float(value).hex()


def state_crc(match: Match) -> str:
    """Checksum of everything that matters for the further course of the match."""
    world = match.world
    parts: list[Any] = [
        match.tick,
        match.turn_number,
        match.team_index,
        match.phase.value,
        _h(world.wind),
    ]
    for worm in world.worms:
        parts += [_h(worm.x), _h(worm.y), _h(worm.vx), _h(worm.vy), worm.hp, worm.alive]
    for p in world.projectiles:
        parts += [p.weapon_key, _h(p.x), _h(p.y), _h(p.vx), _h(p.vy)]
    for o in world.objects:
        parts += [o.kind.value, _h(o.x), _h(o.y), o.alive, o.hp, o.dud]
    for f in world.fires:
        parts += [_h(f.x), _h(f.y), _h(f.life)]
    for team in match.teams:
        parts += sorted(team.ammo.items())
    crc = zlib.crc32(repr(parts).encode())
    crc = zlib.crc32(bytes(world.terrain.data), crc)
    return f"{crc:08x}"
