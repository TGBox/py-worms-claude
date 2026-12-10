"""Phase 9: mission system, tutorials and campaign (every mission solvable and losable)."""

import copy
import os

import pytest

from src.core.ai import AIController
from src.core.match import Phase
from src.core.mission_bot import MissionBot
from src.core.missions import (
    OBJECTIVE_TYPES,
    Mission,
    MissionError,
    MissionRunner,
    all_missions,
    better_medal,
    build_mission,
    chapters,
    is_unlocked,
    mission_by_id,
    unlocks_for,
    validate,
)

DT = 1 / 60
SLOW = os.environ.get("PY_WORMS_SLOW") == "1"


def play(mission: Mission, seed: int, bot: bool, limit_minutes: float = 30) -> MissionRunner:
    match = build_mission(mission, seed)
    runner = MissionRunner(mission, match)
    player = MissionBot(runner) if bot else None
    enemy = AIController(match)
    enemy.teams = set(range(1, len(match.teams)))
    for _ in range(int(limit_minutes * 60 / DT)):
        if runner.state != "laeuft":
            break
        if player is not None:
            player.update(DT)
        elif match.team_index == 0 and match.phase == Phase.AIMING:
            match.skip_turn()  # a player who does nothing
        enemy.update(DT)
        match.update(DT)
        runner.update()
    return runner


def test_content_is_complete() -> None:
    tutorials = all_missions("tutorial")
    campaign = all_missions("kampagne")
    assert len(tutorials) == 8
    assert chapters() == [1, 2, 3, 4]
    for chapter in chapters():
        missions = [m for m in campaign if m.kapitel == chapter]
        assert len(missions) == 6 and sum(m.art == "boss" for m in missions) == 1
        assert missions[-1].art == "boss" and missions[-1].data.get("freischaltung")
    themes = [m.data["karte"]["thema"] for m in campaign if m.art == "boss"]
    assert themes == ["erde", "eis", "mond", "lava"]
    used_goals = {o["typ"] for m in all_missions() for o in m.data["ziele"]}
    used_actions = {
        a["typ"] for m in all_missions() for t in m.data.get("trigger", []) for a in t["dann"]
    }
    assert used_goals == set(OBJECTIVE_TYPES)
    assert {"nachricht", "wasser_steigen", "team_spawnen"} <= used_actions


def test_validation_rejects_broken_missions() -> None:
    good = copy.deepcopy(mission_by_id("t2-bazooka").data)
    validate(good)
    for broken in (
        {k: v for k, v in good.items() if k != "ziele"},
        dict(good, ziele=[{"typ": "fliegen"}]),
        dict(good, trigger=[{"dann": [{"typ": "zaubern"}]}]),
        dict(good, teams=list(reversed(good["teams"]))),
    ):
        with pytest.raises(MissionError):
            validate(broken)


@pytest.mark.parametrize("mission_id", [m.id for m in all_missions()])
def test_mission_is_solvable_and_losable(mission_id: str) -> None:
    mission = mission_by_id(mission_id)
    if not SLOW and mission.art == "kampagne" and not mission.id.endswith("-1"):
        pytest.skip("alle Kampagnen-Missionen nur mit PY_WORMS_SLOW=1")
    wins = [play(mission, seed, bot=True) for seed in (1, 2, 3, 4)]
    won = [r for r in wins if r.state == "gewonnen"]
    assert won, [r.reason for r in wins]
    assert won[0].medal in ("bronze", "silber", "gold")
    idle = play(mission, 1, bot=False)
    assert idle.state == "verloren" and idle.medal == ""


def test_actions_and_conditions() -> None:
    mission = mission_by_id("k1-6-boss")
    match = build_mission(mission, 1)
    runner = MissionRunner(mission, match)
    boss_team = match.teams[1]
    count = len(boss_team.worms)
    match.round_number = 3
    runner.update()
    assert len(boss_team.worms) == count + 2 and "Verstärkung" in runner.messages[-1]
    water = match.world.water_level
    runner.act({"typ": "wasser_steigen", "um": 40})
    assert match.world.water_level == water - 40
    runner.act({"typ": "waffe_geben", "waffe": "piano", "anzahl": 2})
    assert match.teams[0].ammo["piano"] >= 2
    runner.act({"typ": "kamera", "marker": "verstaerkung"})
    assert runner.camera is not None
    crates = len(match.world.objects)
    runner.act({"typ": "kiste_spawnen", "marker": "verstaerkung", "inhalt": "gesundheit"})
    assert len(match.world.objects) == crates + 1
    runner.act({"typ": "sieg"})
    assert runner.state == "gewonnen" and match.phase == Phase.GAME_OVER


def test_repeating_trigger_fires_once_per_round() -> None:
    mission = mission_by_id("k1-5")
    match = build_mission(mission, 1)
    runner = MissionRunner(mission, match)
    water = match.world.water_level
    match.round_number = 2
    for _ in range(5):
        runner.update()
    assert match.world.water_level == water - 45
    match.round_number = 3
    runner.update()
    assert match.world.water_level == water - 90


def test_medals_and_campaign_progress() -> None:
    assert better_medal("bronze", "gold") == "gold" and better_medal("gold", "") == "gold"
    campaign = all_missions("kampagne")
    medals: dict[str, str] = {}
    assert is_unlocked(campaign[0], medals) and not is_unlocked(campaign[1], medals)
    medals[campaign[0].id] = "bronze"
    assert is_unlocked(campaign[1], medals)
    assert unlocks_for(medals)["waffen"] == []
    medals["k1-6-boss"] = "silber"
    earned = unlocks_for(medals)
    assert earned["waffen"] == ["sheep"] and earned["huete"] == ["wikinger"]
    match = build_mission(mission_by_id("k2-1"), 1, unlocked=earned["waffen"])
    assert match.teams[0].ammo["sheep"] >= 1


def test_tutorial_steps_advance_in_order() -> None:
    mission = mission_by_id("t1-laufen")
    match = build_mission(mission, 1)
    runner = MissionRunner(mission, match)
    assert runner.hint.startswith("Laufe")
    runner.jumps.add("forward")  # out of order: the first step still waits
    runner.update()
    assert runner.step == 0
    marker = runner.marker("a")
    worm = match.teams[0].worms[0]
    worm.x, worm.y = marker.x, marker.y
    runner.update()
    assert runner.step == 2 and runner.hint.startswith("Hochsprung")
