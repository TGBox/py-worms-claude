"""Phase 2 (weapon wave 1): one logic test with a measurable effect per weapon, plus the
weapon-related match commands (fuse, bounce, target, rotation, multi-shot, tools)."""

import math

import pytest

from src.core import native
from src.core.constants import WORM_RADIUS
from src.core.entities import ObjectKind, Worm
from src.core.events import Explosion, MeleeHit, Teleported
from src.core.match import Match, Phase, Team
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.terrain import HARD, Terrain
from src.core.weapons import FireContext, all_weapons, get_behavior, get_weapon
from src.core.world import World

DT = 1 / 60
GROUND = 300
STAND_Y = GROUND - WORM_RADIUS - 1


def flat_world(width: int = 1000) -> World:
    scheme = GameScheme()
    scheme.terrain.water_level = 380
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    terrain = Terrain(width, 400)
    for x in range(width):
        terrain.fill_column(x, GROUND)
    return World(terrain, scheme)


def place(world: World, x: float, team: int = 0, hp: int = 100) -> Worm:
    worm = Worm(f"W{len(world.worms)}", team, hp=hp, x=x, y=STAND_Y, grounded=True)
    return world.add_worm(worm)


def use(world: World, worm: Worm, key: str, **options: object) -> bool:
    weapon = get_weapon(key)
    context = FireContext.for_worm(world, worm, weapon, **options)  # type: ignore[arg-type]
    return get_behavior(weapon.behavior).fire(context)


def run(target: World | Match, seconds: float) -> None:
    for _ in range(int(seconds / DT)):
        target.update(DT)


def match_for(world: World) -> Match:
    teams = [
        Team(f"T{i}", (200, 0, 0), False, [w for w in world.worms if w.team_index == i])
        for i in range(2)
    ]
    return Match(world, teams, RngStreams(1))


@pytest.fixture(params=["rust", "python"])
def backend(request: pytest.FixtureRequest):  # type: ignore[no-untyped-def]
    if request.param == "rust" and not native.available():
        pytest.skip("Rust-Kernel nicht gebaut")
    if request.param == "python":
        with native.disabled():
            yield request.param
    else:
        yield request.param


# ----------------------------------------------------------------------- catalog
def test_catalog_has_wave_one() -> None:
    keys = {w.key for w in all_weapons()}
    wave_one = {
        "homing",
        "mortar",
        "cluster",
        "banana",
        "uzi",
        "firepunch",
        "baseball",
        "dynamite",
        "mine",
        "teleport",
        "girder",
        "parachute",
    }
    assert wave_one <= keys
    # Plan 2, phase 12: every weapon has an AI hint except giving up and skipping the turn;
    # special hints name a registered scorer.
    from src.core.ai_scorers import scorer_keys
    from src.core.weapons import AIKind

    for weapon in all_weapons():
        assert (weapon.ai is None) == (weapon.key in ("skipgo", "surrender")), weapon.key
        if weapon.ai is not None and weapon.ai.kind == AIKind.SPECIAL:
            assert weapon.ai.scorer in scorer_keys(), weapon.key


