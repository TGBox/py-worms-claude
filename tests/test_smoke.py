"""Headless smoke tests of the full pygame application (menu, maps, rendering, AI match)."""

import copy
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
    from src import options

    options.reset_cache()


def scheme(worms: int) -> GameScheme:
    result = GameScheme()
    result.worms.count = worms
    result.turn.handover_time = 0.0  # tested separately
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
    setup.state.scheme_name = "Standard"
    setup.rebuild()
    assert setup.form.focus_key("scheme")
    post(pygame.KEYDOWN, key=pygame.K_RIGHT)  # next scheme
    game.step(DT)
    assert setup.state.scheme_name != "Standard"
    assert setup.form.focus_key("start")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    game.step(DT)
    assert isinstance(game.scene, MatchScene)
    assert game.scene.match.scheme.name == setup.state.scheme_name
    scene = game.scene
    post(pygame.KEYDOWN, key=pygame.K_ESCAPE)  # Esc pauses ...
    game.step(DT)
    assert scene.paused and isinstance(game.scene, MatchScene)
    tick = scene.match.tick
    game.step(DT)
    game.draw()
    assert scene.match.tick == tick  # nothing moves while paused
    post(pygame.KEYDOWN, key=pygame.K_ESCAPE)  # ... and a second Esc resumes
    game.step(DT)
    assert not scene.paused and isinstance(game.scene, MatchScene)
    post(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    game.step(DT)
    assert scene.pause is not None and scene.pause.form.focus_key("verlassen")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)  # "Spiel verlassen" asks first ...
    game.step(DT)
    assert scene.pause.confirming and isinstance(game.scene, MatchScene)
    post(pygame.KEYDOWN, key=pygame.K_ESCAPE)  # ... Esc says no ...
    game.step(DT)
    assert not scene.pause.confirming and scene.paused
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    assert scene.pause.form.focus_key("ja")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)  # ... "Ja, verlassen" leaves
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
    assert any(e.kind == "fireball" for e in scene.effects.timed) or match.turn_number >= 3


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
    post(pygame.KEYDOWN, key=pygame.K_RETURN)  # the result cards ...
    game.step(DT)
    game.step(DT)
    assert type(game.scene).__name__ == "ResultScene"
    post(pygame.KEYDOWN, key=pygame.K_ESCAPE)  # ... and back to the menu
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
    for index, (worm, state) in enumerate(zip(others, states)):
        worm.state = state
        # Off-screen worms are not drawn (phase 11.2): line them up next to the camera target.
        worm.x, worm.y = match.active_worm.x + 30 * (index + 1), match.active_worm.y
    scene.camera.center_on(match.active_worm.x + 90, match.active_worm.y)
    animator.on_event(Damage(others[-1], 10, 0, 0))
    game.draw()
    for step in range(30):  # animate a while (crawl wave, blinking, backflip rotation)
        animator.update(1 / 30)
        others[0].walk_distance += 1.5
        game.draw()
    animator.update(9.0)  # nothing happens for a while: the active worm gets bored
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
    for _ in range(6):  # the menu glides in (0.15 s)
        game.step(DT)
    cell = menu.rect_of("girder")  # tools: girder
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
    sx, sy = scene.camera.to_canvas(worm.x + 40, worm.y - 60)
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


def test_tools_render_rope_jetpack_laser_and_wrapped_menu() -> None:
    from src.core import tools
    from src.render.weapon_menu import MAX_COLUMNS

    scene = MatchScene(configs(False, False), RANDOM_MAP, scheme(2), seed=9)
    game = Game(scene)
    match = scene.match
    worm, other = match.teams[0].worms[0], match.teams[1].worms[0]
    worm.rope = tools.Rope(worm.x + 40, worm.y - 120, 120.0)
    other.jetpack, other.grounded = 2.0, False
    match.turn_mods.add("lasersight")
    match.teams[0].worms[1].digging = tools.Dig("bohrer", 1.0, 1.0, 0.0, 30.0, 6.0, 0)
    for _ in range(3):
        game.draw()
    assert all(len(weapons) <= MAX_COLUMNS for _, weapons in scene.menu.lines())
    scene.menu.toggle()
    scene.menu.move(0, -1)  # last line: tools (wrapped)
    game.draw()
    assert scene.menu.cursor_weapon() is not None


