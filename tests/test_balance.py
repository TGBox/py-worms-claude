"""Phase 3b: statistics, the tournament tool and match records."""

import csv
from pathlib import Path

from src.core.constants import WORM_RADIUS
from src.core.entities import MapObject, ObjectKind, Worm
from src.core.events import TurnStarted
from src.core.match import Match, Team
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.stats import MatchStats
from src.core.terrain import Terrain
from src.core.weapons import FireContext, get_behavior, get_weapon
from src.core.world import World
from src.tournament import Settings, judge, run_tournament, write_csv, write_markdown

DT = 1 / 60
GROUND = 300


def flat_world() -> World:
    scheme = GameScheme()
    scheme.terrain.water_level = 380
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    terrain = Terrain(1000, 400)
    for x in range(1000):
        terrain.fill_column(x, GROUND)
    return World(terrain, scheme)


def place(world: World, x: float, team: int) -> Worm:
    y = GROUND - WORM_RADIUS - 1
    return world.add_worm(Worm(f"W{len(world.worms)}", team, x=x, y=y, grounded=True))


def run(target: World | Match, seconds: float) -> None:
    for _ in range(int(seconds / DT)):
        target.update(DT)


def test_damage_events_carry_source_and_attacker() -> None:
    world = flat_world()
    stats = MatchStats().attach(world.bus)
    shooter = place(world, 100, 0)
    victim = place(world, 300, 1)
    shooter.aim = 0.0
    weapon = get_weapon("shotgun")
    get_behavior(weapon.behavior).fire(FireContext.for_worm(world, shooter, weapon))
    assert victim.last_source == "shotgun" and victim.last_attacker is shooter
    assert stats.weapons["shotgun"].enemy_damage == 100 - victim.hp
    assert stats.teams[0].damage_dealt == 100 - victim.hp


def test_self_damage_and_barrel_chain_are_attributed() -> None:
    world = flat_world()
    stats = MatchStats().attach(world.bus)
    shooter = place(world, 200, 0)
    world.add_object(MapObject(ObjectKind.BARREL, x=230, y=GROUND - 7.0, asleep=True))
    world.explode(230, GROUND - 5, 30, 40, source="bazooka", attacker=shooter)
    assert stats.weapons["bazooka"].self_damage > 0
    assert stats.weapons["barrel"].self_damage > 0  # the barrel blast, set off by the shooter


def test_kill_and_drowning_statistics() -> None:
    world = flat_world()
    world.scheme.terrain.water_level = 380
    stats = MatchStats().attach(world.bus)
    shooter = place(world, 100, 0)
    victim = place(world, 130, 1)
    victim.hp = 5
    world.damage_worm(victim, 10, "baseball", shooter)
    world.kill_worm(victim)
    assert stats.weapons["baseball"].kills == 1 and stats.teams[0].kills == 1
    other = place(world, 600, 1)
    world.damage_worm(other, 5, "bazooka", shooter)
    other.y = 500  # into the water
    world.update(DT)
    assert stats.weapons["bazooka"].drowned == 1


def test_turn_summary_lines() -> None:
    world = flat_world()
    shooter = place(world, 100, 0)
    victim = place(world, 400, 1)
    teams = [Team("A", (0, 0, 0), False, [shooter]), Team("B", (0, 0, 0), False, [victim])]
    match = Match(world, teams, RngStreams(1))
    world.damage_worm(victim, 42, "bazooka", shooter)
    world.bus.emit(TurnStarted(1, victim, 2))
    assert match.stats.previous_turn == [f"{victim.name} -42"]
    assert match.stats.turn_summary() == []


def test_tournament_writes_csv_and_markdown(tmp_path: Path) -> None:
    results = run_tournament(3, 5, Settings(teams=2, worms=1))
    assert len(results) == 3 and all(r.turns >= 1 for r in results)
    assert sum(s.uses for r in results for s in r.weapons.values()) > 0
    write_csv(tmp_path / "t.csv", results)
    write_markdown(tmp_path / "t.md", results, Settings(teams=2, worms=1), 1.0)
    rows = list(csv.reader((tmp_path / "t.csv").open(encoding="utf-8"), delimiter=";"))
    assert rows[0][:3] == ["waffe", "name", "einsaetze"] and len(rows) >= 2
    text = (tmp_path / "t.md").read_text(encoding="utf-8")
    assert "Korridore" in text and "Siegquote Team 1" in text
    verdict = judge(results)
    assert {"median", "outliers", "mean_turns", "first_team_wins", "self_share"} <= set(verdict)


def test_tournament_is_deterministic() -> None:
    first = run_tournament(2, 9, Settings(teams=2, worms=1))
    second = run_tournament(2, 9, Settings(teams=2, worms=1))
    assert [(r.winner, r.turns) for r in first] == [(r.winner, r.turns) for r in second]