# --------------------------------------------------------------------- artillery
def test_homing_missile_turns_to_target(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    shooter.aim = 1.2  # straight up-ish, the target is far to the right
    victim = place(world, 700, 1)
    use(world, shooter, "homing", power=0.6, target_x=victim.x, target_y=victim.y)
    run(world, 6)
    assert victim.hp < 100 - 30  # hit almost directly


def test_mortar_splits_into_children_on_impact(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    shooter.aim = 0.6
    use(world, shooter, "mortar", power=0.7)
    run(world, 0.05)
    explosions = 0
    for _ in range(int(6 / DT)):
        world.update(DT)
        explosions += len(world.bus.of_type(Explosion))
        world.bus.drain()
    assert explosions == 1 + get_weapon("mortar").param("children")


def test_cluster_grenade_uses_fuse_then_splits(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    shooter.aim = 0.8
    (grenade,) = [
        p
        for p in get_behavior("cluster").preview(
            FireContext.for_worm(world, shooter, get_weapon("cluster"), 0.4, fuse=2.0)
        )
    ]
    assert grenade.fuse == 2.0 and grenade.cluster is not None
    use(world, shooter, "cluster", power=0.4, fuse=2.0)
    run(world, 1.9)
    assert not world.bus.of_type(Explosion)
    run(world, 0.2)
    assert len(world.projectiles) == 5  # parent gone, five fragments flying
    run(world, 5)
    assert len(world.bus.of_type(Explosion)) == 6


def test_banana_bomb_makes_huge_craters(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    shooter.aim = 0.9
    solid = world.terrain.solid_count()
    use(world, shooter, "banana", power=0.5)
    run(world, 8)
    removed = solid - world.terrain.solid_count()
    assert removed > 5 * math.pi * 40 * 40 * 0.4  # five big children plus the parent


def test_grenade_fuse_and_bounce_choices() -> None:
    world = flat_world()
    worm = place(world, 100)
    behavior = get_behavior("ballistic")
    weapon = get_weapon("grenade")
    (normal,) = behavior.preview(FireContext.for_worm(world, worm, weapon))
    (short,) = behavior.preview(FireContext.for_worm(world, worm, weapon, fuse=1.0))
    (low,) = behavior.preview(FireContext.for_worm(world, worm, weapon, bounce_low=True))
    assert normal.fuse == 3.0 and short.fuse == 1.0
    assert low.bounce is not None and normal.bounce is not None and low.bounce < normal.bounce
    bazooka = get_weapon("bazooka")
    (rocket,) = behavior.preview(FireContext.for_worm(world, worm, bazooka, fuse=1.0))
    assert rocket.fuse is None  # only adjustable weapons take the fuse


# ------------------------------------------------------------------------ rifles
def test_uzi_burst_damages_without_big_knockback(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    shooter.aim = 0.0
    victim = place(world, 300, 1)
    use(world, shooter, "uzi")
    assert 25 <= 100 - victim.hp <= 60
    assert abs(victim.vx) < 300
    assert len(world.bus.of_type(Explosion)) == get_weapon("uzi").param("bullets")


def test_shotgun_fires_twice_per_turn() -> None:
    world = flat_world()
    place(world, 100)
    victim = place(world, 300, 1)
    match = match_for(world)
    match.active_worm.aim = 0.0
    match.select_weapon_key("shotgun")
    match.fire_direct()
    assert match.phase == Phase.AIMING
    match.fire_direct()
    assert match.phase == Phase.RETREAT
    assert victim.hp <= 100 - 2 * 20


# ------------------------------------------------------------------------- melee
def test_fire_punch_launches_victim_and_shooter_upwards(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    victim = place(world, 100 + 2 * WORM_RADIUS + 1, 1)
    use(world, shooter, "firepunch")
    assert victim.hp == 70 and victim.vy < -300
    assert shooter.vy < -200 and not shooter.grounded
    assert world.bus.of_type(MeleeHit)[0].hits == 1


def test_baseball_bat_hits_along_the_aim(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    shooter.aim = 0.4
    victim = place(world, 100 + 2 * WORM_RADIUS + 1, 1)
    behind = place(world, 100 - 2 * WORM_RADIUS - 1, 1)
    use(world, shooter, "baseball")
    run(world, 0.5)
    assert victim.hp == 70 and victim.x > 220  # flies far to the right
    assert behind.hp == 100  # only in front


# ------------------------------------------------------------------------ placed
def test_dynamite_rests_then_blows_a_big_crater(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    solid = world.terrain.solid_count()
    use(world, shooter, "dynamite")
    shooter.x = 400  # walked away
    run(world, 4.5)
    assert world.projectiles and world.projectiles[0].asleep
    run(world, 1.0)
    assert not world.projectiles
    assert solid - world.terrain.solid_count() > math.pi * 72 * 72 * 0.3


def test_laid_mine_arms_and_triggers(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    use(world, shooter, "mine")
    (mine,) = world.objects
    assert mine.kind == ObjectKind.MINE and mine.arm_time > 0
    run(world, 1.0)
    assert mine.fuse is None  # not armed yet although the worm stands next to it
    shooter.x, shooter.y = 300, STAND_Y  # retreat
    run(world, 1.0)
    victim = place(world, mine.x + 10, 1)
    world.scheme.objects.mine_dud_chance = 0.0
    run(world, 0.2)
    assert mine.fuse is not None
    run(world, 3)
    assert not mine.alive and victim.hp < 100


# ------------------------------------------------------------------------- tools
def test_teleporter_moves_worm_only_to_free_spots() -> None:
    world = flat_world()
    place(world, 100)
    place(world, 600, 1)
    match = match_for(world)
    worm = match.active_worm
    match.select_weapon_key("teleport")
    match.fire_at(400, GROUND + 20)  # inside the ground: refused, turn continues
    assert match.phase == Phase.AIMING and worm.x == 100
    match.fire_at(400, 200)
    assert (worm.x, worm.y) == (400, 200)
    assert world.bus.of_type(Teleported)
    assert match.phase == Phase.RETREAT
    assert match.teams[0].ammo["teleport"] == get_weapon("teleport").default_ammo - 1
    run(match, 2)
    assert worm.grounded and worm.y == pytest.approx(STAND_Y, abs=1)


def test_girder_places_indestructible_rotatable_beam() -> None:
    world = flat_world()
    place(world, 100)
    place(world, 600, 1)
    match = match_for(world)
    match.select_weapon_key("girder")
    match.rotate_tool(2)  # 45 degrees
    match.fire_at(400, 200)  # too far away
    assert match.phase == Phase.AIMING
    match.fire_at(180, 250)
    assert match.phase == Phase.RETREAT
    terrain = world.terrain
    assert terrain.data[250 * terrain.width + 180] == HARD
    assert terrain.data[(250 + 20) * terrain.width + 180 + 20] == HARD  # diagonal
    world.explode(180, 250, 40, 0)
    assert terrain.data[250 * terrain.width + 180] == HARD  # survives explosions
    assert terrain.is_solid(180, 250)


def test_parachute_slows_fall_and_does_not_end_turn() -> None:
    world = flat_world()
    worm = place(world, 100)
    place(world, 600, 1)
    match = match_for(world)
    match.select_weapon_key("parachute")
    match.fire_direct()
    assert match.phase == Phase.AIMING and worm.parachute
    assert match.teams[0].ammo["parachute"] == get_weapon("parachute").default_ammo - 1
    worm.x, worm.y, worm.grounded = 300, 20, False
    run(match, 1.0)
    assert worm.vy <= 71 and not worm.grounded
    run(match, 4.0)
    assert worm.grounded and worm.hp == 100 and not worm.parachute


def test_homing_needs_target_before_charging() -> None:
    world = flat_world()
    place(world, 100)
    place(world, 600, 1)
    match = match_for(world)
    match.round_number = 5  # past the delay
    match.select_weapon_key("homing")
    assert match.weapon.key == "homing"
    match.start_charge()
    assert not match.charging
    match.set_target(600, STAND_Y)
    match.start_charge()
    assert match.charging
    run(match, 0.5)
    match.release_charge()
    assert world.projectiles[0].homing_target == (600, STAND_Y)


def test_fuse_commands_are_recorded_and_applied() -> None:
    world = flat_world()
    place(world, 100)
    place(world, 600, 1)
    match = match_for(world)
    match.set_fuse(1)
    match.set_bounce(True)
    match.select_weapon_key("grenade")
    match.start_charge()
    match.release_charge()
    (grenade,) = world.projectiles
    assert grenade.fuse == 1.0 and grenade.bounce == pytest.approx(0.45 * 0.4)
    names = [c.name for c in match.log]
    assert names[:2] == ["set_fuse", "set_bounce"]
