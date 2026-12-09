"""Headless smoke tests of the full pygame application (menu, maps, rendering, AI match)."""

import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

pygame = pytest.importorskip("pygame")

from src.core import persistence
from src.core.constants import WORLD_HEIGHT, WORLD_WIDTH
from src.core.match import Phase, TeamConfig
from src.core.scheme import GameScheme
from src.main import Game, letterbox
from src.maps import RANDOM_MAP, available_maps, load_map
from src.scenes.match_scene import MatchScene
from src.scenes.menu import BattleSetupScene, MainMenuScene
from src.settings import TEAM_COLORS, TEAM_NAMES

DT = 1 / 30


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(persistence.DATA_DIR_ENV, str(tmp_path / "data"))


def scheme(worms: int) -> GameScheme:
    result = GameScheme()
    result.worms.count = worms
    return result


def post(event_type: int, **attributes: object) -> None:
    pygame.event.post(pygame.event.Event(event_type, attributes))


def configs(*ai: bool) -> list[TeamConfig]:
    return [TeamConfig(TEAM_NAMES[i], TEAM_COLORS[i], flag) for i, flag in enumerate(ai)]


def test_letterbox_keeps_aspect_ratio() -> None:
    rect = letterbox((1920, 1200), (1280, 720))
    assert rect.size == (1920, 1080) and rect.y == 60
    assert letterbox((1280, 720), (1280, 720)) == pygame.Rect(0, 0, 1280, 720)


def test_bundled_maps_load() -> None:
    names = available_maps()
    assert names[0] == RANDOM_MAP and len(names) >= 2
    pygame.init()
    pygame.display.set_mode((320, 200))
    for name in names:
        loaded = load_map(name, seed=1, water_level=930)
        assert (loaded.terrain.width, loaded.terrain.height) == (WORLD_WIDTH, WORLD_HEIGHT)
        assert loaded.terrain.solid_count() > WORLD_WIDTH * 100
        assert loaded.name == name


