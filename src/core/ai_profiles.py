"""AI difficulty levels (plan 5.4, B.5) and personalities (plan 5.7)."""

from dataclasses import dataclass

from src.core.constants import AIM_MAX, AIM_MIN
from src.core.weapons import Category, WeaponDef


def _aims(count: int) -> list[float]:
    step = (AIM_MAX - AIM_MIN) / (count - 1)
    return [round(AIM_MIN + step * i, 3) for i in range(count)]


def _powers(count: int) -> list[float]:
    return [round(0.3 + 0.7 * i / (count - 1), 3) for i in range(count)]


@dataclass(frozen=True)
class AIProfile:
    key: str
    noise: float  # standard deviation of aim angle and power
    wind_knowledge: float  # share of the real wind the AI takes into account
    aims: tuple[float, ...]
    powers: tuple[float, ...]
    knowledge: int  # 0..4: which weapons the AI knows (see knows())
    movement: str  # "nein" | "laufen" | "springen"
    ally_penalty: float  # multiplier on own/ally damage in the score
    nearest_only: bool  # only shoots at the nearest enemy
    kill_bonus: float  # multiplier on the kill bonus
    think_steps: int  # candidates evaluated per frame
    tools: frozenset[str] = frozenset()  # tools and modifiers the level uses (plan 2, B.2.4)

    def knows(self, weapon: WeaponDef) -> bool:
        if weapon.category == Category.TOOL:
            return weapon.key in self.tools
        if self.knowledge >= 4:
            return True
        if weapon.key in ("bazooka", "grenade"):
            return True
        allowed: set[Category] = set()
        if self.knowledge >= 1:
            allowed |= {Category.RIFLE}
        if self.knowledge >= 2:
            allowed |= {Category.PLACED, Category.AIR, Category.ARTILLERY}
        if self.knowledge >= 3:
            allowed |= {Category.MELEE, Category.ANIMAL}
        if self.knowledge == 1 and weapon.key in ("mortar", "cluster"):
            return True
        return weapon.category in allowed


HEAVY_DAMAGE = 50  # "big single hit" for the avenger's preference
FIRE_WEAPONS = frozenset({"molotov", "napalm", "firepunch"})  # the pyromaniac's favourites
MEDIUM_TOOLS = frozenset({"teleport", "parachute", "girder"})  # plan 2, C.3.3
ALL_TOOLS = MEDIUM_TOOLS | {
    "rope",
    "bungee",
    "jetpack",
    "blowtorch",
    "jackhammer",
    "drill",
    "lowgravity",
    "doubledamage",
    "fastwalk",
    "lasersight",
    "selectworm",
}

PROFILES = {
    "anfaenger": AIProfile(
        "anfaenger", 0.4, 0.0, tuple(_aims(10)), tuple(_powers(5)), 0, "nein", 0.5, True, 1.0, 40
    ),
    "leicht": AIProfile(
        "leicht", 0.16, 0.4, tuple(_aims(16)), tuple(_powers(6)), 1, "nein", 1.0, True, 1.0, 40
    ),
    "mittel": AIProfile(
        "mittel",
        0.09,
        0.7,
        tuple(_aims(26)),
        tuple(_powers(8)),
        2,
        "laufen",
        1.5,
        False,
        1.0,
        40,
        MEDIUM_TOOLS,
    ),
    "schwer": AIProfile(
        "schwer",
        0.03,
        0.9,
        tuple(_aims(36)),
        tuple(_powers(10)),
        3,
        "springen",
        1.5,
        False,
        1.5,
        60,
        ALL_TOOLS,
    ),
    "experte": AIProfile(
        "experte",
        0.004,
        1.0,
        tuple(_aims(48)),
        tuple(_powers(12)),
        4,
        "springen",
        1.5,
        False,
        2.0,
        80,
        ALL_TOOLS,
    ),
}


@dataclass(frozen=True)
class Personality:
    key: str
    barrel_bonus: float = 1.0  # impact near barrels/mines
    cluster_bonus: float = 1.0
    self_penalty: float = 1.0  # extra weight on damage to the shooter itself
    keep_distance: float = 0.0  # px: impacts closer to the shooter are worth less
    revenge_bonus: float = 1.0
    close_bonus: float = 1.0  # melee and placed weapons
    move_cost: float = 1.0
    crate_value: float = 0.0  # score per crate reached by walking
    retreat: float = 1.0  # retreat distance factor
    special_bonus: float = 1.0  # special weapons and fire (plan 2, 12.9)
    tool_bonus: float = 1.0  # gain of repositioning tools (moving into cover)
    heavy_bonus: float = 1.0  # weapons with a big single hit (>= HEAVY_DAMAGE)


PERSONALITY_PROFILES = {
    "ausgewogen": Personality("ausgewogen"),
    "pyromane": Personality(
        "pyromane", barrel_bonus=1.4, cluster_bonus=1.2, special_bonus=1.3
    ),
    "feigling": Personality(
        "feigling", self_penalty=3.0, keep_distance=300.0, retreat=1.8, tool_bonus=1.5
    ),
    "raecher": Personality("raecher", revenge_bonus=1.5, heavy_bonus=1.25),
    "draufgaenger": Personality("draufgaenger", close_bonus=1.3, move_cost=0.5),
    "sammler": Personality("sammler", crate_value=25.0),
}


def profile(key: str) -> AIProfile:
    return PROFILES.get(key, PROFILES["mittel"])


def personality(key: str) -> Personality:
    return PERSONALITY_PROFILES.get(key, PERSONALITY_PROFILES["ausgewogen"])