def test_actors_icons_and_crazy_projectiles_render() -> None:
    from src.core.actors import UPDATERS, Actor
    from src.core.entities import Projectile
    from src.core.events import Confetti, FrogSkipped
    from src.core.weapons import all_weapons
    from src.render.weapon_icons import draw_weapon

    scene = MatchScene(configs(False, False), RANDOM_MAP, scheme(2), seed=9)
    game = Game(scene)
    match = scene.match
    world = match.world
    worm = match.teams[0].worms[0]
    for i, kind in enumerate(UPDATERS):
        if kind != "gravity":
            actor = Actor(kind, worm.x + i * 8, worm.y - 80, life=99, radius=8, weapon_key="cake")
            actor.data.update({"reach": 120, "phase": i})
            world.actors.append(actor)
    for key in ("bow", "molotov", "stickymine", "napalm", "fridges", "balloon"):
        world.projectiles.append(Projectile(key, x=worm.x, y=worm.y - 120, vx=50.0))
    match.teams[1].worms[0].frog = True
    world.bus.emit(Confetti(worm.x, worm.y))
    world.bus.emit(FrogSkipped(worm))
    for _ in range(3):
        game.draw()
    canvas = game.screen
    for weapon in all_weapons():
        draw_weapon(canvas, weapon.key, (40, 40), 0.3, 1.5)
    assert scene.renderer is not None


def test_editor_draws_places_saves_and_test_plays(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("PY_WORMS_DATA_DIR", str(tmp_path))
    from src.core.mapfile import load_map_folder, map_folders
    from src.maps import available_maps, load_map
    from src.scenes.editor_scene import EditorMenuScene, EditorScene

    menu = EditorMenuScene()
    game = Game(menu)
    game.draw()
    menu.items()[1].change(1)  # "Neue Insel"
    editor = menu.next_scene
    assert isinstance(editor, EditorScene) and editor.doc.terrain.solid_count() > 0
    game = Game(editor)

    def click(pos, button=1):  # type: ignore[no-untyped-def]
        editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button))
        editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=button))

    def key(code, mod=0, text=""):  # type: ignore[no-untyped-def]
        editor.handle_event(pygame.event.Event(pygame.KEYDOWN, key=code, mod=mod, unicode=text))

    editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(300, 200), button=1))
    editor.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(360, 220), rel=(60, 20)))
    editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(360, 220), button=1))
    for code, pos in ((pygame.K_3, (500, 300)), (pygame.K_8, (420, 260)), (pygame.K_0, (700, 300))):
        key(code)
        if code == pygame.K_3:
            editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1))
            editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(560, 340), button=1))
        else:
            click(pos)
    key(pygame.K_9)
    click((800, 300))
    key(pygame.K_5)
    for pos in ((100, 400), (200, 400), (150, 480)):
        click(pos)
    click((150, 450), button=3)  # close the polygon
    key(pygame.K_TAB)
    key(pygame.K_t)
    key(pygame.K_PAGEUP)
    editor.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, y=1, x=0))
    for _ in range(3):
        game.draw()
    steps = len(editor.doc.undo_stack)
    key(pygame.K_z, mod=pygame.KMOD_CTRL)
    assert len(editor.doc.undo_stack) == steps - 1
    key(pygame.K_y, mod=pygame.KMOD_CTRL)
    assert len(editor.doc.data.spawns) == 1 and len(editor.doc.data.markers) == 1
    key(pygame.K_s, mod=pygame.KMOD_CTRL)
    editor.naming = ""
    for char in "Smoke":
        key(ord(char.lower()), text=char)
    key(pygame.K_RETURN)
    game.draw()
    folder = map_folders()["Smoke"]
    assert bytes(load_map_folder(folder).terrain.data) == bytes(editor.doc.terrain.data)
    assert "Smoke" in available_maps() and load_map("Smoke", 1, 900).data is not None
    key(pygame.K_F5)
    match_scene = editor.next_scene
    assert isinstance(match_scene, MatchScene)
    play = Game(match_scene)
    for _ in range(5):
        play.step(1 / 60)
    match_scene._back_to_menu()
    assert isinstance(match_scene.next_scene, EditorScene)
    assert EditorMenuScene().items()[3].label() == "Bearbeiten: Smoke"


