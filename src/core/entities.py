"""Worms and projectiles: concrete bodies of the simulation."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from src.core import dmath
from src.core.constants import WORM_RADIUS
from src.core.physics import Body


class WormState(Enum):
    """Movement state of a worm. Purely presentational states (aiming, hurt flash, victory)
    are derived by the renderer from the match instead."""

    IDLE = "idle"
    WALK = "walk"
    JUMP = "jump"
    HIGH_JUMP = "high_jump"
    BACKFLIP = "backflip"
    FALL = "fall"  # airborne without an own jump (knocked away, walked off a ledge)
    ROPE = "rope"  # hanging on the ninja rope or the bungee
    DROWNED = "drowned"
    DEAD = "dead"


AIRBORNE_STATES = frozenset(
    {WormState.JUMP, WormState.HIGH_JUMP, WormState.BACKFLIP, WormState.FALL, WormState.ROPE}
)


class JumpKind(Enum):
    FORWARD = "forward"
    HIGH = "high"
    BACKFLIP = "backflip"


@dataclass(eq=False)
class Worm(Body):
    name: str
    team_index: int
    hp: int = 100
    facing: int = 1
    aim: float = 0.5  # radians above the horizon, relative to facing
    grounded: bool = False
    walk_progress: float = 0.0
    damage_taken: int = 0  # accumulated since the counter was last reset
    state: WormState = WormState.IDLE
    state_time: float = 0.0  # seconds spent in the current state
    walk_distance: float = 0.0  # total px walked, drives the crawl animation
    walked: bool = False  # walked during the current simulation step
    slide_progress: float = 0.0  # ice: sub-pixel sliding distance
    slide_count: int = 0  # consecutive landings on other worms
    parachute: bool = False  # open (or armed) parachute: slow, wind-driven descent
    rope: Any = None  # tools.Rope while hanging on the rope / bungee
    digging: Any = None  # tools.Dig while a digging tool works
    jetpack: float = 0.0  # fuel seconds left (> 0: jetpack switched on)
    bungee: bool = False  # armed: catches the next fall
    frog: bool = False  # Verwandlungsstab: sits out its next turn
    tool_input_x: int = 0  # per-tick intents from the match commands (rope swing, thrust)
    tool_input_y: float = 0.0
    last_source: str = ""  # cause of the last damage this turn (kill statistics)
    last_attacker: "Worm | None" = None
    radius: float = field(default=WORM_RADIUS, kw_only=True)

    def aim_vector(self) -> tuple[float, float]:
        return (dmath.cos(self.aim) * self.facing, -dmath.sin(self.aim))

    def set_state(self, state: WormState) -> None:
        if state != self.state:
            self.state = state
            self.state_time = 0.0


@dataclass(eq=False)
class Projectile(Body):
    weapon_key: str
    explosion_radius: float = 0.0
    damage: int = 0
    wind_factor: float = 0.0
    fuse: float | None = None  # seconds until detonation, None = impact fuse
    bounce: float | None = None  # restitution on terrain hits, None = explode on impact
    owner: Worm | None = None
    age: float = 0.0
    cluster: "ClusterSpec | None" = None  # children spawned at detonation
    homing_target: tuple[float, float] | None = None  # steers towards it after HOMING_DELAY

    @property
    def resting(self) -> bool:
        return self.asleep


@dataclass(frozen=True)
class ClusterSpec:
    """Child projectiles a projectile releases when it detonates (cluster weapons)."""

    count: int
    radius: float
    damage: int
    speed: float
    fuse: float | None = None  # None = impact fuse
    bounce: float | None = None
    spread: float = 1.3  # radians of the upward fan the children are thrown into


class ObjectKind(Enum):
    MINE = "mine"
    BARREL = "barrel"
    CRATE = "crate"


@dataclass(eq=False)
class MapObject(Body):
    """Mine, oil barrel or crate. Moved by the world (gravity, explosions), never by input."""

    kind: ObjectKind
    hp: int = 0  # barrels: damage they take before exploding
    fuse: float | None = None  # mines: ticking after being triggered
    arm_time: float = 0.0  # mines: seconds until proximity triggering is active
    dud: bool = False  # mines: failed to explode
    parachute: bool = False  # crates: falling slowly
    content: "CrateContent | None" = None
    owner: Worm | None = None  # who laid it (statistics)
    radius: float = field(default=6.0, kw_only=True)

    @property
    def settled(self) -> bool:
        return self.asleep and self.fuse is None


@dataclass(frozen=True)
class CrateContent:
    kind: str  # "waffe" | "werkzeug" | "gesundheit" | "falle" | "schatz"
    weapon_key: str | None = None
    amount: int = 1

    def label(self) -> str:
        if self.kind == "gesundheit":
            return f"+{self.amount} Gesundheit"
        if self.kind == "falle":
            return "Falle!"
        if self.kind == "schatz":
            return "Der Schatz!"
        from src.core.weapons import get_weapon

        name = get_weapon(self.weapon_key or "").name
        return f"+{self.amount} {name}"


@dataclass(eq=False)
class Fire:
    """A burning patch: falls onto the ground, hurts worms nearby, burns out."""

    x: float
    y: float
    life: float
    vx: float = 0.0
    vy: float = 0.0
    grounded: bool = False
    tick: float = 0.0  # time until the next damage tick
    source: str = "fire"  # weapon that lit it (Molotow, Napalm), for the statistics
    attacker: Any = None


@dataclass(eq=False)
class Chunk:
    """A loose piece of terrain falling straight down (plan 2, phase 13 and B.4.3).

    `mask` holds width*height cells (1 = solid), row-major, relative to the top-left corner
    (x, y) in world pixels. `origin_x/origin_y` is where it was cut out (texture lookup).
    """

    mask: bytes
    width: int
    height: int
    x: float
    y: float
    origin_x: int
    origin_y: int
    pixels: int
    vy: float = 0.0
    alive: bool = True
    hit: set[int] = field(default_factory=set)  # ids of worms it already struck
    bottoms: tuple[int, ...] = ()  # lowest solid row per column (-1: empty column)

    def __post_init__(self) -> None:
        if not self.bottoms:
            bottoms = []
            for column in range(self.width):
                lowest = -1
                for row in range(self.height - 1, -1, -1):
                    if self.mask[row * self.width + column]:
                        lowest = row
                        break
                bottoms.append(lowest)
            self.bottoms = tuple(bottoms)
