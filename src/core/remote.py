"""Remote matches by turn files (Play-by-Mail, plan 5b, B.7).

The whole match travels in one small JSON file: the setup plus the input commands of every
turn. Opening it replays all turns deterministically, checks the state checksum after each turn
and continues where the last player stopped. No server, no network.
"""

import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.core import mods, native
from src.core.constants import SIM_DT
from src.core.match import Command, Match, Phase, TeamConfig
from src.core.persistence import load_json, migrate, register_migration, user_dir
from src.core.record import state_crc
from src.core.scheme import GameScheme
from src.core.teams import Handicap
from src.core.terrain import Terrain

TURN_VERSION = 2  # 2: active mods (plan 2, phase 14)
TURN_KIND = "turn"
SUFFIX = ".wurmzug"
MAX_TURN_TICKS = 60 * 60 * 10  # safety net: no turn lasts 10 minutes


class RemoteError(Exception):
    """A turn file cannot be continued (German message for the player)."""


@dataclass
class TurnEntry:
    number: int
    team: int
    commands: list[Command]  # ticks relative to the turn start
    checksum_after: str


@dataclass
class RemoteGame:
    game_id: str
    seed: int
    map_name: str
    scheme: dict[str, Any]
    teams: list[dict[str, Any]]  # name, color, is_ai, difficulty, personality, hp, owner
    turns: list[TurnEntry] = field(default_factory=list)
    game_version: str = ""
    kernel: str = ""
    mods_hash: str = ""  # fingerprint of the mods the game needs ("" = none)
    mods: list[dict[str, str]] = field(default_factory=list)

    # ------------------------------------------------------------------ setup
    @classmethod
    def new(
        cls,
        seed: int,
        map_name: str,
        scheme: GameScheme,
        configs: list[TeamConfig],
        owners: list[int],
        game_version: str = "",
    ) -> "RemoteGame":
        teams = []
        for config, owner in zip(configs, owners, strict=True):
            teams.append(
                {
                    "name": config.name,
                    "color": list(config.color),
                    "is_ai": config.is_ai,
                    "difficulty": config.difficulty,
                    "personality": config.personality,
                    "hp": config.handicap.hp_percent,
                    "time": config.handicap.time_percent,
                    "worms": config.profile.worm_names(scheme.worms.count)
                    if config.profile
                    else [],
                    "owner": owner,
                }
            )
        return cls(
            uuid.uuid4().hex[:12],
            seed,
            map_name,
            scheme.to_dict(),
            teams,
            game_version=game_version,
            kernel=backend_tag(),
            mods_hash=mods.fingerprint(),
            mods=mods.summary(),
        )

    def configs(self) -> list[TeamConfig]:
        from src.core.teams import TeamProfile, WormProfile

        result = []
        for team in self.teams:
            profile = None
            if team.get("worms"):
                profile = TeamProfile(
                    str(team["name"]), worms=[WormProfile(n) for n in team["worms"]]
                )
            result.append(
                TeamConfig(
                    str(team["name"]),
                    tuple(team["color"]),  # type: ignore[arg-type]
                    bool(team["is_ai"]),
                    difficulty=str(team.get("difficulty", "mittel")),
                    personality=str(team.get("personality", "ausgewogen")),
                    handicap=Handicap(int(team.get("hp", 100)), int(team.get("time", 100))),
                    profile=profile,
                )
            )
        return result

    def game_scheme(self) -> GameScheme:
        return GameScheme.from_dict(self.scheme)

    def create_match(self, terrain: Terrain) -> Match:
        try:
            mods.require(self.mods_hash, self.mods)
        except mods.ModError as error:
            raise RemoteError(str(error)) from error
        return Match.create(self.configs(), terrain, self.seed, self.game_scheme())

    def owner(self, team_index: int) -> int:
        return int(self.teams[team_index]["owner"])

    # ------------------------------------------------------------------ files
    def to_dict(self) -> dict[str, Any]:
        return {
            "version": TURN_VERSION,
            "kind": TURN_KIND,
            "game_id": self.game_id,
            "game_version": self.game_version,
            "kernel": self.kernel,
            "mods_hash": self.mods_hash,
            "mods": self.mods,
            "setup": {
                "seed": self.seed,
                "map": self.map_name,
                "scheme": self.scheme,
                "teams": self.teams,
            },
            "turns": [
                {
                    "number": t.number,
                    "team": t.team,
                    "commands": _pack(t.commands),
                    "checksum_after": t.checksum_after,
                }
                for t in self.turns
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RemoteGame":
        data = migrate(TURN_KIND, data, TURN_VERSION)
        if data.get("kind") != TURN_KIND:
            raise RemoteError("Das ist keine Zugdatei.")
        setup = data["setup"]
        game = cls(
            str(data["game_id"]),
            int(setup["seed"]),
            str(setup["map"]),
            dict(setup["scheme"]),
            list(setup["teams"]),
            game_version=str(data.get("game_version", "")),
            kernel=str(data.get("kernel", "")),
            mods_hash=str(data.get("mods_hash", "")),
            mods=list(data.get("mods", [])),
        )
        for turn in data.get("turns", []):
            game.turns.append(
                TurnEntry(
                    int(turn["number"]),
                    int(turn["team"]),
                    _unpack(turn["commands"]),
                    str(turn["checksum_after"]),
                )
            )
        return game

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(self.to_dict(), separators=(",", ":"), ensure_ascii=False)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(path)
        return path

    @classmethod
    def load(cls, path: Path) -> "RemoteGame":
        try:
            return cls.from_dict(load_json(path))
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise RemoteError(f"Zugdatei kann nicht gelesen werden: {error}") from error


@register_migration(TURN_KIND, 1)
def _turns_without_mods(data: dict[str, Any]) -> dict[str, Any]:
    """Version 1 had no mods: such games need a game without active mods."""
    data.setdefault("mods_hash", "")
    data.setdefault("mods", [])
    return data


def backend_tag() -> str:
    return f"{native.backend_name().lower()}-{native.KERNEL_VERSION}"


def _pack(commands: list[Command]) -> list[list[Any]]:
    """Run-length encoding: the same command on consecutive ticks becomes one entry."""
    packed: list[list[Any]] = []
    for command in commands:
        last = packed[-1] if packed else None
        if (
            last is not None
            and last[1] == command.name
            and last[2] == list(command.args)
            and last[0] + last[3] == command.tick
        ):
            last[3] += 1
        else:
            packed.append([command.tick, command.name, list(command.args), 1])
    return packed


def _unpack(packed: list[list[Any]]) -> list[Command]:
    commands = []
    for tick, name, args, count in packed:
        for offset in range(int(count)):
            commands.append(Command(int(tick) + offset, str(name), tuple(args)))
    return commands


# --------------------------------------------------------------------- playback
@dataclass
class Session:
    """A remote game opened by one player (`me` = owner number)."""

    game: RemoteGame
    me: int
    match: Match
    turn_start_tick: int = 0
    turn_start_log: int = 0
    turn_number: int = 0
    turn_team: int = 0

    @property
    def my_turn(self) -> bool:
        return (
            self.match.phase != Phase.GAME_OVER
            and self.game.owner(self.match.team_index) == self.me
        )

    def mark_turn_start(self) -> None:
        self.turn_start_tick = self.match.tick
        self.turn_start_log = len(self.match.log)
        self.turn_number = self.match.turn_number
        self.turn_team = self.match.team_index

    @property
    def turn_over(self) -> bool:
        """The turn that started at the last mark has ended."""
        match = self.match
        return match.turn_number > self.turn_number or match.phase == Phase.GAME_OVER


def play_turn(match: Match, commands: list[Command], start_tick: int) -> None:
    """Apply one recorded turn and run until the next turn starts (or the game ends)."""
    number = match.turn_number
    by_tick: dict[int, list[Command]] = {}
    for command in commands:
        by_tick.setdefault(start_tick + command.tick, []).append(command)
    for _ in range(MAX_TURN_TICKS):
        for command in by_tick.get(match.tick, ()):
            match.apply(command)
        match.update(SIM_DT)
        if match.turn_number > number or match.phase == Phase.GAME_OVER:
            return
    raise RemoteError(f"Zug {number} endet nicht – Datei beschädigt?")


def open_game(
    game: RemoteGame,
    me: int,
    terrain: Terrain,
    on_turn: Callable[[Match, TurnEntry], None] | None = None,
) -> Session:
    """Replay every turn of the file, checking each checksum. Raises RemoteError on mismatch."""
    match = game.create_match(terrain)
    for entry in game.turns:
        if match.phase == Phase.GAME_OVER:
            break
        if entry.number != match.turn_number:
            raise RemoteError(
                f"Zug {entry.number} passt nicht zum Spielstand ({match.turn_number})."
            )
        if on_turn is not None:
            on_turn(match, entry)
        play_turn(match, entry.commands, match.tick)
        if state_crc(match) != entry.checksum_after:
            raise RemoteError(
                f"Abweichung in Zug {entry.number}: Die Partie läuft hier anders als beim "
                f"Absender (Spielversion {game.game_version or '?'}, Physik {game.kernel or '?'}; "
                f"hier Physik {backend_tag()}). Bitte gleiche Version verwenden."
            )
    session = Session(game, me, match)
    session.mark_turn_start()
    return session


def record_turn(session: Session) -> TurnEntry:
    """After the local player's turn ended (next turn started): add it to the game."""
    match = session.match
    commands = [
        Command(c.tick - session.turn_start_tick, c.name, c.args)
        for c in match.log[session.turn_start_log :]
    ]
    entry = TurnEntry(session.turn_number, session.turn_team, commands, state_crc(match))
    session.game.turns.append(entry)
    session.mark_turn_start()
    return entry


def remote_dir() -> Path:
    return user_dir("remote")


def game_path(game: RemoteGame) -> Path:
    return remote_dir() / f"partie_{game.game_id}{SUFFIX}"


def list_games() -> list[tuple[Path, RemoteGame]]:
    games = []
    for path in sorted(remote_dir().glob(f"*{SUFFIX}"), key=lambda p: -p.stat().st_mtime):
        try:
            games.append((path, RemoteGame.load(path)))
        except RemoteError:
            continue
    return games


def my_player(game: RemoteGame) -> int:
    """Which owner number this computer plays (remembered per game; the creator is 0)."""
    index_path = remote_dir() / "spieler.json"
    try:
        known = load_json(index_path) if index_path.is_file() else {}
    except (OSError, ValueError, TypeError):
        known = {}
    if game.game_id in known.get("games", {}):
        return int(known["games"][game.game_id])
    # A game we did not create: we are the owner of the team that moves next.
    return 1


def remember_player(game: RemoteGame, player: int) -> None:
    from src.core.persistence import save_json

    index_path = remote_dir() / "spieler.json"
    try:
        known = load_json(index_path) if index_path.is_file() else {}
    except (OSError, ValueError, TypeError):
        known = {}
    known.setdefault("version", 1)
    known.setdefault("games", {})[game.game_id] = player
    save_json(index_path, known)