def test_campaign_tutorial_briefing_mission_and_result(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("PY_WORMS_DATA_DIR", str(tmp_path))
    from src.core.progress import load_progress
    from src.core.teams import TeamProfile
    from src.scenes.mission_scenes import (
        BriefingScene,
        CampaignScene,
        MissionMatchScene,
        MissionResultScene,
        TutorialMenuScene,
    )
    from src.scenes.team_editor import TeamEditorScene

    campaign = CampaignScene()
    game = Game(campaign)
    game.draw()
    campaign.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
    campaign.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert campaign.next_scene is None and "gesperrt" in campaign.message
    campaign.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT))
    campaign.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    briefing = campaign.next_scene
    assert isinstance(briefing, BriefingScene)
    Game(briefing).draw()
    briefing.start(seed=3)
    scene = briefing.next_scene
    assert isinstance(scene, MissionMatchScene)
    play = Game(scene)
    for _ in range(10):
        play.step(1 / 60)
    scene.runner.act({"typ": "nachricht", "text": "Hallo"})
    scene.runner.act({"typ": "sieg"})
    play.step(1 / 60)
    assert load_progress().campaign[scene.mission.id] in ("bronze", "silber", "gold")
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    result = scene.next_scene
    assert isinstance(result, MissionResultScene)
    Game(result).draw()
    assert result.items()[0].label().startswith("Weiter")
    tutorials = TutorialMenuScene()
    Game(tutorials).draw()
    tutorials.items()[0].change(1)
    lesson = tutorials.next_scene
    lesson.start(seed=1)
    tutorial_scene = lesson.next_scene
    Game(tutorial_scene).step(1 / 60)
    assert tutorial_scene.runner.hint
    editor = TeamEditorScene(TeamProfile("Test"))
    assert "wikinger" not in editor.hats and "zylinder" in editor.hats


