"""Things that happen between turns: round hazards, sudden death and party rules (Phase 4).

Every random choice comes from the named streams "weather" and "party", so replays and turn
files stay deterministic.
"""

from typing import TYPE_CHECKING

from src.core.constants import SPAWN_CLEARANCE
from src.core.entities import ObjectKind, Projectile
from src.core.events import Lightning, PartyRuleStarted, SuddenDeathStarted
from src.core.scheme import PARTY_RULES
from src.core.weapons import Category, WeaponDef

if TYPE_CHECKING:
    from src.core.match import Match

LIGHTNING_BLAST = (24.0, 22)
METEOR = {"radius": 28.0, "damage": 24, "speed": 280.0}
MIN_WATER_LEVEL = 120  # water never rises higher than this (px from the top)
PARTY_MOON = 0.5
PARTY_WIND = 2.0
PARTY_CRATES = 3
PARTY_MINES = 5


def next_turn_starts_round(match: "Match") -> bool:
    """Mirror of the team rotation in Match._start_next_turn."""
    count = len(match.teams)
    for offset in range(1, count + 1):
        index = (match.team_index + offset) % count
        if match.teams[index].alive:
            return index <= match.team_index or match.team_index < 0
    return False


def between_turns(match: "Match") -> bool:
    """Run the between-turn events; True if something happened that has to settle first."""
    happened = False
    if match.sudden_death and match.scheme.sudden_death.mode in ("wasser", "beides"):
        happened |= raise_water(match, match.scheme.sudden_death.water_rise)
    if next_turn_starts_round(match) and match.round_number >= 1:
        happened |= round_hazards(match)
        update_party_rule(match, match.round_number + 1)
    return happened


def raise_water(match: "Match", amount: int) -> bool:
    world = match.world
    if amount <= 0 or world.water_level <= MIN_WATER_LEVEL:
        return False
    world.water_level = max(float(MIN_WATER_LEVEL), world.water_level - amount)
    return True


def round_hazards(match: "Match") -> bool:
    env = match.scheme.environment
    world = match.world
    rng = match.rng.stream("weather")
    happened = raise_water(match, env.water_rise)
    terrain = world.terrain
    for _ in range(env.lightning):
        x = rng.uniform(30, terrain.width - 30)
        top = terrain.surface_y(x)
        y = float(top) if top is not None and top < world.water_level else world.water_level
        world.bus.emit(Lightning(x, y))
        radius, damage = LIGHTNING_BLAST
        world.explode(x, y, radius, damage, source="blitz")
        happened = True
    for i in range(env.meteors):
        x = rng.uniform(60, terrain.width - 60)
        vx = rng.uniform(-90, 90)
        world.add_projectile(
            Projectile(
                "meteor",
                x=x,
                y=-40.0 - 60 * i,
                vx=vx,
                vy=METEOR["speed"],
                explosion_radius=METEOR["radius"],
                damage=int(METEOR["damage"]),
                wind_factor=0.3,
            )
        )
        happened = True
    return happened


def check_sudden_death(match: "Match") -> None:
    """Called at turn start: switch sudden death on once the match time has run out."""
    options = match.scheme.sudden_death
    if match.sudden_death or not options.enabled:
        return
    if match.elapsed < options.after_minutes * 60:
        return
    match.sudden_death = True
    match.world.bus.emit(SuddenDeathStarted(options.mode))
    if options.mode in ("hp1", "beides"):
        for worm in match.world.worms:
            if worm.alive:
                worm.hp = 1


# -------------------------------------------------------------------- party rules
def update_party_rule(match: "Match", upcoming_round: int) -> None:
    rules = match.scheme.rules
    if not rules.party:
        return
    if (upcoming_round - 1) % rules.party_every != 0:
        return
    clear_party_rule(match)
    allowed = [key for key in rules.party_rules if key in PARTY_RULES]
    if not allowed:
        return
    key = match.rng.stream("party").choice(allowed)
    apply_party_rule(match, key)


def apply_party_rule(match: "Match", key: str) -> None:
    world = match.world
    match.party_rule = key
    if key == "mond":
        world.gravity = world.base_gravity * PARTY_MOON
    elif key == "doppelwind":
        world.wind_acceleration = match.base_wind_acceleration * PARTY_WIND
    elif key == "glatteis":
        world.ice = True
    elif key == "kistenregen":
        for _ in range(PARTY_CRATES):
            match.drop_crate(force=True)
    elif key == "minenfeld":
        world.place_objects(ObjectKind.MINE, PARTY_MINES, SPAWN_CLEARANCE)
    elif key == "broeselboden":
        world.collapse_override = "voll"
    world.bus.emit(PartyRuleStarted(key, PARTY_RULES[key]))


def clear_party_rule(match: "Match") -> None:
    world = match.world
    match.party_rule = None
    world.gravity = world.base_gravity
    world.wind_acceleration = match.base_wind_acceleration
    world.ice = match.scheme.terrain.theme == "eis"
    world.collapse_override = None


def weapon_allowed(match: "Match", weapon: WeaponDef) -> bool:
    """Build phase and party rules can restrict the weapons of a round."""
    if match.round_number <= match.scheme.rules.build_rounds:
        return weapon.category == Category.TOOL
    if match.party_rule == "nahkampf":
        return weapon.category in (Category.MELEE, Category.TOOL)
    return True


def unlimited_ammo(match: "Match") -> bool:
    return match.party_rule == "unbegrenzt"


def turn_time(match: "Match") -> float:
    time = match.scheme.turn.turn_time
    return time * 0.5 if match.party_rule == "halbezeit" else time