def test_menu_navigation_starts_match_and_returns() -> None:
    BattleSetupScene.state.team_count = 2
    game = Game()
    assert isinstance(game.scene, MainMenuScene)
    post(pygame.KEYDOWN, key=pygame.K_DOWN)  # "Battle einrichten"
    post(pygame.KEYDOWN, key=pygame.K_DOWN)  # disabled entries are skipped
    post(pygame.KEYDOWN, key=pygame.K_UP)
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    game.step(DT)
    setup = game.scene
    assert isinstance(setup, BattleSetupScene)
    for key in (pygame.K_RIGHT, pygame.K_LEFT, pygame.K_DOWN, pygame.K_DOWN, pygame.K_UP):
        post(pygame.KEYDOWN, key=key)
    post(pygame.MOUSEMOTION, pos=(640, 200), rel=(0, 0), buttons=(0, 0, 0))
    game.step(DT)
    labels = [item.label() for item in setup.items()]
    setup.selected = labels.index("Schema: Standard")
    post(pygame.KEYDOWN, key=pygame.K_RIGHT)  # next scheme
    game.step(DT)
    assert setup.state.scheme_name != "Standard"
    setup.selected = len(setup.items()) - 2  # "Spiel starten"
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    game.step(DT)
    assert isinstance(game.scene, MatchScene)
    assert game.scene.match.scheme.name == setup.state.scheme_name
    post(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    game.step(DT)
    game.step(DT)
    assert isinstance(game.scene, MainMenuScene)
    post(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    game.step(DT)
    assert not game.running


def test_quick_match_starts_human_versus_ai() -> None:
    game = Game()
    post(pygame.KEYDOWN, key=pygame.K_RETURN)  # "Schnelles Spiel"
    game.step(DT)
    game.step(DT)
    assert isinstance(game.scene, MatchScene)
    assert [t.is_ai for t in game.scene.match.teams] == [False, True]


@pytest.mark.parametrize("map_name", available_maps())
def test_human_turn_inputs_on_every_map(map_name: str) -> None:
    scene = MatchScene(configs(False, False), map_name, scheme(2), seed=5)
    game = Game(scene)
    match = scene.match
    game.step(DT)
    # Walk, aim, jump, fuse keys, toggle fullscreen and resize the window.
    for key in (pygame.K_2, pygame.K_3, pygame.K_1, pygame.K_RETURN, pygame.K_F11, pygame.K_F11):
        post(pygame.KEYDOWN, key=key)
    post(pygame.VIDEORESIZE, w=900, h=700, size=(900, 700))
    post(pygame.MOUSEBUTTONDOWN, pos=(100, 100), button=3)  # a drag pans, no menu
    post(pygame.MOUSEMOTION, pos=(140, 120), rel=(40, 20), buttons=(0, 0, 1))
    post(pygame.MOUSEBUTTONUP, pos=(140, 120), button=3)
    post(pygame.KEYDOWN, key=pygame.K_p)
    post(pygame.KEYDOWN, key=pygame.K_p)
    for _ in range(20):
        game.step(DT)
    assert not scene.menu.open and match.fuse == 1
    # Charge and fire the bazooka.
    post(pygame.KEYDOWN, key=pygame.K_SPACE)
    for _ in range(10):
        game.step(DT)
    post(pygame.KEYUP, key=pygame.K_SPACE)
    game.step(DT)
    assert match.phase in (Phase.RETREAT, Phase.SETTLING)
    for _ in range(400):
        game.step(DT)
        if match.turn_number > 1 and match.phase == Phase.AIMING:
            break
    assert match.turn_number == 2
    # Second team: airstrike (F5) via mouse click, then shotgun (F2) on the next turn.
    post(pygame.KEYDOWN, key=pygame.K_F5)
    game.step(DT)
    assert match.weapon.key == "airstrike"
    post(pygame.MOUSEBUTTONDOWN, pos=(640, 300), button=1)
    for _ in range(400):
        game.step(DT)
        if match.turn_number > 2 and match.phase == Phase.AIMING:
            break
    assert match.turn_number >= 3
    post(pygame.KEYDOWN, key=pygame.K_F2)
    post(pygame.KEYDOWN, key=pygame.K_SPACE)
    for _ in range(30):
        game.step(DT)
    assert any(e.kind == "flash" for e in scene.effects.timed) or match.turn_number >= 3


def test_ai_versus_ai_match_runs_to_the_end() -> None:
    scene = MatchScene(configs(True, True, True), RANDOM_MAP, scheme(1), seed=11)
    scene.ai.think_steps = 100_000
    game = Game(scene)
    match = scene.match
    for frame in range(int(15 * 60 / DT)):
        game.handle_events()
        game.update(DT)
        if frame % 6 == 0:
            game.draw()
        if match.phase == Phase.GAME_OVER:
            break
    assert match.phase == Phase.GAME_OVER
    game.draw()
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    game.step(DT)
    assert isinstance(game.scene, MainMenuScene)


def test_worm_animator_draws_every_pose() -> None:
    from src.core.entities import WormState
    from src.core.events import Damage
    from src.render.worm_animator import POSES

    scene = MatchScene(configs(False, False), RANDOM_MAP, scheme(3), seed=8)
    game = Game(scene)
    match = scene.match
    animator = scene.renderer.animator
    worms = match.world.worms
    states = [
        WormState.WALK,
        WormState.JUMP,
        WormState.HIGH_JUMP,
        WormState.BACKFLIP,
        WormState.FALL,
    ]
    others = [w for w in worms if w is not match.active_worm]
    for worm, state in zip(others, states):
        worm.state = state
    animator.on_event(Damage(others[-1], 10, 0, 0))
    game.draw()
    for step in range(30):  # animate a while (crawl wave, blinking, backflip rotation)
        animator.update(1 / 30)
        others[0].walk_distance += 1.5
        game.draw()
    match.phase = Phase.GAME_OVER
    match.winner = match.teams[0]
    game.draw()
    assert set(POSES) <= animator.drawn_poses | {"idle"}
    assert {"walk", "backflip", "aim", "hurt", "victory"} <= animator.drawn_poses


def test_weapon_menu_by_keyboard_and_mouse() -> None:
    scene = MatchScene(configs(False, False), RANDOM_MAP, scheme(2), seed=6)
    game = Game(scene)
    match, menu = scene.match, scene.menu
    game.step(DT)
    # Keyboard: Tab opens, arrows move, Enter selects, the worm does not walk meanwhile.
    x_before = match.active_worm.x
    post(pygame.KEYDOWN, key=pygame.K_TAB)
    game.step(DT)
    assert menu.open and menu.cursor_weapon().key == "bazooka"
    post(pygame.KEYDOWN, key=pygame.K_DOWN)  # rifles
    post(pygame.KEYDOWN, key=pygame.K_RIGHT)  # Uzi
    game.step(DT)
    assert menu.cursor_weapon().key == "uzi"
    game.draw()
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    assert not menu.open and match.weapon.key == "uzi"
    assert match.active_worm.x == x_before
    # F-keys cycle through the available weapons of a category (homing is delayed).
    seen = []
    for _ in range(4):
        post(pygame.KEYDOWN, key=pygame.K_F1)
        game.step(DT)
        seen.append(match.weapon.key)
    assert "homing" not in seen and {"bazooka", "mortar", "grenade", "cluster"} <= set(seen)
    # Mouse: a right click (no drag) opens the menu, a click on a cell selects.
    post(pygame.MOUSEBUTTONDOWN, pos=(600, 400), button=3)
    post(pygame.MOUSEBUTTONUP, pos=(600, 400), button=3)
    game.step(DT)
    assert menu.open
    cell = menu.cell_rect(7, 1)  # tools: girder
    post(pygame.MOUSEMOTION, pos=cell.center, rel=(0, 0), buttons=(0, 0, 0))
    game.step(DT)
    game.draw()
    post(pygame.MOUSEBUTTONDOWN, pos=cell.center, button=1)
    game.step(DT)
    assert not menu.open and match.weapon.key == "girder"
    # Girder: rotate with Q/E and the wheel, place it with a click near the worm.
    post(pygame.KEYDOWN, key=pygame.K_e)
    post(pygame.MOUSEWHEEL, x=0, y=1)
    game.step(DT)
    assert match.tool_rotation == 2
    worm = match.active_worm
    sx, sy = scene.camera.to_screen(worm.x + 40, worm.y - 60)
    post(pygame.MOUSEMOTION, pos=(sx, sy), rel=(0, 0), buttons=(0, 0, 0))
    game.step(DT)
    game.draw()
    post(pygame.MOUSEBUTTONDOWN, pos=(sx, sy), button=1)
    game.step(DT)
    assert match.phase == Phase.RETREAT
    # Escape closes the menu without leaving the match.
    post(pygame.KEYDOWN, key=pygame.K_TAB)
    post(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    game.step(DT)
    assert not menu.open and isinstance(game.scene, MatchScene)


def test_objects_fire_and_new_weapons_render() -> None:
    from src.core.entities import CrateContent, MapObject, ObjectKind, Projectile
    from src.core.events import ChainReaction, CrateCollected, MeleeHit, MineDud, Teleported

    scene = MatchScene(configs(False, False), RANDOM_MAP, scheme(2), seed=9)
    game = Game(scene)
    match = scene.match
    world = match.world
    worm = match.active_worm
    x, y = worm.x, worm.y
    world.add_object(
        MapObject(
            ObjectKind.CRATE,
            x=x + 30,
            y=y - 80,
            parachute=True,
            content=CrateContent("gesundheit", amount=25),
            radius=8.0,
        )
    )
    world.add_object(
        MapObject(
            ObjectKind.CRATE,
            x=x - 30,
            y=y - 80,
            parachute=True,
            content=CrateContent("waffe", weapon_key="mortar"),
            radius=8.0,
        )
    )
    world.add_object(MapObject(ObjectKind.BARREL, x=x + 60, y=y))
    world.add_object(MapObject(ObjectKind.MINE, x=x - 60, y=y, fuse=2.0))
    world.spawn_fires(x + 90, y - 10, 4)
    for key, fuse in (
        ("homing", None),
        ("mortar", None),
        ("cluster", 2.0),
        ("banana", 2.0),
        ("dynamite", 4.0),
        ("mortar:child", None),
        ("banana:child", None),
    ):
        world.add_projectile(Projectile(key, x=x, y=y - 120, vx=40, vy=-10, fuse=fuse))
    world.terrain.fill_segment(x - 40, y - 40, x + 20, y - 50, 7)
    worm.parachute = True
    worm.grounded = False
    worm.vy = 60
    match.target = (x + 100, y)
    for event in (
        ChainReaction(3, x, y),
        CrateCollected(worm, "+1 Mörser", x, y),
        MineDud(x, y),
        MeleeHit(x, y, 1),
        Teleported(worm, x, y, x + 5, y),
    ):
        world.bus.emit(event)
    for key in ("homing", "girder", "cluster", "teleport"):
        match.active_team.ammo[key] = 1
        match.round_number = 5
        match.select_weapon_key(key)
        scene.menu.open = key == "cluster"
        game.update(DT)
        game.draw()
    assert scene.effects.banner is not None and scene.effects.banner[0] == "3er-Kette!"
    from src.core.weapons import all_weapons
    from src.render.weapon_icons import draw_icon

    canvas = pygame.Surface((40, 40))
    for weapon in all_weapons():
        draw_icon(canvas, weapon.icon, (20, 20), 26)
    shots = os.environ.get("SMOKE_SHOT_DIR")  # manual check: save what was drawn
    if shots:
        pygame.image.save(game.canvas, os.path.join(shots, "objects.png"))
