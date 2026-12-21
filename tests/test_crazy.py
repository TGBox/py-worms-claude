"""Phase 7: animals, steerable fliers and crazy weapons (one logic test per weapon)."""

import math
import time

import pytest

from src.core import native
from src.core.constants import WORM_RADIUS
from src.core.entities import MapObject, ObjectKind, Projectile, Worm, WormState
from src.core.events import Confetti, FrogSkipped
from src.core.match import Match, Phase, Team
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.teams import TeamProfile
from src.core.terrain import Terrain
from src.core.weapons import AIKind, all_weapons, get_weapon

DT = 1 / 60
GROUND = 400
STAND_Y = GROUND - WORM_RADIUS - 1


@pytest.fixture(params=["rust", "python"])
def backend(request: pytest.FixtureRequest):  # type: ignore[no-untyped-def]
    if request.param == "rust" and not native.available():
        pytest.skip("Rust-Kernel nicht gebaut")
    if request.param == "python":
        with native.disabled():
            yield request.param
    else:
        yield request.param


def flat_scheme() -> GameScheme:
    scheme = GameScheme()
    scheme.terrain.water_level = 480
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    scheme.worms.fall_damage = False
    return scheme


def make_match(positions: tuple[float, ...] = (300, 600), scheme: GameScheme | None = None):  # type: ignore[no-untyped-def]
    from src.core.world import World

    scheme = scheme or flat_scheme()
    terrain = Terrain(1200, 500)
    for x in range(1200):
        terrain.fill_column(x, GROUND)
    world = World(terrain, scheme)
    for i, x in enumerate(positions):
        world.add_worm(Worm(f"W{i}", i % 2, x=x, y=STAND_Y, grounded=True))
    teams = [
        Team(f"T{t}", (0, 0, 0), False, [w for w in world.worms if w.team_index == t])
        for t in range(2)
    ]
    match = Match(world, teams, RngStreams(1), scheme)
    match.round_number = 9  # past every weapon delay
    for team in teams:
        for weapon in all_weapons():
            team.ammo[weapon.key] = -1
    return match


def run(match: Match, seconds: float, every=None) -> None:  # type: ignore[no-untyped-def]
    for _ in range(int(seconds / DT)):
        if every is not None:
            every()
        match.update(DT)


def throw(match: Match, key: str, aim: float, power: float, facing: int = 1) -> None:
    worm = match.active_worm
    worm.facing, worm.aim = facing, aim
    match.select_weapon_key(key)
    match._fire(power=power)


def drop(match: Match, key: str, x: float, y: float = STAND_Y - 30) -> None:
    """Put the weapon's projectile right above a spot (tests the effect, not the throw)."""
    weapon = get_weapon(key)
    match.world.add_projectile(
        Projectile(
            key,
            x=x,
            y=y,
            vy=40.0,
            explosion_radius=weapon.param("radius", 40),
            damage=weapon.param("damage", 50),
            fuse=weapon.param("fuse"),
            bounce=weapon.param("bounce"),
            owner=match.active_worm,
        )
    )
    match.select_weapon_key(key)


def enemy(match: Match) -> Worm:
    return match.teams[1].worms[0]


# ----------------------------------------------------------------- walkers
@pytest.mark.parametrize("key", ["sheep", "cake", "bunny"])
def test_walkers_walk_to_the_enemy_and_explode(key: str, backend: str) -> None:
    match = make_match((300, 520))
    match.select_weapon_key(key)
    match.fire_direct()
    actor = match.world.actors[0]
    assert actor.kind == "walker" and match.phase == Phase.RETREAT
    retreat = match.phase_timer
    run(match, 1.0)
    assert actor.x > 330 and match.phase_timer == retreat  # retreat waits for the walker
    run(match, 12)
    assert not match.world.actors and enemy(match).hp < 100


def test_sheep_jumps_over_a_wall_and_goes_off_on_the_fire_key() -> None:
    match = make_match((300, 700))
    for x in range(380, 390):
        match.world.terrain.fill_column(x, GROUND - 20)
    match.select_weapon_key("sheep")
    match.fire_direct()
    sheep = match.world.actors[0]
    run(match, 2.5)
    assert sheep.x > 395  # over the wall
    match.trigger()
    match.update(DT)
    assert not sheep.alive and not match.world.terrain.is_solid(sheep.x, sheep.y + 8)