def test_sound_slowmo_replay_and_gif_of_a_30s_round(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Plan 10 acceptance: the GIF of a 30-second round stays below 8 MB."""
    monkeypatch.setenv("PY_WORMS_DATA_DIR", str(tmp_path))
    from src.audio import synth
    from src.core.events import Explosion, WormDied
    from src.scenes.replay_scene import ReplayScene

    assert synth.explosion() == synth.explosion() and len(synth.squeak()) > 1000
    scene = MatchScene(configs(True, True), RANDOM_MAP, scheme(2), seed=21)
    game = Game(scene)
    start = scene.match.tick
    first = copy.deepcopy(scene.match)
    while scene.match.tick < start + 30 * 60:
        game.step(1 / 60)
    assert scene.sound.played  # events reached the (silent) sound player
    worm = scene.match.teams[0].worms[0]
    scene.match.world.bus.emit(WormDied(worm, worm.x, worm.y))
    scene.match.world.bus.emit(Explosion(worm.x, worm.y, 40, 70))
    game.step(1 / 60)
    assert scene.slowmo > 0
    pytest.importorskip("PIL")
    scene.round_snapshot = first  # treat the whole 30 seconds as one round
    scene.set_paused(True)
    path = scene.export_gif()
    assert path is not None and path.exists()
    assert path.stat().st_size < 8 * 1024 * 1024
    from PIL import Image

    with Image.open(path) as gif:
        assert gif.n_frames > 300 and gif.size == (640, 360)  # identical frames get merged
    replay = scene.replay_last_round()
    assert isinstance(replay, ReplayScene)
    player = Game(replay)
    for _ in range(30):
        player.step(1 / 60)
    replay.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    assert replay.next_scene is scene


def test_spectator_runs_ten_minutes_in_time_lapse() -> None:
    """Plan 10 acceptance: the menu background match runs 10 minutes without hanging."""
    import time

    from src.scenes.spectator import SpectatorMatch

    spectator = SpectatorMatch(seed=4)
    canvas = pygame.Surface((1280, 720))
    started = time.perf_counter()
    for tick in range(10 * 60 * 60):
        spectator.step()
        if tick % 1200 == 0:
            spectator.draw(canvas)
    assert spectator.ticks == 36_000 and spectator.matches >= 2
    assert time.perf_counter() - started < 600


def test_options_modes_and_daily_render(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("PY_WORMS_DATA_DIR", str(tmp_path))
    from src import options as options_module
    from src.scenes.daily_scene import DailyMatchScene, DailyScene
    from src.scenes.menu import MainMenuScene

    options_module.reset_cache()
    opts = options_module.get_options()
    opts.palette, opts.team_patterns, opts.aim_line, opts.hud_scale = (
        "farbenblind-a",
        True,
        True,
        150,
    )
    for mode in ("koenig", "kopfgeld", "schatz"):
        s = scheme(2)
        s.rules.mode = mode
        scene = MatchScene(configs(False, True), RANDOM_MAP, s, seed=5)
        assert scene.mode is not None and scene.hud.scale == 1.5
        assert scene.match.teams[0].color == (230, 159, 0)
        game = Game(scene)
        for _ in range(3):
            game.step(1 / 60)
    menu = MainMenuScene()
    assert menu.spectator is not None
    Game(menu).step(1 / 60)
    daily = DailyScene("2026-12-24")
    Game(daily).draw()
    daily.start()
    match_scene = daily.next_scene
    assert isinstance(match_scene, DailyMatchScene)
    match_scene.match.winner = match_scene.match.teams[0]
    match_scene._game_over()
    assert match_scene.daily_score is not None and match_scene.daily_score >= 300
    assert "Bestwert heute" in DailyScene("2026-12-24").footer[0]
    options_module.reset_cache()


def test_every_weapon_has_a_painted_icon() -> None:
    from src.core.weapons import all_weapons
    from src.render.weapon_icons import icon_surface

    for weapon in all_weapons():
        surface = icon_surface(weapon.icon or weapon.key, 38)
        assert surface is not None and surface.get_size() == (38, 38), weapon.key


def _run_to_tick(scene: MatchScene, tick: int) -> None:
    from src.core.constants import SIM_DT

    scene.ai.think_steps = 100_000
    for _ in range(tick * 40):
        if scene.match.tick >= tick:
            break
        scene.update(SIM_DT, (0, 0))  # at most one simulation step per frame


def test_effects_do_not_change_the_simulation() -> None:
    from src.core.record import state_crc

    crcs = []
    hit_stops = []
    for level in (1.0, 0.0):
        scene = MatchScene(configs(True, True), RANDOM_MAP, scheme(2), seed=21)
        scene.effects.level = level
        stops = 0
        for _ in range(60 * 60 * 3):
            if scene.match.tick >= 60 * 50:
                break
            if scene.effects.hit_stop > 0:
                stops += 1
            scene.ai.think_steps = 100_000
            from src.core.constants import SIM_DT

            scene.update(SIM_DT, (0, 0))
        crcs.append(state_crc(scene.match))
        hit_stops.append(stops)
    assert crcs[0] == crcs[1]
    assert hit_stops[1] == 0


def test_turn_summary_and_f9_record(tmp_path) -> None:
    from src.core.record import MatchRecord

    scene = MatchScene(configs(False, False), RANDOM_MAP, scheme(2), seed=4)
    game = Game(scene)
    match = scene.match
    victim = match.teams[1].worms[0]
    match.world.damage_worm(victim, 33, "bazooka", match.active_worm)
    match.skip_turn()
    for _ in range(80):
        game.step(DT)
        if scene.summary is not None:
            break
    assert scene.summary is not None and scene.summary[0][0] == f"{victim.name} -33"
    game.draw()
    post(pygame.KEYDOWN, key=pygame.K_LEFT)  # any key skips the summary
    game.step(DT)
    assert scene.summary is None
    post(pygame.KEYDOWN, key=pygame.K_F9)
    game.step(DT)
    files = list((persistence.data_dir() / "records").glob("*.json"))
    assert len(files) == 1
    record = MatchRecord.load(files[0])
    assert record.setup.seed == 4 and record.commands[0].name == "skip_turn"


def test_handover_screen_between_humans() -> None:
    hotseat = scheme(1)
    hotseat.turn.handover_time = 4.0
    scene = MatchScene(configs(False, False), RANDOM_MAP, hotseat, seed=3)
    game = Game(scene)
    match = scene.match
    assert scene.handover == 0  # the very first turn needs no hand-over
    match.skip_turn()
    for _ in range(400):
        game.step(DT)
        if scene.handover > 0:
            break
    assert scene.handover > 0 and match.turn_number == 2
    timer = match.turn_timer
    game.draw()
    for _ in range(10):
        game.step(DT)
    assert match.turn_timer == timer  # the turn clock waits for the player
    post(pygame.KEYDOWN, key=pygame.K_SPACE)  # "Bereit?" -> go (the key does not fire)
    game.step(DT)
    assert scene.handover == 0 and not match.charging
    for _ in range(10):
        game.step(DT)
    assert match.turn_timer < timer
    ai = MatchScene(configs(False, True), RANDOM_MAP, hotseat, seed=3)
    ai.match.skip_turn()
    for _ in range(60):
        ai.update(DT, (0, 0))
    assert ai.handover == 0  # never against the computer


def test_scheme_editor_options_and_key_bindings() -> None:
    from src.core.scheme import list_schemes, load_scheme_by_name
    from src.scenes.keybind_scene import KeyBindScene
    from src.scenes.options_scene import OptionsScene
    from src.scenes.scheme_editor import SchemeEditorScene

    editor = SchemeEditorScene()
    game = Game(editor)
    for tab in range(1, len(editor.tabs)):  # (tab 0, first widget would load another scheme)
        editor.switch_tab(tab)
        game.draw()
        post(pygame.KEYDOWN, key=pygame.K_RIGHT)
        game.step(DT)
    editor.switch_tab(editor.tabs.index("Runden"))
    editor.scheme.turn.turn_time = 45.0
    assert editor.form.focus_key("turn_time")
    post(pygame.KEYDOWN, key=pygame.K_LEFT)  # turn time 45 -> 40
    game.step(DT)
    assert editor.scheme.turn.turn_time == 40
    editor.switch_tab(editor.tabs.index("Waffen"))
    editor.scheme.weapon("bazooka").delay = 0
    game.draw()
    assert editor.form.focus_key("bazooka.ammo")
    post(pygame.KEYDOWN, key=pygame.K_e)  # column: delay
    post(pygame.KEYDOWN, key=pygame.K_RIGHT)
    game.step(DT)
    assert editor.form.focused.key == "bazooka.delay"
    assert editor.scheme.weapon("bazooka").delay == 1
    editor.switch_tab(0)
    assert editor.form.focus_key("name")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    for char in "Test":
        post(pygame.KEYDOWN, key=ord(char.lower()), unicode=char)
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    assert editor.scheme.name == "StandardTest"
    assert editor.form.focus_key("save")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    assert "StandardTest" in list_schemes()
    saved = load_scheme_by_name("StandardTest")
    assert saved.turn.turn_time == 40 and saved.weapon("bazooka").delay == 1

    options = OptionsScene()
    game = Game(options)
    game.draw()
    assert options.form.focus_key("effects")
    post(pygame.KEYDOWN, key=pygame.K_RIGHT)
    game.step(DT)
    assert options.options.effects == "reduziert"
    from src import options as options_module

    options_module.reset_cache()
    assert options_module.get_options().effects == "reduziert"  # saved

    binds = KeyBindScene()
    game = Game(binds)
    binds.ensure_built()
    assert binds.form.focus_key("jump")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    post(pygame.KEYDOWN, key=pygame.K_q)
    game.step(DT)
    from src.controls import Action, get_controls

    assert get_controls().matches(Action.JUMP, pygame.K_q)
    game.draw()


def test_battle_setup_map_code_and_preview() -> None:
    from src.scenes.menu import BattleSetupScene, SetupState

    BattleSetupScene.state = SetupState()
    setup = BattleSetupScene()
    game = Game(setup)
    assert setup.state.seed is not None and setup.preview() is not None  # always a map
    first = setup.state.seed
    setup.ensure_built()
    assert setup.form.focus_key("roll")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)  # "Neu würfeln"
    game.step(DT)
    assert setup.state.seed != first and setup.preview() is not None
    code = setup.code()
    assert code.startswith("INSEL-")
    setup.state.seed = 1
    assert setup.form.focus_key("code")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    for char in code.lower():
        post(pygame.KEYDOWN, key=0, unicode=char)
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    assert setup.code() == code and setup.state.seed_locked
    assert BattleSetupScene().state.seed == setup.state.seed  # locked: same map next time
    assert setup.form.focus_key("code")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    for char in "falsch":
        post(pygame.KEYDOWN, key=0, unicode=char)
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    assert "vier Teile" in setup.message
    game.draw()


def test_team_editor_and_profiles_in_battle_setup() -> None:
    from src.core.teams import list_teams
    from src.scenes.menu import BattleSetupScene, SetupState
    from src.scenes.team_editor import TeamEditorScene, TeamsScene

    teams_scene = TeamsScene()
    game = Game(teams_scene)
    game.draw()
    post(pygame.KEYDOWN, key=pygame.K_RETURN)  # "+ Neues Team"
    game.step(DT)
    game.step(DT)
    editor = game.scene
    assert isinstance(editor, TeamEditorScene)
    for tab in range(len(editor.tabs)):
        editor.switch_tab(tab)
        game.draw()
        post(pygame.KEYDOWN, key=pygame.K_RIGHT)
        game.step(DT)
    editor.switch_tab(0)
    assert editor.form.focus_key("name")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    for _ in range(30):
        post(pygame.KEYDOWN, key=pygame.K_BACKSPACE)
    for char in "Testwürmer":
        post(pygame.KEYDOWN, key=0, unicode=char)
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    assert editor.form.focus_key("controller")
    post(pygame.KEYDOWN, key=pygame.K_RIGHT)  # Mensch -> KI
    game.step(DT)
    assert editor.form.focus_key("save")
    post(pygame.KEYDOWN, key=pygame.K_RETURN)
    game.step(DT)
    saved = [t for t in list_teams() if t.name == "Testwürmer"]
    assert saved and saved[0].is_ai

    BattleSetupScene.state = SetupState()
    setup = BattleSetupScene()
    game = Game(setup)
    setup.ensure_built()
    assert setup.form.focus_key("team0")
    before = setup.profile(0).name
    post(pygame.KEYDOWN, key=pygame.K_RETURN)  # opens the team dialog
    game.step(DT)
    assert setup.dialog is not None
    game.draw()
    assert setup.dialog.focus_key("team")
    post(pygame.KEYDOWN, key=pygame.K_RIGHT)
    game.step(DT)
    assert setup.profile(0).name != before
    assert setup.dialog.focus_key("hp")
    post(pygame.KEYDOWN, key=pygame.K_RIGHT)
    game.step(DT)
    post(pygame.KEYDOWN, key=pygame.K_ESCAPE)  # closes the dialog, not the screen
    game.step(DT)
    assert setup.dialog is None and setup.next_scene is None
    config = setup.config(0)
    assert config.profile is not None and config.handicap.hp_percent == 125
    game.draw()


def test_ai_match_with_profiles_records_stats_and_speech() -> None:
    from src.core.progress import load_progress
    from src.core.teams import list_teams, save_team

    teams = list_teams()
    for team in teams[:2]:
        save_team(team)
    from src.core.match import TeamConfig as Config

    configs = [Config(t.name, t.color, True, difficulty="experte", profile=t) for t in teams[:2]]
    scene = MatchScene(configs, RANDOM_MAP, scheme(1), seed=12)
    scene.ai.think_steps = 100_000
    game = Game(scene)
    match = scene.match
    for frame in range(int(10 * 60 / DT)):
        game.handle_events()
        game.update(DT)
        if frame % 10 == 0:
            game.draw()
        if match.phase == Phase.GAME_OVER:
            break
    assert match.phase == Phase.GAME_OVER
    for _ in range(30):
        game.step(DT)
    stats = [t.stats.games for t in list_teams() if t.id in {teams[0].id, teams[1].id}]
    assert stats == [1, 1]
    assert load_progress().counters.get("spiele", 0) == 0  # no human team: no achievements
    assert scene.renderer.animator.drawn_poses


def test_remote_match_by_turn_file() -> None:
    from src.core.remote import RemoteGame, list_games
    from src.scenes.remote_scene import RemoteMatchScene, RemoteMenuScene

    sch = scheme(1)
    game = RemoteGame.new(5, RANDOM_MAP, sch, configs(False, False), [0, 1], "test")
    scene = RemoteMatchScene(game, 0)
    app = Game(scene)
    assert scene.human_turn  # player 0 moves team 1
    scene.match.skip_turn()
    for _ in range(400):
        app.step(DT)
        if scene.saved_to is not None:
            break
    assert scene.saved_to is not None and scene.saved_to.exists()
    assert not scene.human_turn  # team 2 belongs to the other player
    app.draw()
    # The other computer opens the file: the turn is replayed, then player 1 moves.
    received = RemoteGame.load(scene.saved_to)
    other = RemoteMatchScene(received, 1)
    app = Game(other)
    assert other.pending and not other.human_turn
    app.draw()
    post(pygame.KEYDOWN, key=pygame.K_SPACE)  # skip the replay
    app.step(DT)
    assert not other.pending and other.human_turn
    menu = RemoteMenuScene()
    Game(menu).draw()
    assert list_games()


def test_smoke_option_runs_menu_and_match(monkeypatch: pytest.MonkeyPatch) -> None:
    """`--smoke N` (phase 11.3) ends with exit code 0; a required but missing kernel gives 3."""
    from src import main as entry
    from src.core import native

    monkeypatch.setattr(pygame, "quit", lambda: None)  # keep cached fonts for later tests
    assert entry.run_smoke(0.5) == 0
    monkeypatch.setenv("PY_WORMS_REQUIRE_NATIVE", "1")
    monkeypatch.setattr(native, "available", lambda: False)
    assert entry.run_smoke(0.1) == 3
