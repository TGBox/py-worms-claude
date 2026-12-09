"""Turn-based match rules on top of the world simulation."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from src.core.constants import (
    AIM_MAX,
    AIM_MIN,
    CHARGE_TIME,
    DEFAULT_WORM_NAMES,
    SETTLE_MIN_TIME,
    SPAWN_CLEARANCE,
    TOOL_ANGLES,
)
from src.core.crates import draw_content
from src.core.entities import JumpKind, MapObject, ObjectKind, Worm
from src.core.events import ChainReaction, CrateSpawned, GameOver, TurnStarted, WeaponFired
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.terrain import Terrain
from src.core.weapons import AimMode, FireContext, WeaponDef, all_weapons, get_behavior, get_weapon
from src.core.world import World

MAX_DT = 1 / 30

# Commands that change the match; recorded for replays and applied by name.
COMMANDS = frozenset(
    {
        "select_weapon",
        "select_weapon_key",
        "move",
        "face",
        "jump",
        "aim",
        "start_charge",
        "release_charge",
        "fire_direct",
        "fire_at",
        "skip_turn",
        "set_fuse",
        "set_bounce",
        "set_target",
        "rotate_tool",
    }
)
FUSE_CHOICES = (1, 2, 3, 4, 5)


class Phase(Enum):
    AIMING = "aiming"  # active worm may move, aim and fire
    RETREAT = "retreat"  # shot fired, short time to move away
    SETTLING = "settling"  # waiting for everything to come to rest
    GAME_OVER = "game_over"


@dataclass(frozen=True)
class Command:
    tick: int
    name: str
    args: tuple[Any, ...] = ()


@dataclass
class TeamConfig:
    name: str
    color: tuple[int, int, int]
    is_ai: bool = False


@dataclass(eq=False)
class Team:
    name: str
    color: tuple[int, int, int]
    is_ai: bool
    worms: list[Worm]
    ammo: dict[str, int] = field(default_factory=dict)
    next_worm: int = 0
    weapon_key: str = "bazooka"

    @property
    def alive(self) -> bool:
        return any(w.alive for w in self.worms)

    @property
    def total_hp(self) -> int:
        return sum(max(0, w.hp) for w in self.worms if w.alive)


class Match:
    def __init__(
        self,
        world: World,
        teams: list[Team],
        rng: RngStreams,
        scheme: GameScheme | None = None,
    ) -> None:
        self.world = world
        self.teams = teams
        self.rng = rng
        self.scheme = scheme or world.scheme
        for team in teams:
            for weapon in all_weapons():
                team.ammo.setdefault(weapon.key, self.scheme.weapon(weapon.key).ammo)
        self.phase = Phase.SETTLING
        self.team_index = -1
        self.active_worm: Worm = teams[0].worms[0]
        self.turn_timer = self.scheme.turn.turn_time
        self.phase_timer = 0.0
        self.power = 0.0
        self.charging = False
        self.shots_left = 0
        self.winner: Team | None = None
        self.turn_number = 0
        self.round_number = 0
        self.tick = 0
        self.log: list[Command] = []
        self.fuse = 3  # seconds, for weapons with an adjustable fuse (keys 1-5)
        self.bounce_low = False  # "-" / "+"
        self.target: tuple[float, float] | None = None  # chosen point (homing missile)
        self.tool_rotation = 0  # girder rotation step
        self.stats: dict[str, Any] = {"longest_chain": 0, "chains": 0, "crates": 0}
        self._crate_rolled = False
        world.crate_handler = self._collect_crate
        world.bus.subscribe(ChainReaction, self._on_chain)
        self._start_next_turn()

    @classmethod
    def create(
        cls,
        configs: list[TeamConfig],
        terrain: Terrain,
        seed: int,
        scheme: GameScheme | None = None,
    ) -> "Match":
        scheme = scheme or GameScheme()
        rng = RngStreams(seed)
        world = World(terrain, scheme, rng.stream("objects"))
        count = scheme.worms.count
        positions = world.spawn_positions(len(configs) * count, rng.stream("spawn"))
        rng.stream("spawn").shuffle(positions)
        names = list(DEFAULT_WORM_NAMES)
        rng.stream("names").shuffle(names)
        teams = []
        for team_index, config in enumerate(configs):
            worms = []
            for _ in range(count):
                x, y = positions.pop()
                name = names.pop() if names else f"Wurm {len(world.worms) + 1}"
                facing = 1 if x < terrain.width / 2 else -1
                worm = Worm(name, team_index, hp=scheme.worms.hp, facing=facing, x=x, y=y)
                worms.append(world.add_worm(worm))
            teams.append(Team(config.name, config.color, config.is_ai, worms))
        world.place_objects(ObjectKind.BARREL, scheme.objects.barrels, SPAWN_CLEARANCE)
        world.place_objects(ObjectKind.MINE, scheme.objects.mines, SPAWN_CLEARANCE)
        return cls(world, teams, rng, scheme)

    # ------------------------------------------------------------ queries
    @property
    def active_team(self) -> Team:
        return self.teams[self.team_index]

    @property
    def weapon(self) -> WeaponDef:
        return get_weapon(self.active_team.weapon_key)

    def ammo(self, weapon: WeaponDef, team: Team | None = None) -> int:
        return (team or self.active_team).ammo.get(weapon.key, -1)

    def is_available(self, weapon: WeaponDef, team: Team | None = None) -> bool:
        """Has ammo and its scheme delay (in rounds) has passed."""
        delayed = self.round_number <= self.scheme.weapon(weapon.key).delay
        return self.ammo(weapon, team) != 0 and not delayed

    def has_ammo(self, weapon: WeaponDef) -> bool:
        return self.is_available(weapon)

    @property
    def can_act(self) -> bool:
        return self.phase == Phase.AIMING and self.active_worm.alive

    @property
    def can_move(self) -> bool:
        return self.phase in (Phase.AIMING, Phase.RETREAT) and self.active_worm.alive

    # ----------------------------------------------------------- commands
    def _record(self, name: str, *args: Any) -> None:
        self.log.append(Command(self.tick, name, args))

    def apply(self, command: Command) -> None:
        """Execute a recorded command (replays, tests)."""
        if command.name not in COMMANDS:
            raise ValueError(f"Unbekannter Befehl '{command.name}'")
        getattr(self, command.name)(*command.args)

    def select_weapon(self, index: int) -> None:
        weapons = all_weapons()
        if 0 <= index < len(weapons):
            self.select_weapon_key(weapons[index].key)

    def select_weapon_key(self, key: str) -> None:
        weapon = get_weapon(key)
        locked = self.shots_left > 0  # a multi-shot weapon is half used
        if self.can_act and not self.charging and not locked and self.is_available(weapon):
            if self.active_team.weapon_key != key:
                self._record("select_weapon_key", key)
            self.active_team.weapon_key = key

    def move(self, direction: int, dt: float) -> None:
        if self.can_move and not self.charging:
            self._record("move", direction, dt)
            self.world.walk(self.active_worm, direction, dt)

    def face(self, direction: int) -> None:
        if self.can_move and not self.charging:
            self._record("face", direction)
            self.active_worm.facing = direction

    def jump(self, kind: str = "forward") -> None:
        """kind: "forward", "high" or "backflip" (strings keep the command log serializable)."""
        if self.can_move and not self.charging:
            self._record("jump", kind)
            self.world.jump(self.active_worm, JumpKind(kind))

    def aim(self, delta: float) -> None:
        if self.can_act:
            self._record("aim", delta)
            worm = self.active_worm
            worm.aim = max(AIM_MIN, min(AIM_MAX, worm.aim + delta))

    def set_fuse(self, seconds: int) -> None:
        if self.can_act and seconds in FUSE_CHOICES and seconds != self.fuse:
            self._record("set_fuse", seconds)
            self.fuse = seconds

    def set_bounce(self, low: bool) -> None:
        if self.can_act and bool(low) != self.bounce_low:
            self._record("set_bounce", bool(low))
            self.bounce_low = bool(low)

    def set_target(self, x: float, y: float) -> None:
        """Choose the target point of a weapon that needs one (homing missile)."""
        if self.can_act and self.weapon.needs_target and not self.charging:
            self._record("set_target", x, y)
            self.target = (x, y)

    def rotate_tool(self, step: int) -> None:
        if self.can_act:
            self._record("rotate_tool", step)
            self.tool_rotation = (self.tool_rotation + step) % TOOL_ANGLES

    @property
    def needs_target(self) -> bool:
        return self.weapon.needs_target and self.target is None

    def start_charge(self) -> None:
        if self.needs_target:
            return
        if self.can_act and self.weapon.aim == AimMode.CHARGED and not self.charging:
            self._record("start_charge")
            self.charging = True
            self.power = 0.0

    def release_charge(self) -> None:
        if not self.charging or not self.can_act:
            return
        self._record("release_charge")
        self.charging = False
        self._fire(power=self.power)

    def fire_direct(self) -> None:
        if self.can_act and self.weapon.aim in (AimMode.ANGLE, AimMode.NONE):
            self._record("fire_direct")
            self._fire()

    def fire_at(self, target_x: float, target_y: float | None = None) -> None:
        if self.can_act and self.weapon.aim == AimMode.TARGET_POINT:
            self._record("fire_at", target_x, target_y)
            self._fire(target_x=target_x, target_y=target_y)

    def skip_turn(self) -> None:
        if self.can_act:
            self._record("skip_turn")
            self._begin_settling()

    # ------------------------------------------------------------- update
    def update(self, dt: float) -> None:
        dt = min(dt, MAX_DT)
        self.tick += 1
        self.world.update(dt)
        if self.phase == Phase.GAME_OVER:
            return
        worm = self.active_worm
        worm_out = not worm.alive or worm.damage_taken > 0
        if self.phase in (Phase.AIMING, Phase.RETREAT) and worm_out:
            self._begin_settling()
            return
        if self.phase == Phase.AIMING:
            self.turn_timer -= dt
            if self.charging:
                self.power = min(1.0, self.power + dt / CHARGE_TIME)
                if self.power >= 1.0:
                    self.charging = False
                    self._fire(power=1.0)
            if self.phase == Phase.AIMING and self.turn_timer <= 0:
                self._begin_settling()
        elif self.phase == Phase.RETREAT:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                self._begin_settling()
        elif self.phase == Phase.SETTLING:
            self.phase_timer -= dt
            if self.phase_timer <= 0 and self.world.is_settled():
                dying = [w for w in self.world.worms if w.alive and w.hp <= 0]
                if dying:
                    for doomed in dying:
                        self.world.kill_worm(doomed)
                    self.phase_timer = SETTLE_MIN_TIME
                elif not self._crate_rolled and len([t for t in self.teams if t.alive]) > 1:
                    self._crate_rolled = True
                    if self._maybe_drop_crate():
                        self.phase_timer = SETTLE_MIN_TIME
                else:
                    self._start_next_turn()

    # ------------------------------------------------------------ helpers
    def _fire(
        self, power: float = 1.0, target_x: float | None = None, target_y: float | None = None
    ) -> None:
        weapon = self.weapon
        team = self.active_team
        strength = self.scheme.weapon(weapon.key).power
        if weapon.needs_target and self.target is not None:
            target_x, target_y = self.target
        context = FireContext.for_worm(
            self.world,
            self.active_worm,
            weapon,
            power,
            target_x,
            strength,
            target_y=target_y,
            fuse=float(self.fuse),
            bounce_low=self.bounce_low,
            rotation=self.tool_rotation,
        )
        self.charging = False
        self.power = 0.0
        if get_behavior(weapon.behavior).fire(context) is False:
            return  # e.g. teleport into rock: nothing happens, the turn goes on
        self.world.bus.emit(WeaponFired(self.active_worm, weapon.key))
        if self.shots_left <= 0:
            self.shots_left = weapon.shots_per_turn
        self.shots_left -= 1
        if self.shots_left > 0:
            return  # more shots: the worm keeps acting
        if team.ammo.get(weapon.key, -1) > 0:
            team.ammo[weapon.key] -= 1
        if not self.is_available(weapon):
            team.weapon_key = all_weapons()[0].key
        if not weapon.ends_turn:
            return  # a tool: the turn goes on
        self.phase = Phase.RETREAT
        self.phase_timer = self.scheme.turn.retreat_time

    # ------------------------------------------------------- crates & stats
    def _collect_crate(self, worm: Worm, crate: MapObject) -> None:
        content = crate.content
        self.stats["crates"] += 1
        if content is None or content.weapon_key is None:
            return
        team = self.teams[worm.team_index]
        ammo = team.ammo.get(content.weapon_key, 0)
        if ammo >= 0:
            team.ammo[content.weapon_key] = ammo + content.amount

    def _on_chain(self, event: ChainReaction) -> None:
        self.stats["chains"] += 1
        self.stats["longest_chain"] = max(self.stats["longest_chain"], event.count)

    def _maybe_drop_crate(self) -> bool:
        """Roll for a crate between turns; returns True when one was dropped."""
        crates = self.scheme.crates
        rng = self.rng.stream("crates")
        on_map = sum(1 for o in self.world.objects if o.kind == ObjectKind.CRATE)
        if on_map >= crates.max_on_map or rng.random() >= crates.chance:
            return False
        terrain = self.world.terrain
        for _ in range(40):
            x = rng.uniform(40, terrain.width - 40)
            top = terrain.surface_y(x)
            if top is None or top > self.world.water_level - 30 or top < 60:
                continue
            crate = MapObject(
                ObjectKind.CRATE,
                x=x,
                y=max(-20.0, top - 220.0),
                parachute=True,
                content=draw_content(rng, self.scheme),
                radius=8.0,
            )
            self.world.add_object(crate)
            self.world.bus.emit(CrateSpawned(x, top))
            return True
        return False

    def _begin_settling(self) -> None:
        self.phase = Phase.SETTLING
        self.phase_timer = SETTLE_MIN_TIME
        self.charging = False
        self.power = 0.0

    def _start_next_turn(self) -> None:
        alive_teams = [t for t in self.teams if t.alive]
        if len(alive_teams) <= 1:
            self.phase = Phase.GAME_OVER
            self.winner = alive_teams[0] if alive_teams else None
            winner_index = self.teams.index(self.winner) if self.winner else None
            self.world.bus.emit(GameOver(winner_index))
            return
        count = len(self.teams)
        for offset in range(1, count + 1):
            index = (self.team_index + offset) % count
            if self.teams[index].alive:
                if index <= self.team_index or self.team_index < 0:
                    self.round_number += 1
                self.team_index = index
                break
        team = self.active_team
        for offset in range(len(team.worms)):
            index = (team.next_worm + offset) % len(team.worms)
            if team.worms[index].alive:
                self.active_worm = team.worms[index]
                team.next_worm = (index + 1) % len(team.worms)
                break
        for worm in self.world.worms:
            worm.damage_taken = 0
        if not self.is_available(self.weapon):
            team.weapon_key = next(
                (w.key for w in all_weapons() if self.is_available(w)), all_weapons()[0].key
            )
        wind_max = self.scheme.environment.wind_max
        self.world.wind = round(self.rng.stream("wind").uniform(-1.0, 1.0), 2) if wind_max else 0.0
        self.turn_timer = self.scheme.turn.turn_time
        self.power = 0.0
        self.charging = False
        self.shots_left = 0
        self.target = None
        self._crate_rolled = False
        self.active_worm.parachute = False
        self.phase = Phase.AIMING
        self.turn_number += 1
        self.world.bus.emit(TurnStarted(self.team_index, self.active_worm, self.turn_number))


def replay(match: Match, log: list[Command], ticks: int, dt: float) -> Match:
    """Re-run a match from its initial state by applying a command log tick by tick."""
    by_tick: dict[int, list[Command]] = {}
    for command in log:
        by_tick.setdefault(command.tick, []).append(command)
    for _ in range(ticks):
        for command in by_tick.get(match.tick, ()):
            match.apply(command)
        match.update(dt)
    return match
