"""Phase 5: team profiles, AI levels and personalities, revenge memory, handicap."""

import os
import random
from pathlib import Path

import pytest

from src.core import native, persistence
from src.core.ai import AIController, Brain, plan_turn
from src.core.ai_profiles import PROFILES, personality, profile
from src.core.constants import WORM_RADIUS
from src.core.entities import MapObject, ObjectKind, Worm
from src.core.mapgen import generate_terrain
from src.core.match import Match, Phase, Team, TeamConfig
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.teams import (
    Handicap,
    TeamProfile,
    WormProfile,
    delete_team,
    list_teams,
    save_team,
)
from src.core.terrain import Terrain
from src.core.weapons import all_weapons, get_weapon
from src.core.world import World

DT = 1 / 60
GROUND = 300
STAND_Y = GROUND - WORM_RADIUS - 1


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv(persistence.DATA_DIR_ENV, str(tmp_path / "data"))
    return tmp_path / "data"


def flat_match(positions: list[tuple[float, int]], **team: object) -> Match:
    scheme = GameScheme()
    scheme.terrain.water_level = 380
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    terrain = Terrain(1200, 400)
    for x in range(1200):
        terrain.fill_column(x, GROUND)
    world = World(terrain, scheme)
    for i, (x, t) in enumerate(positions):
        world.add_worm(Worm(f"W{i}", t, x=x, y=STAND_Y, grounded=True))
    teams = [
        Team(f"T{t}", (0, 0, 0), t == 0, [w for w in world.worms if w.team_index == t], **team)  # type: ignore[arg-type]
        for t in range(2)
    ]
    match = Match(world, teams, RngStreams(3))
    match.round_number = 10
    return match


def finish(planner):  # type: ignore[no-untyped-def]
    try:
        while True:
            next(planner)
    except StopIteration as stop:
        return stop.value


def only(match: Match, keys: set[str]) -> None:
    for team in match.teams:
        for weapon in all_weapons():
            team.ammo[weapon.key] = -1 if weapon.key in keys else 0


# ----------------------------------------------------------------------- profiles
def test_team_profile_save_load_rename_delete() -> None:
    team = TeamProfile("Die Regenwürmer", (1, 2, 3), "ki", "schwer", "raecher")
    team.worms = [WormProfile("Kurt", "zylinder"), WormProfile("Lotte", "krone")]
    team.gravestone, team.flag, team.voice = "herz", "stern", "pirat"
    team.superweapon = "banana"
    team.stats.wins = 3
    save_team(team)
    loaded = next(t for t in list_teams() if t.id == team.id)
    assert loaded.to_dict() == team.to_dict()
    loaded.name = "Umbenannt"
    save_team(loaded)
    assert [t.name for t in list_teams() if t.id == team.id] == ["Umbenannt"]
    assert delete_team(loaded) and all(t.id != team.id for t in list_teams())


def test_bundled_example_teams_load() -> None:
    teams = list_teams()
    assert len(teams) >= 4
    assert any(t.is_ai for t in teams) and any(not t.is_ai for t in teams)


def test_match_uses_profile_names_and_handicap() -> None:
    profile_a = TeamProfile("A", worms=[WormProfile("Kurt"), WormProfile("Lotte")])
    handicap = Handicap(hp_percent=150, time_percent=50, extra_weapons={"airstrike": 2})
    configs = [
        TeamConfig("A", (1, 1, 1), profile=profile_a, handicap=handicap),
        TeamConfig("B", (2, 2, 2)),
    ]
    scheme = GameScheme()
    scheme.worms.count = 3
    match = Match.create(configs, generate_terrain(2000, 1000, 930, 2), 2, scheme)
    names = [w.name for w in match.teams[0].worms]
    assert names[:2] == ["Kurt", "Lotte"] and len(set(names)) == 3
    assert all(w.hp == 150 for w in match.teams[0].worms)
    assert all(w.hp == 100 for w in match.teams[1].worms)
    assert match.turn_timer == scheme.turn.turn_time * 0.5
    assert match.teams[0].ammo["airstrike"] == get_weapon("airstrike").default_ammo + 2


def test_revenge_memory() -> None:
    match = flat_match([(200, 0), (500, 1), (800, 1)])
    victim = match.teams[0].worms[0]
    attacker = match.teams[1].worms[1]
    match.world.damage_worm(victim, 10, "bazooka", attacker)
    assert match.revenge_target(victim) is attacker
    match.world.damage_worm(victim, 5, "fall", victim)  # own damage does not count
    assert match.revenge_target(victim) is attacker
    attacker.alive = False
    assert match.revenge_target(victim) is None


# --------------------------------------------------------------------- AI levels
def test_levels_know_more_weapons() -> None:
    known = [sum(profile(k).knows(w) for w in all_weapons()) for k in PROFILES]
    never = {"skipgo", "surrender"}  # the AI never gives up or skips on purpose
    assert known == sorted(known) and known[0] == 2 and known[-1] == len(all_weapons()) - 2
    assert not any(profile("experte").knows(w) for w in all_weapons() if w.key in never)
    assert profile("mittel").tools == {"teleport", "parachute", "girder"}  # plan 2, C.3.3


def test_beginner_only_uses_bazooka_or_grenade() -> None:
    match = flat_match([(200, 0), (300, 1)])
    brain = Brain(profile("anfaenger"), personality("ausgewogen"))
    plan = finish(plan_turn(match, brain=brain))
    assert plan.weapon_key in ("bazooka", "grenade")