def test_walker_drowns_without_exploding() -> None:
    match = make_match((300, 100))
    terrain = match.world.terrain
    for x in range(340, 1200):
        for y in range(GROUND, 500):
            terrain.data[y * 1200 + x] = 0
    match.select_weapon_key("sheep")
    match.fire_direct()
    run(match, 4)
    assert not match.world.actors and enemy(match).hp == 100


# ------------------------------------------------------------------ fliers
def test_rocket_sheep_is_steered_and_runs_out_of_fuel(backend: str) -> None:
    match = make_match((300, 1100))
    worm = match.active_worm
    worm.aim = 0.9
    match.select_weapon_key("rocketsheep")
    match.fire_direct()
    flier = match.world.actors[0]
    run(match, 0.8)
    high = flier.y
    run(match, 0.5, lambda: match.move(1, DT))  # turn right (clockwise): towards the ground
    assert flier.vy > 0 and flier.y > high - 40
    straight = make_match((300, 1100))
    straight.active_worm.aim = 1.4
    straight.select_weapon_key("rocketsheep")
    straight.fire_direct()
    rocket = straight.world.actors[0]
    run(straight, 1.0)
    assert rocket.y < STAND_Y - 200 and rocket.fuel > 0  # flies up, no gravity while fuelled


def test_rocket_sheep_explodes_at_a_worm(backend: str) -> None:
    match = make_match((300, 600))
    match.active_worm.aim = 0.0
    match.select_weapon_key("rocketsheep")
    match.fire_direct()
    run(match, 3)
    assert enemy(match).hp <= 100 - 40


def test_kamikaze_sacrifices_the_worm_and_hurts_others(backend: str) -> None:
    match = make_match((300, 450, 500))
    worm = match.active_worm
    worm.aim = 0.05
    match.select_weapon_key("kamikaze")
    match.fire_direct()
    assert not worm.alive and match.world.actors[0].kind == "kamikaze"
    run(match, 4)
    assert enemy(match).hp < 100
    assert match.phase in (Phase.SETTLING, Phase.AIMING)


# ----------------------------------------------------------- mole and bees
def test_mole_digs_down_into_the_ground(backend: str) -> None:
    match = make_match((300, 900))
    match.select_weapon_key("mole")
    match.fire_direct()
    mole = match.world.actors[0]
    run(match, 2.0)
    assert mole.y > STAND_Y + 30 and mole.x > 320
    assert not match.world.terrain.is_solid(mole.x, mole.y)
    run(match, 6)
    assert not match.world.actors


def test_bee_swarm_hunts_enemies(backend: str) -> None:
    match = make_match((300, 560))
    match.active_worm.aim = 0.6
    match.select_weapon_key("bees")
    match.fire_direct()
    assert len(match.world.actors) == 8
    run(match, 7)
    assert enemy(match).hp <= 100 - 4 * 6
    assert not match.world.actors


def test_budget_three_walkers_and_a_bee_swarm() -> None:
    """Plan 7 acceptance: the simulation budget holds with 3 walkers plus a bee swarm."""
    match = make_match((200, 1000))
    world = match.world
    from src.core.actors import Actor

    for i, x in enumerate((300, 500, 700)):
        spec = dict(get_weapon("sheep").param("actor"))
        spec.pop("kind")
        world.add_actor(
            Actor("walker", x, STAND_Y, radius=6, life=60, facing=1 - 2 * (i % 2), data=spec)
        )
    bees = dict(get_weapon("bees").param("actor"))
    for i in range(8):
        world.add_actor(
            Actor("bee", 200, STAND_Y - 60, life=60, angle=-0.5 + i * 0.1, data=bees | {"phase": i})
        )
    for _ in range(30):
        world.update(DT)
    start = time.perf_counter()
    ticks = 120
    for _ in range(ticks):
        world.update(DT)
    per_tick = (time.perf_counter() - start) / ticks
    assert len(world.actors) >= 3
    assert per_tick < 0.004  # 4 ms of the 16.7 ms frame


# ------------------------------------------------------------ crazy weapons
def test_rubber_duck_bounces_a_lot(backend: str) -> None:
    match = make_match((300, 1100))
    throw(match, "duck", 0.8, 0.6)
    bounces = 0
    last_vy = 0.0
    for _ in range(int(4 / DT)):
        match.update(DT)
        if not match.world.projectiles:
            break
        p = match.world.projectiles[0]
        if last_vy > 0 and p.vy < 0:
            bounces += 1
        last_vy = p.vy
    assert bounces >= 2


