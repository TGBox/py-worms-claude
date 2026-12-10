"""Phase 10: game modes, daily challenge, sound synth, gamepad mapping, accessibility helpers."""

import copy

import pytest

from src.audio import synth
from src.core.daily import daily_setup, record_score, score
from src.core.entities import Worm
from src.core.events import WormDied
from src.core.match import Match, Phase, Team
from src.core.modes import BOUNTY_POINTS, HILL_RADIUS, ModeRunner
from src.core.progress import Progress
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.terrain import Terrain
from src.core.world import World
from src.render.accessibility import PALETTES, team_color

DT = 1 / 60


def mode_match(mode: str, points: int = 3) -> Match:
    scheme = GameScheme()
    scheme.rules.mode = mode
    scheme.rules.mode_points = points
    scheme.terrain.water_level = 480
    scheme.crates.chance = 0.0
    terrain = Terrain(1200, 500)
    for x in range(1200):
        terrain.fill_column(x, 400 if not 560 <= x < 640 else 300)  # a hill in the middle
    world = World(terrain, scheme)
    for i, x in enumerate((200, 1000, 300, 900)):
        world.add_worm(Worm(f"W{i}", i % 2, x=x, y=392, grounded=True))
    teams = [
        Team(f"T{t}", (0, 0, 0), False, [w for w in world.worms if w.team_index == t])
        for t in range(2)
    ]
    return Match(world, teams, RngStreams(3), scheme)


def test_king_of_the_hill_scores_turns_ended_on_the_hill() -> None:
    match = mode_match("koenig", points=2)
    mode = ModeRunner(match)
    assert mode.hill is not None and 560 <= mode.hill[0] < 640 and mode.hill[1] < 300
    for _ in range(2):  # team 0 ends two turns on the hill
        worm = match.active_worm
        worm.x, worm.y = mode.hill[0], mode.hill[1]
        match.skip_turn()
        for _ in range(int(8 / DT)):
            match.update(DT)
            if match.team_index == 0 and match.phase == Phase.AIMING:
                break
            if match.phase == Phase.AIMING and match.team_index == 1:
                match.skip_turn()
    assert mode.points[0] == 2 and mode.winner == 0
    assert match.phase == Phase.GAME_OVER and match.winner is match.teams[0]
    assert HILL_RADIUS > 0


def test_bounty_gives_extra_points() -> None:
    match = mode_match("kopfgeld", points=4)
    mode = ModeRunner(match)
    assert mode.bounty is not None
    killer = next(w for w in match.world.worms if w.team_index != mode.bounty.team_index)
    victim = mode.bounty
    victim.alive = False
    match.world.bus.emit(WormDied(victim, victim.x, victim.y, "bazooka", killer))
    assert mode.points[killer.team_index] == BOUNTY_POINTS
    mode.update()
    assert mode.bounty is not None and mode.bounty.alive and mode.bounty is not victim
    other = next(
        w
        for w in match.world.worms
        if w.alive and w.team_index != killer.team_index and w is not mode.bounty
    )
    match.world.bus.emit(WormDied(other, other.x, other.y, "bazooka", killer))
    assert mode.winner == killer.team_index
    assert any("Kopfgeld" in line for line in ModeRunner(mode_match("kopfgeld")).status())


def test_treasure_hunt_ends_with_the_treasure() -> None:
    match = mode_match("schatz")
    mode = ModeRunner(match)
    treasure = mode.treasure
    assert treasure is not None and match.world.terrain.is_solid(treasure.x, treasure.y - 20)
    worm = match.teams[1].worms[0]
    worm.x, worm.y = treasure.x, treasure.y
    match.world.update(DT)
    assert not treasure.alive and mode.winner == 1 and match.phase == Phase.GAME_OVER


def test_daily_challenge_is_the_same_all_day() -> None:
    a, b = daily_setup("2026-12-24"), daily_setup("2026-12-24")
    assert (a.seed, a.theme, a.twist) == (b.seed, b.theme, b.twist)
    assert a.scheme.to_dict() == b.scheme.to_dict()
    days = {(d.theme, d.twist) for d in (daily_setup(f"2027-01-{i:02d}") for i in range(1, 15))}
    assert len(days) > 3
    progress = Progress()
    assert record_score(progress, "2026-12-24", 120) and not record_score(
        progress, "2026-12-24", 90
    )
    assert record_score(progress, "2026-12-24", 400) and progress.daily["2026-12-24"]["best"] == 400


def test_daily_score_rewards_damage_and_wins() -> None:
    match = mode_match("normal")
    match.stats.team(0).damage_dealt = 140
    assert score(match) == 140
    match.winner = match.teams[0]
    match.round_number = 10
    assert score(match) == 140 + 300 + 200


def test_synth_is_deterministic_and_in_range() -> None:
    for name, make in synth.SOUNDS.items():
        data = make()
        assert data == make() and len(data) > 2000, name
        samples = memoryview(data).cast("h")
        assert max(abs(s) for s in samples) <= 32767 and max(samples) > 10000


def test_silent_sound_player_without_mixer(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    pygame = pytest.importorskip("pygame")

    from src.audio.player import SoundPlayer
    from src.core.events import Explosion, Splash

    monkeypatch.delattr(pygame, "mixer", raising=False)
    player = SoundPlayer(0.8)
    assert not player.enabled
    player.on_event(Explosion(1, 1, 50, 40))
    player.on_event(Splash(1, 1))
    assert player.played == ["explosion", "splash"]


def test_gamepad_maps_buttons_and_stick_to_bound_keys() -> None:
    pygame = pytest.importorskip("pygame")

    from src.controls import Action, get_controls
    from src.gamepad import GamepadMapper, virtual_pressed

    mapper = GamepadMapper()
    controls = get_controls()
    down = pygame.event.Event(
        getattr(pygame, "JOYBUTTONDOWN", 1539), button=0, joy=0, instance_id=0
    )
    if not hasattr(pygame, "JOYBUTTONDOWN"):
        return  # stand-in pygame without joystick events
    events = mapper.translate(down)
    assert (
        events and events[0].type == pygame.KEYDOWN and controls.matches(Action.JUMP, events[0].key)
    )
    stick = pygame.event.Event(pygame.JOYAXISMOTION, axis=0, value=-0.9, joy=0, instance_id=0)
    events = mapper.translate(stick)
    assert controls.matches(Action.MOVE_LEFT, events[-1].key) and events[-1].key in virtual_pressed

    class NoKeys:
        def __getitem__(self, key: int) -> bool:
            return False

    assert controls.held(Action.MOVE_LEFT, NoKeys())
    mapper.translate(
        pygame.event.Event(pygame.JOYAXISMOTION, axis=0, value=0.0, joy=0, instance_id=0)
    )
    assert not controls.held(Action.MOVE_LEFT, NoKeys())


def test_colour_blind_palettes() -> None:
    original = (1, 2, 3)
    assert team_color("standard", 0, original) == original
    for name, colors in PALETTES.items():
        assert len(set(colors)) == 4, name
        assert team_color(name, 5, original) == colors[1] or name == "standard"
    assert copy.copy(PALETTES["farbenblind-a"]) != PALETTES["standard"]