def test_expert_hits_on_flat_ground_without_wind() -> None:
    hits = 0
    rng = random.Random(4)
    trials = 20
    for i in range(trials):
        distance = rng.uniform(250, 700)
        match = flat_match([(150, 0), (150 + distance, 1)])
        only(match, {"bazooka"})
        ai = AIController(match, use_movement=False)
        ai.think_steps = 1_000_000
        match.teams[0].difficulty = "experte"
        ai.rng.seed(i)
        enemy = match.teams[1].worms[0]
        for _ in range(int(12 / DT)):
            ai.update(DT)
            match.update(DT)
            if match.turn_number > 1 or match.phase == Phase.GAME_OVER:
                break
        hits += enemy.hp < 100 - 25
    assert hits >= 0.8 * trials


@pytest.mark.skipif(
    os.environ.get("PY_WORMS_SLOW") != "1" or not native.available(),
    reason="Langer Turnier-Test: PY_WORMS_SLOW=1 und Rust-Kernel nötig",
)
@pytest.mark.parametrize(
    "low,high",
    [("anfaenger", "leicht"), ("leicht", "mittel"), ("mittel", "schwer"), ("schwer", "experte")],
)
def test_higher_level_wins_65_percent(low: str, high: str) -> None:
    from src.tournament import Settings, run_tournament

    workers = max(1, (os.cpu_count() or 2) - 1)
    a = run_tournament(15, 100, Settings(worms=2, difficulties=(low, high), max_turns=150), workers)
    b = run_tournament(15, 200, Settings(worms=2, difficulties=(high, low), max_turns=150), workers)
    wins = sum(r.winner == 1 for r in a) + sum(r.winner == 0 for r in b)
    assert wins >= 0.65 * 30


# ----------------------------------------------------------------- personalities
def plan_for(match: Match, trait: str) -> object:
    brain = Brain(profile("experte"), personality(trait), match.revenge_target(match.active_worm))
    return finish(plan_turn(match, brain=brain))


def test_pyromaniac_aims_at_barrels() -> None:
    match = flat_match([(200, 0), (650, 1), (900, 1)])
    match.world.add_object(MapObject(ObjectKind.BARREL, x=900 - 22, y=GROUND - 7.0, asleep=True))
    only(match, {"bazooka"})
    calm = plan_for(match, "ausgewogen")
    pyro = plan_for(match, "pyromane")
    assert pyro.score > calm.score  # type: ignore[attr-defined]


def test_coward_avoids_risky_shots() -> None:
    match = flat_match([(200, 0), (240, 1)])  # enemy right next to the shooter
    only(match, {"bazooka"})
    brave = plan_for(match, "ausgewogen")
    coward = plan_for(match, "feigling")
    assert coward.score < brave.score  # type: ignore[attr-defined]


def test_avenger_prefers_its_attacker() -> None:
    match = flat_match([(200, 0), (500, 1), (700, 1)])
    _near, far = match.teams[1].worms
    match.world.damage_worm(match.active_worm, 10, "bazooka", far)
    only(match, {"shotgun"})
    plan = plan_for(match, "raecher")
    from src.core.ai import simulate_shot  # noqa: F401  (documentation of intent)

    assert plan.weapon_key == "shotgun"  # type: ignore[attr-defined]
    neutral = plan_for(match, "ausgewogen")
    assert plan.score > neutral.score  # type: ignore[attr-defined]


def test_daredevil_likes_close_combat() -> None:
    match = flat_match([(200, 0), (200 + 2 * WORM_RADIUS + 1, 1)])
    only(match, {"baseball", "shotgun"})
    assert plan_for(match, "draufgaenger").score > plan_for(match, "ausgewogen").score  # type: ignore[attr-defined]


def test_collector_walks_to_crates() -> None:
    from src.core.ai import plan_move
    from src.core.entities import CrateContent

    match = flat_match([(200, 0), (1100, 1)])
    for x in range(700, 760):
        match.world.terrain.fill_column(x, 0)  # a wall: no shot reaches the enemy anyway
    crate = MapObject(
        ObjectKind.CRATE,
        x=120,
        y=GROUND - 9.0,
        asleep=True,
        radius=8.0,
        content=CrateContent("gesundheit", amount=25),
    )
    match.world.add_object(crate)
    only(match, {"bazooka"})
    brain = Brain(profile("schwer"), personality("sammler"))
    route = finish(plan_move(match, True, None, brain))
    assert route.steps and abs(route.x - crate.x) < 30
    neutral = finish(
        plan_move(match, True, None, Brain(profile("schwer"), personality("ausgewogen")))
    )
    assert abs(neutral.x - crate.x) >= 30 or not neutral.steps


def test_finish_match_updates_profiles_and_achievements() -> None:
    from src.core.progress import ACHIEVEMENTS, Progress, finish_match

    human = TeamProfile("Mensch")
    computer = TeamProfile("KI", controller="ki", difficulty="experte")
    match = flat_match([(200, 0), (500, 1)])
    match.teams[0].profile, match.teams[1].profile = human, computer
    match.teams[0].is_ai, match.teams[1].is_ai = False, True
    match.teams[1].difficulty = "experte"
    shooter, victim = match.teams[0].worms[0], match.teams[1].worms[0]
    match.world.damage_worm(victim, 120, "baseball", shooter)
    victim.y = 500  # knocked into the water
    match.world.update(DT)
    match.winner = match.teams[0]
    match.phase = Phase.GAME_OVER
    progress = Progress()
    new = finish_match(match, progress, save=False)
    assert {"erster_sieg", "homerun", "ohne_verlust", "experte"} <= set(new)
    assert all(key in ACHIEVEMENTS for key in new)
    assert human.stats.games == 1 and human.stats.wins == 1 and human.stats.kills == 1
    assert human.stats.best_shot == 120 and computer.stats.deaths == 1
    assert finish_match(match, progress, save=False) == []  # unlocked only once