def test_black_hole_pulls_worms_in(backend: str) -> None:
    match = make_match((300, 560))
    drop(match, "blackhole", 660)
    run(match, 2.2)
    assert any(a.kind == "blackhole" for a in match.world.actors)
    hole = match.world.actors[0]
    before = abs(enemy(match).x - hole.x)
    run(match, 1.0)
    assert abs(enemy(match).x - hole.x) < before
    run(match, 3)
    assert not match.world.actors


def test_swap_grenade_swaps_places(backend: str) -> None:
    match = make_match((300, 420))
    worm = match.active_worm
    drop(match, "swap", 425)
    run(match, 2.5)
    assert worm.x > 380 and enemy(match).x < 340


def test_disco_ball_makes_worms_dance(backend: str) -> None:
    match = make_match((300, 450))
    drop(match, "disco", 400)
    run(match, 1.8)
    assert any(a.kind == "disco" for a in match.world.actors)
    run(match, 4.5)
    assert enemy(match).hp < 100 and not match.world.actors


def test_gravity_flip_lifts_everyone_and_restores_gravity() -> None:
    match = make_match((300, 600))
    gravity = match.world.gravity
    match.select_weapon_key("gravity")
    match.fire_direct()
    run(match, 0.8)
    assert enemy(match).y < STAND_Y - 20 and match.world.gravity < 0
    run(match, 4)
    assert match.world.gravity == gravity and enemy(match).grounded


def test_balloon_drifts_and_drops_its_bomb(backend: str) -> None:
    match = make_match((300, 700))
    match.select_weapon_key("balloon")
    match.fire_direct()
    balloon = match.world.actors[0]
    run(match, 1.5)
    assert balloon.y < STAND_Y - 100 and balloon.x > 300
    match.trigger()
    match.update(DT)
    assert not match.world.actors and match.world.projectiles
    run(match, 3)
    assert not match.world.projectiles


def test_magnet_pulls_mines(backend: str) -> None:
    match = make_match((300, 1100))
    mine = MapObject(ObjectKind.MINE, x=560, y=GROUND - 7, asleep=True, dud=True)
    match.world.add_object(mine)
    drop(match, "magnet", 420)
    run(match, 1.8)
    magnet = next(a for a in match.world.actors if a.kind == "magnet")
    before = abs(mine.x - magnet.x)
    run(match, 1.5)
    assert abs(mine.x - magnet.x) < before - 20


def test_wand_turns_a_worm_into_a_frog_that_skips_a_turn() -> None:
    match = make_match((300, 500))
    events = []
    match.world.bus.subscribe(FrogSkipped, events.append)
    frog = enemy(match)
    match.active_worm.aim = 0.0
    match.select_weapon_key("wand")
    match.fire_direct()
    assert frog.frog
    run(match, 8)
    assert events and events[0].worm is frog and not frog.frog
    assert match.active_team is match.teams[0] or match.phase != Phase.AIMING


def test_confetti_pushes_hard_but_hurts_little(backend: str) -> None:
    match = make_match((300, 420))
    seen = []
    match.world.bus.subscribe(Confetti, seen.append)
    throw(match, "confetti", 0.6, 0.38)
    run(match, 3.2, lambda: None)
    run(match, 2)
    assert seen and 100 - enemy(match).hp <= 10


def test_molotov_and_napalm_leave_fire(backend: str) -> None:
    match = make_match((300, 1100))
    throw(match, "molotov", 0.7, 0.5)
    run(match, 2.5)
    assert match.world.fires
    napalm = make_match((300, 1100))
    napalm.select_weapon_key("napalm")
    napalm.fire_at(700)
    run(napalm, 3)
    assert napalm.world.fires


def test_gas_grenade_poisons_over_time(backend: str) -> None:
    match = make_match((300, 420))
    drop(match, "gasgrenade", 425)
    run(match, 3.1)
    assert any(a.kind == "gas" for a in match.world.actors)
    hp = enemy(match).hp
    run(match, 2)
    assert enemy(match).hp < hp


def test_minigun_sniper_and_bow(backend: str) -> None:
    for key, low in (("minigun", 20), ("sniper", 25)):
        match = make_match((300, 700))
        match.active_worm.aim = 0.0
        match.select_weapon_key(key)
        match.fire_direct()
        assert 100 - enemy(match).hp >= low, key
    bow = make_match((300, 600))
    target = enemy(bow)
    hit = False
    for power in (0.5, 0.55, 0.6, 0.65, 0.7):
        bow = make_match((300, 600))
        throw(bow, "bow", 0.35, power)
        run(bow, 3)
        if enemy(bow).hp <= 100 - 32:
            hit = True
            break
    assert hit and target.alive


def test_sticky_mine_sticks_and_arms(backend: str) -> None:
    match = make_match((300, 1100))
    throw(match, "stickymine", 0.6, 0.45)
    run(match, 2.5)
    mines = [o for o in match.world.objects if o.kind == ObjectKind.MINE]
    assert len(mines) == 1 and not match.world.projectiles


def test_fridge_rain_and_piano(backend: str) -> None:
    match = make_match((300, 700))
    match.select_weapon_key("fridges")
    match.fire_at(700)
    run(match, 4)
    assert enemy(match).hp < 100
    piano = make_match((300, 700))
    piano.select_weapon_key("piano")
    piano.fire_at(700)
    surface = GROUND
    run(piano, 4)
    assert enemy(piano).hp <= 100 - 30
    assert not piano.world.terrain.is_solid(700, surface + 40)  # smashed through
    assert not piano.world.actors


# ------------------------------------------------------------- rules and AI
def test_super_weapon_rules() -> None:
    scheme = flat_scheme()
    scheme.weapon("piano").ammo = 1
    assert make_match(scheme=scheme).teams[0].ammo["piano"] == -1  # make_match sets all
    from src.core.world import World

    def teams_for(rule: str, favorite: bool) -> list[Team]:
        s = flat_scheme()
        s.weapon("piano").ammo = 1
        s.rules.super_weapons = rule
        s.rules.favorite_super = favorite
        terrain = Terrain(400, 300)
        world = World(terrain, s)
        worm = world.add_worm(Worm("A", 0, x=100, y=100))
        other = world.add_worm(Worm("B", 1, x=200, y=100))
        profile = TeamProfile("Fans", superweapon="blackhole")
        teams = [
            Team("A", (0, 0, 0), False, [worm], profile=profile),
            Team("B", (0, 0, 0), False, [other]),
        ]
        Match(world, teams, RngStreams(1), s)
        return teams

    normal = teams_for("normal", False)
    assert normal[0].ammo["piano"] == 1 and normal[0].ammo["blackhole"] == 0
    crates_only = teams_for("kisten", True)
    assert crates_only[0].ammo["piano"] == 0 and crates_only[0].ammo["blackhole"] == 1
    assert crates_only[1].ammo["blackhole"] == 0
    off = teams_for("aus", True)
    assert off[0].ammo["blackhole"] == 0
    from src.core.crates import item_weights

    s = flat_scheme()
    s.rules.super_weapons = "aus"
    assert "piano" not in item_weights(s, False) and "sheep" in item_weights(s, False)


def test_every_phase_seven_weapon_is_tested_and_hinted() -> None:
    from src.core.weapons.catalog_crazy import CRAZY_CATALOG

    with open(__file__, encoding="utf-8") as handle:
        source = handle.read()
    for weapon in CRAZY_CATALOG:
        assert f'"{weapon.key}"' in source, weapon.key
        assert weapon.ai is not None, weapon.key  # plan 2, phase 12: the AI knows every one


def test_ai_uses_the_sheep() -> None:
    from src.core.ai import plan_turn

    match = make_match((300, 520))
    for weapon in all_weapons():
        match.teams[0].ammo[weapon.key] = 0
    match.teams[0].ammo["sheep"] = 1
    match.teams[0].ammo["bazooka"] = 0
    planner = plan_turn(match, only="sheep")
    try:
        while True:
            next(planner)
    except StopIteration as stop:
        plan = stop.value
    assert plan.weapon_key == "sheep" and plan.facing == 1 and plan.score > 0
    assert get_weapon("sheep").ai.kind == AIKind.WALKER


def test_ai_match_with_crazy_weapons_runs(backend: str) -> None:
    """An AI-only match where every weapon is available finishes without errors."""
    from src.core.ai import AIController

    match = make_match((200, 400, 800, 1000))
    for team in match.teams:
        team.is_ai = True
        team.difficulty = "experte"
    ai = AIController(match)
    ai.think_steps = 10_000
    for _ in range(int(90 / DT)):
        ai.update(DT)
        match.update(DT)
        if match.phase == Phase.GAME_OVER:
            break
    assert match.turn_number >= 3
    assert not math.isnan(sum(w.x + w.y for w in match.world.worms))
    assert all(w.state != WormState.DEAD or not w.alive for w in match.world.worms)
