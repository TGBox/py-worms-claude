"""Plan 3: look and controls (gallery, camera zoom, UI toolkit, transitions)."""

import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

pygame = pytest.importorskip("pygame")

from src.core import persistence


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv(persistence.DATA_DIR_ENV, str(tmp_path / "data"))
    from src import options

    options.reset_cache()


# ------------------------------------------------------------------ gallery (16.1)
def test_every_gallery_scene_renders(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from src import screens

    written = screens.render(None, tmp_path / "bilder")
    assert len(written) == len(screens.scenes())
    sheet = screens.contact_sheet(written, tmp_path / "uebersicht.png")
    assert sheet.exists() and all(path.stat().st_size > 10_000 for path in written)


# ------------------------------------------------------------------ camera zoom (16.2, 16.3)
def test_camera_maps_world_canvas_and_layer_at_every_zoom() -> None:
    from src.render.camera import MAX_ZOOM, Camera

    camera = Camera(1280, 720, 2000, 1000)
    for zoom in (camera.min_zoom, 1.0, 1.25, 1.5, 2.0, MAX_ZOOM):
        camera.set_zoom(zoom)
        camera.center_on(1000, 500)
        assert camera.layer_size == (round(1280 / camera.zoom), round(720 / camera.zoom))
        for sx, sy in ((0, 0), (640, 360), (1279, 719)):
            wx, wy = camera.to_world(sx, sy)
            cx, cy = camera.to_canvas(wx, wy)
            assert abs(cx - sx) <= 1 and abs(cy - sy) <= 1
        lx, ly = camera.to_screen(*camera.to_world(640, 360))
        assert abs(lx * camera.scale - 640) <= 2 and abs(ly * camera.scale - 360) <= 2
    assert Camera(1280, 720, 2000, 1000).clamp_zoom(99) == MAX_ZOOM


def test_zoom_keeps_the_anchor_point_and_overview_shows_the_whole_map() -> None:
    from src.render.camera import Camera

    camera = Camera(1280, 720, 2000, 1000)
    camera.center_on(900, 600)
    before = camera.to_world(300, 200)
    camera.set_zoom(1.8, (300, 200))
    after = camera.to_world(300, 200)
    assert abs(before[0] - after[0]) < 1 and abs(before[1] - after[1]) < 1
    camera.set_zoom(camera.min_zoom)
    assert camera.view_width >= 2000
    assert camera.visible(0, 500) and camera.visible(1999, 500)
    camera.zoom_to(1.5)
    for _ in range(120):
        camera.step_zoom(1 / 60)
    assert camera.zoom == 1.5


def match_scene(seed: int = 5):  # type: ignore[no-untyped-def]
    from src.core.match import TeamConfig
    from src.core.scheme import GameScheme
    from src.maps import RANDOM_MAP
    from src.scenes.match_scene import MatchScene

    scheme = GameScheme()
    scheme.worms.count = 2
    scheme.turn.handover_time = 0.0
    configs = [TeamConfig("A", (200, 60, 60), True), TeamConfig("B", (60, 60, 200), True)]
    return MatchScene(configs, RANDOM_MAP, scheme, seed)


def test_match_zooms_by_option_keys_and_ctrl_wheel(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

    pygame.init()
    scene = match_scene()
    assert scene.camera.zoom == pytest.approx(1.5)  # option default (plan 3, C.3.2)
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    scene.draw(canvas)
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_PAGEUP, mod=0))
    assert scene.user_zoom == pytest.approx(1.5 * 1.25)
    monkeypatch.setattr(pygame.key, "get_mods", lambda: pygame.KMOD_CTRL)
    scene.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1))
    assert scene.user_zoom == pytest.approx(1.5)
    monkeypatch.setattr(pygame.key, "get_mods", lambda: 0)
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_z, mod=0))
    for _ in range(60):
        scene.update(1 / 30, (0, 0))
    assert scene.overview and scene.camera.zoom == pytest.approx(scene.camera.min_zoom, abs=0.01)
    scene.draw(canvas)
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_z, mod=0))
    for _ in range(60):
        scene.update(1 / 30, (0, 0))
    assert scene.camera.zoom == pytest.approx(1.5, abs=0.01)


def test_zoom_does_not_change_the_simulation() -> None:
    from src.core.record import state_crc
    from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

    pygame.init()
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    results = []
    for zoom in (1.0, 2.0, 0.1):
        scene = match_scene(seed=12)
        scene.user_zoom = scene.camera.clamp_zoom(zoom)
        scene.camera.set_zoom(scene.user_zoom)
        scene.camera.zoom_to(scene.user_zoom)
        for _ in range(240):
            scene.update(1 / 30, (0, 0))
            scene.draw(canvas)
        results.append(state_crc(scene.match))
    assert len(set(results)) == 1


# ------------------------------------------------------------------ UI toolkit (16.4, 16.5)
def test_form_moves_focus_geometrically_and_changes_values() -> None:
    from src.ui.widgets import Button, Choice, Form, Heading, Slider, TextInput, Toggle

    state = {"choice": "b", "on": False, "level": 0.5, "name": "Anna", "pressed": 0}
    form = Form()
    form.set(
        [
            Heading("Gruppe"),
            Choice(
                "Wahl",
                key="choice",
                options=[("a", "A"), ("b", "B")],
                get=lambda: state["choice"],
                set=lambda v: state.update(choice=v),
            ),
            Toggle("Schalter", key="on", get=lambda: state["on"], set=lambda v: state.update(on=v)),
            Slider(
                "Stufe",
                key="level",
                get=lambda: state["level"],
                set=lambda v: state.update(level=v),
                low=0,
                high=1,
                step=0.25,
            ),
            TextInput(
                "Name", key="name", get=lambda: state["name"], set=lambda v: state.update(name=v)
            ),
            Button("Los", key="go", action=lambda: state.update(pressed=state["pressed"] + 1)),
        ]
    )
    form.layout(pygame.Rect(50, 100, 600, 400))
    assert form.focused.key == "choice"  # headings are skipped
    assert form.key("right") and state["choice"] == "a"
    form.key("down")
    form.key("confirm")
    assert state["on"] is True
    form.key("down")
    form.key("left")
    assert state["level"] == 0.25
    form.key("down")
    form.key("confirm")
    assert form.editing is not None
    for key, char in ((pygame.K_BACKSPACE, ""), (pygame.K_a, "a")):
        form.type(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=char))
    form.type(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode=""))
    assert state["name"] == "Anna"[:-1] + "a" and form.editing is None
    form.key("down")
    form.key("confirm")
    assert state["pressed"] == 1
    form.key("down")  # wraps to the first focusable widget
    assert form.focused.key == "choice"
    slider = form.widgets[3]
    form.click(slider._track().midright, 1)
    assert state["level"] == 1.0
    form.hover((slider._track().left, slider.rect.centery))  # dragging
    form.release()
    assert state["level"] == 0.0


def test_focus_navigation_finds_neighbours_in_a_grid() -> None:
    from src.ui.widgets import Button, Form

    form = Form()
    buttons = [Button(f"{r}{c}", key=f"{r}{c}") for r in "ab" for c in "12"]
    form.set(buttons)
    for button, (x, y) in zip(buttons, ((0, 0), (200, 0), (0, 50), (200, 50)), strict=True):
        button.rect = pygame.Rect(x, y, 150, 40)
    form.focus = 0
    form.move("right")
    assert form.focused.key == "a2"
    form.move("down")
    assert form.focused.key == "b2"
    form.move("left")
    assert form.focused.key == "b1"
    assert not form.move("left")  # nothing further left: focus stays


def test_options_screen_changes_and_saves_values_by_keys_and_mouse() -> None:
    from src import options as options_module
    from src.scenes.options_scene import TABS, OptionsScene
    from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

    pygame.init()
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    scene = OptionsScene()
    for index in range(len(TABS)):
        scene.switch_tab(index)
        scene.update(1 / 30, (0, 0))
        scene.draw(canvas)
    scene.switch_tab(0)
    scene.draw(canvas)
    assert scene.form.focus_key("zoom")
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0))
    assert scene.options.zoom == 2.0
    options_module.reset_cache()
    assert options_module.get_options().zoom == 2.0  # saved at once
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB, mod=0))
    assert scene.tab == 1
    scene.draw(canvas)
    volume = next(w for w in scene.form.widgets if w.key == "volume")
    scene.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=volume._track().topleft, button=1)
    )
    assert scene.options.volume == 0.0
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0))
    assert type(scene.next_scene).__name__ == "MainMenuScene"


def test_list_menus_keep_their_logic_in_the_new_look() -> None:
    from src.scenes.lan_scene import LanMenuScene
    from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

    pygame.init()
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    scene = LanMenuScene()
    scene.update(1 / 30, (0, 0))
    scene.draw(canvas)
    rows = scene.form.widgets
    assert rows and all(row.rect.left < 100 for row in rows)
    scene.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=rows[1].rect.center, rel=(0, 0)))
    assert scene.selected == 1  # the old list API still works
    assert scene.items()[1].label() == "Spiel eröffnen"
    scene.listener.close()


# ------------------------------------------------------------------ transitions (16.6)
def test_transitions_fade_or_darken_and_capture_the_menu_backdrop() -> None:
    from src.main import Game
    from src.scenes.match_scene import MatchScene
    from src.scenes.menu import MainMenuScene
    from src.scenes.options_scene import OptionsScene
    from src.ui import backdrop, transition

    backdrop.clear()
    game = Game(MainMenuScene())
    game.step(1 / 30)
    game.switch(OptionsScene())
    assert backdrop.available()  # the main menu's battle is behind the sub menus now
    assert game.transition is not None and game.transition.kind == "fade"
    for _ in range(int(transition.DURATION * 30) + 2):
        game.step(1 / 30)
    assert game.transition is None
    game.switch(match_scene())
    assert game.transition.kind == "black"
    game.step(1 / 30)
    assert isinstance(game.scene, MatchScene)
    from src.options import get_options

    get_options().effects = "aus"
    game.switch(OptionsScene())
    assert game.transition is None  # effects off: switch at once


# ------------------------------------------------------------------ mouse aim (17.1, 17.2)
def human_match(seed: int = 21):  # type: ignore[no-untyped-def]
    from src.core.match import TeamConfig
    from src.core.scheme import GameScheme
    from src.maps import RANDOM_MAP
    from src.scenes.match_scene import MatchScene

    scheme = GameScheme()
    scheme.worms.count = 1
    scheme.turn.handover_time = 0.0
    scheme.crates.chance = 0.0
    configs = [TeamConfig("A", (200, 60, 60), False), TeamConfig("B", (60, 60, 200), True)]
    scene = MatchScene(configs, RANDOM_MAP, scheme, seed)
    scene.match.select_weapon_key("bazooka")
    return scene


def move_mouse(scene, pos) -> None:  # type: ignore[no-untyped-def]
    scene.handle_event(
        pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(1, 1), buttons=(0, 0, 0))
    )
    scene.mouse_pos = pos


def steps(scene, count: int) -> None:  # type: ignore[no-untyped-def]
    from src.core.constants import SIM_DT

    for _ in range(count):
        scene._step(SIM_DT)


def test_mouse_aims_with_face_and_aim_commands_and_charges_with_the_left_button() -> None:
    import math

    pygame.init()
    scene = human_match()
    match = scene.match
    worm = match.active_worm
    cx, cy = scene.camera.to_canvas(worm.x, worm.y)
    side = -worm.facing  # behind the worm: it has to turn first
    move_mouse(scene, (cx + side * 100, cy - 100))  # up and backwards: 45°
    steps(scene, 4)
    assert worm.facing == side and abs(worm.aim - math.radians(45)) < 0.02
    names = [c.name for c in match.log]
    assert "face" in names and "aim" in names
    before = len(match.log)
    steps(scene, 10)  # the mouse does not move: no further commands
    assert len(match.log) == before
    scene.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(cx + side * 100, cy - 100), button=1)
    )
    assert match.charging
    move_mouse(scene, (cx - side * 100, cy - 100))  # behind the worm while charging: no turning
    steps(scene, 10)
    assert worm.facing == side
    scene.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(cx - side * 100, cy - 100), button=1)
    )
    assert not match.charging and match.world.projectiles


def test_keys_win_over_the_mouse_until_it_moves_again_and_the_option_turns_it_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pygame.init()
    scene = human_match()
    match = scene.match
    worm = match.active_worm
    cx, cy = scene.camera.to_canvas(worm.x, worm.y)
    move_mouse(scene, (cx + 100, cy))  # horizontal
    steps(scene, 2)
    held = {pygame.K_UP}

    class Pressed:
        def __getitem__(self, key: int) -> bool:
            return key in held

    monkeypatch.setattr(pygame.key, "get_pressed", Pressed)
    steps(scene, 20)
    aimed = worm.aim
    assert scene.input_mode == "keys" and aimed > 0.4
    held.clear()
    steps(scene, 10)
    assert worm.aim == aimed  # the resting mouse does not pull the aim back
    scene.options.mouse_aim = False
    move_mouse(scene, (cx + 100, cy + 80))
    steps(scene, 10)
    assert worm.aim == aimed


def test_edge_scrolling_moves_the_camera_only_after_real_mouse_movement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pygame.init()
    scene = human_match()
    monkeypatch.setattr(pygame.mouse, "get_focused", lambda: True)
    scene.camera.center_on(1000, 500)
    x0 = scene.camera.x
    scene.mouse_pos = (0, 360)
    scene._edge_scroll(1 / 30)  # headless: no mouse movement seen yet
    assert scene.camera.x == x0
    move_mouse(scene, (2, 360))
    scene._edge_scroll(1 / 30)
    assert scene.camera.x < x0


def test_mouse_aimed_turn_replays_identically_and_keeps_turn_files_small() -> None:
    import json

    from src.core.match import replay
    from src.core.record import state_crc
    from src.core.remote import _pack

    pygame.init()
    sizes = {}
    for mode in ("keys", "mouse"):
        scene = human_match(seed=33)
        match = scene.match
        start = copy_match(match)
        worm = match.active_worm
        cx, cy = scene.camera.to_canvas(worm.x, worm.y)
        if mode == "mouse":
            for i in range(40):  # a steady sweep upwards over 40 ticks
                move_mouse(scene, (cx + 120, cy - 3 * i))
                steps(scene, 1)
            scene.handle_event(
                pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=scene.mouse_pos, button=1)
            )
            steps(scene, 30)
            scene.handle_event(
                pygame.event.Event(pygame.MOUSEBUTTONUP, pos=scene.mouse_pos, button=1)
            )
        else:
            for _ in range(28):
                match.aim(0.0267)
                steps(scene, 1)
            match.start_charge()
            steps(scene, 30)
            match.release_charge()
        steps(scene, 400)
        replayed = replay(start, list(match.log), match.tick, 1 / 60)
        assert state_crc(replayed) == state_crc(match)
        sizes[mode] = len(json.dumps(_pack(match.log)))
    assert sizes["mouse"] <= 2 * sizes["keys"] + 200, sizes


def copy_match(match):  # type: ignore[no-untyped-def]
    import copy

    return copy.deepcopy(match)


def test_crosshair_charge_ring_and_fuse_badge_are_drawn_sharp() -> None:
    from src.render import world_renderer
    from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

    pygame.init()
    scene = human_match()
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    match = scene.match
    worm = match.active_worm
    scene.draw(canvas)
    cx, cy = scene.camera.to_canvas(worm.x, worm.y)
    dx, dy = worm.aim_vector()
    cross = (
        round(cx + dx * world_renderer.CROSS_DISTANCE),
        round(cy + dy * world_renderer.CROSS_DISTANCE),
    )
    ring = canvas.get_at((cross[0] + world_renderer.CROSS_RADIUS, cross[1]))[:3]
    assert ring in (match.teams[0].color, world_renderer.AIM_OUTLINE)
    match.select_weapon_key("grenade")
    match.start_charge()
    steps(scene, 20)
    scene.draw(canvas)  # charge ring and fuse badge
    assert world_renderer.charge_color(0.0)[1] > world_renderer.charge_color(1.0)[1]


# ------------------------------------------------------------------ weapon menu (17.3, 17.4)
def test_every_weapon_has_a_german_description() -> None:
    from src.core.weapons import all_weapons

    missing = [w.key for w in all_weapons() if not w.key.startswith("mod.") and not w.text]
    assert missing == []
    assert all(w.text.endswith(".") for w in all_weapons() if not w.key.startswith("mod."))


def test_weapon_menu_hides_empty_weapons_shows_all_on_request_and_explains() -> None:
    from src.core.weapons import get_weapon
    from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

    pygame.init()
    scene = human_match()
    menu, match = scene.menu, scene.match
    shown = [w.key for _, weapons in menu.lines() for w in weapons]
    assert all(match.ammo(get_weapon(k)) != 0 for k in shown)
    assert "homing" in shown  # delayed, but usable later in this match
    assert "piano" not in shown  # no ammo in the standard scheme
    assert len(menu.lines()) <= menu.visible_lines()  # standard: no scrolling needed
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB, mod=0))
    assert menu.open and menu.cursor_weapon().key == "bazooka"
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_0, mod=0))
    assert menu.show_all and "piano" in [w.key for _, ws in menu.lines() for w in ws]
    assert menu.cursor_weapon().key == "bazooka"  # the cursor stays on its weapon
    assert "keine Munition" in menu.facts(get_weapon("piano"))
    assert "ab Runde 2" in menu.facts(get_weapon("homing"))
    assert "Schaden 50" in menu.facts(get_weapon("bazooka"))
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    for _ in range(8):
        scene.update(1 / 30, (0, 0))
    assert menu.slide == 1.0
    scene.draw(canvas)
    girder = menu.rect_of("girder")
    assert girder is not None and menu.weapon_at(girder.center).key == "girder"
    menu.wheel(-5)  # scrolls when everything is shown
    assert menu.scroll >= 0
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0))
    assert not menu.open
    scene.update(1 / 30, (0, 0))
    assert 0 < menu.slide < 1  # glides out


# ------------------------------------------------------------------ quick bar (17.5, 17.6)
def test_quick_bar_follows_choices_and_switches_by_wheel_x_and_click() -> None:
    from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

    pygame.init()
    scene = human_match()
    match, bar = scene.match, scene.quickbar
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    scene.update(1 / 30, (0, 0))
    assert [w.key for w in bar.slots()][:3] == ["bazooka", "grenade", "shotgun"]
    match.select_weapon_key("uzi")
    scene.update(1 / 30, (0, 0))
    assert bar.slots()[0].key == "uzi"  # most recent first
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_x, mod=0))
    assert match.weapon.key == "bazooka"  # X: back to the previous weapon
    scene.update(1 / 30, (0, 0))
    scene.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1))
    assert match.weapon.key == bar.slots()[1].key
    scene.draw(canvas)
    key, rect = bar.rects[2]
    scene.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=rect.center, button=1))
    assert match.weapon.key == key
    assert all(c.name.startswith("select_weapon") for c in match.log if c.name != "aim")
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_h, mod=0))
    assert not scene.show_help


def test_pinned_weapons_come_first_and_are_saved_in_the_players_team(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from src.core.match import TeamConfig
    from src.core.scheme import GameScheme
    from src.core.teams import TeamProfile, list_teams, save_team
    from src.maps import RANDOM_MAP
    from src.scenes.match_scene import MatchScene

    pygame.init()
    profile = TeamProfile("Eigene", (10, 200, 10))
    save_team(profile)
    scheme = GameScheme()
    scheme.worms.count = 1
    scheme.turn.handover_time = 0.0
    configs = [
        TeamConfig("Eigene", (10, 200, 10), False, profile=profile),
        TeamConfig("B", (60, 60, 200), True),
    ]
    scene = MatchScene(configs, RANDOM_MAP, scheme, 3)
    scene.update(1 / 30, (0, 0))
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB, mod=0))
    scene.menu._cursor_to("teleport")
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f, mod=0))
    assert scene.quickbar.slots()[0].key == "teleport"
    stored = next(t for t in list_teams() if t.id == profile.id)
    assert stored.favorites == ["teleport"]
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f, mod=0))
    assert "teleport" not in next(t for t in list_teams() if t.id == profile.id).favorites


# ------------------------------------------------------------------ living worms (phase 18)
def animator_scene(seed: int = 7):  # type: ignore[no-untyped-def]
    pygame.init()
    scene = human_match(seed)
    canvas = pygame.Surface((1280, 720))
    scene.draw(canvas)
    return scene, canvas


def test_pose_changes_blend_smoothly_and_squash_springs_back() -> None:
    from src.core.entities import WormState
    from src.render.worm_animator import BLEND_TIME, WormAnimator

    scene, _ = animator_scene()
    animator: WormAnimator = scene.renderer.animator
    worm = scene.match.world.worms[1]
    animator.update(0.2)
    before, _ = animator.animated_spine(worm, animator.pose(worm))
    worm.state = WormState.JUMP
    animator.update(1 / 120)
    mid, _ = animator.animated_spine(worm, animator.pose(worm))
    # Half a blend step in: no point jumps more than a few pixels between frames.
    assert max(abs(a[1] - b[1]) for a, b in zip(before, mid, strict=True)) < 3.0
    animator.update(BLEND_TIME)
    target, _ = animator.spine(worm, "jump")
    anim = animator.anim(worm)
    anim.squash = anim.squash_vel = 0.0
    done, _ = animator.animated_spine(worm, "jump")
    assert done == target
    anim.squash_vel = 4.0
    peak = 0.0
    for _ in range(120):
        animator.update(1 / 60)
        peak = max(peak, anim.squash)
    assert 0.03 < peak and abs(anim.squash) < 0.01  # it wobbles and settles


def test_landing_raises_dust_and_fall_damage_brings_stars() -> None:
    from src.core.events import Damage

    scene, canvas = animator_scene()
    animator = scene.renderer.animator
    worm = scene.match.world.worms[1]
    anim = animator.anim(worm)
    anim.grounded, anim.last_vy = False, 400.0
    worm.grounded = True
    animator.update(1 / 60)
    assert animator.dust and anim.squash_vel > 3
    particles = len(scene.effects.particles)
    scene.draw(canvas)
    assert not animator.dust and len(scene.effects.particles) > particles
    animator.on_event(Damage(worm, 12, worm.x, worm.y, source="fall"))
    assert anim.stars > 0
    scene.draw(canvas)


def test_weapon_is_drawn_in_the_hand_with_cached_rotations_and_recoil() -> None:
    import math

    from src.core.events import WeaponFired
    from src.core.weapons import all_weapons
    from src.render.worm_animator import ANGLE_STEPS, DRAW_TIME

    scene, canvas = animator_scene()
    animator = scene.renderer.animator
    worm = scene.match.active_worm
    for _ in range(int(DRAW_TIME * 60) + 2):
        animator.update(1 / 60)
    anim = animator.anim(worm)
    assert anim.weapon == "bazooka" and anim.draw == 1.0
    for step in range(200):  # many aim angles share a bounded cache
        worm.aim = step * 0.05 - 1.5
        animator._held_surface("bazooka", worm.aim, worm.facing)
    assert len([k for k in animator._rotated if k[0] == "bazooka"]) <= 2 * ANGLE_STEPS
    for weapon in all_weapons():  # every weapon can be held, icon or vector fallback
        anim.weapon, anim.draw, anim.weapon_angle = weapon.key, 1.0, math.pi / 4
        animator._draw_held(canvas, worm, anim, (400.0, 300.0))
    animator.on_event(WeaponFired(worm, "uzi"))
    assert anim.recoil > 0 and anim.muzzle > 0
    scene.match.select_weapon_key("shotgun")
    animator.update(1 / 60)
    assert anim.weapon == "shotgun" and anim.draw < 0.5  # drawn again from the start


def test_bored_worm_after_eight_quiet_seconds_and_input_wakes_it() -> None:
    from src.render.worm_animator import BORED_AFTER

    scene, canvas = animator_scene()
    animator = scene.renderer.animator
    worm = scene.match.active_worm
    animator.update(BORED_AFTER - 1)
    assert animator.pose(worm) != "bored"
    animator.update(2.0)
    assert animator.pose(worm) == "bored"
    scene.draw(canvas)
    worm.x += 5  # it moves: no longer bored
    animator.update(1 / 60)
    assert animator.pose(worm) != "bored"


def test_drowning_bubbles_and_death_puff_before_the_gravestone() -> None:
    from src.core.events import WormDied, WormDrowned
    from src.render.effects import GRAVESTONE_DROP, Effects

    scene, canvas = animator_scene()
    effects = Effects(seed=1)
    worm = scene.match.world.worms[1]
    effects.spawn(WormDrowned(worm, worm.x, worm.y))
    for _ in range(60):
        effects.update(1 / 60, scene.match.world.terrain, scene.match.world.water_level)
    assert any(p.ring for p in effects.particles)
    effects.spawn(WormDied(worm, worm.x, worm.y))
    stone = effects.gravestones[-1]
    assert stone.drop == GRAVESTONE_DROP and any(e.kind == "puff" for e in effects.timed)
    effects.draw(canvas, scene.camera)
    for _ in range(30):
        effects.update(1 / 60, scene.match.world.terrain, scene.match.world.water_level)
    assert stone.drop == 0.0
    effects.draw(canvas, scene.camera)


def test_animations_do_not_change_the_simulation() -> None:
    from src.core.record import state_crc

    pygame.init()
    canvas = pygame.Surface((1280, 720))
    results = []
    for draw in (False, True):
        scene = match_scene(seed=19)
        for _ in range(240):
            scene.update(1 / 30, (0, 0))
            if draw:
                scene.draw(canvas)
        results.append(state_crc(scene.match))
    assert results[0] == results[1]


def test_effect_levels_do_not_change_the_simulation() -> None:
    """Hit stop only delays frames: at the same tick the world is identical (phase 19)."""
    from src.core.constants import SIM_DT
    from src.core.record import state_crc

    pygame.init()
    canvas = pygame.Surface((1280, 720))
    results = []
    for level in (0.0, 0.4, 1.0):
        scene = match_scene(seed=23)
        scene.effects.level = level
        while scene.match.tick < 600:  # at most one tick per update of SIM_DT
            scene.update(SIM_DT, (0, 0))
            scene.draw(canvas)
        results.append(state_crc(scene.match))
    assert len(set(results)) == 1


# ------------------------------------------------------------------ explosions and projectiles (phase 19)
def test_particle_pool_keeps_its_limits_and_effects_off_means_no_particles() -> None:
    from src.core.events import Explosion, Tracer
    from src.render.effects import MAX_PARTICLES, MAX_SMOKE, Effects

    pygame.init()
    effects = Effects(seed=3)
    for i in range(40):
        effects.spawn(Explosion(100 + i * 10, 300, 100, 60))
        effects.spawn(Tracer(0, 0, 50, 50))
    assert len(effects.particles) <= MAX_PARTICLES and len(effects.smoke) <= MAX_SMOKE
    kinds = {e.kind for e in effects.timed}
    assert {"fireball", "shock"} <= kinds and any(p.streak for p in effects.particles)
    off = Effects(seed=3, level=0.0)
    off.spawn(Explosion(100, 300, 60, 60))
    for kind in ("smoke", "spark", "glitter", "fire"):
        off.trail(kind, 10, 10)
    off.dust(10, 10, 5)
    assert not off.particles and not off.smoke and off.shake == 0


def test_soft_circles_are_cached_per_size_step_and_smoke_drifts_with_the_wind() -> None:
    from src.core.events import Explosion
    from src.core.terrain import Terrain
    from src.render import effects as fx

    pygame.init()
    first = fx.soft_circle(20.4, (90, 90, 90))
    assert fx.soft_circle(20.9, (90, 90, 90)) is first
    effects = fx.Effects(seed=4)
    effects.spawn(Explosion(500, 300, 50, 50))
    start = sum(c.x for c in effects.smoke) / len(effects.smoke)
    terrain = Terrain(1000, 600)
    for _ in range(60):
        effects.update(1 / 30, terrain, 590, wind=1.0)
    drift = sum(c.x for c in effects.smoke) / len(effects.smoke)
    assert drift > start + 20


def test_big_explosions_shake_more_and_freeze_only_at_full_effects() -> None:
    from src.core.events import Explosion
    from src.render.effects import BIG_EXPLOSION, Effects

    small, big, reduced = Effects(1), Effects(1), Effects(1, level=0.4)
    small.spawn(Explosion(0, 0, 15, 15))
    big.spawn(Explosion(0, 0, BIG_EXPLOSION + 30, 40))
    reduced.spawn(Explosion(0, 0, BIG_EXPLOSION + 30, 40))
    assert big.shake > small.shake and big.hit_stop > 0
    assert reduced.hit_stop == 0 and reduced.shake < big.shake


def test_explosions_leave_burn_marks_in_the_picture_only() -> None:
    scene, canvas = animator_scene()
    world = scene.match.world
    worm = world.worms[1]
    grid = bytes(world.terrain.data)
    world.explode(worm.x, worm.y + 10, 30, 0, source="bazooka")
    grid_after = bytes(world.terrain.data)
    view = scene.renderer.terrain_view
    texture = bytes(view._texture)
    scene.update(1 / 30, (0, 0))
    scene.draw(canvas)
    assert bytes(world.terrain.data) == grid_after != grid  # burning does not touch the grid
    assert bytes(view._texture) != texture and not scene.effects.scorches


def test_every_projectile_has_a_valid_trail_and_mods_may_name_one() -> None:
    from src.core.weapons import all_weapons
    from src.core.weapons.params import check_params
    from src.render.trails import TRAIL_KINDS, trail_of

    for weapon in all_weapons():
        assert trail_of(weapon.key) in TRAIL_KINDS
    assert trail_of("bazooka") == "smoke" and trail_of("grenade") == "none"
    assert trail_of("dynamite") == "spark" and trail_of("duck") == "glitter"
    assert trail_of("molotov") == "fire" and trail_of("banana:child") == "none"
    assert check_params("ballistic", {"trail": "glitter"}) == []
    assert check_params("ballistic", {"trail": "regenbogen"})


def test_bouncing_grenade_kicks_up_dust() -> None:
    from src.core.entities import Projectile

    scene, _canvas = animator_scene()
    renderer = scene.renderer
    grenade = Projectile(x=600, y=300, vx=40, vy=200, radius=2, weapon_key="grenade", bounce=0.5)
    renderer._fall_speeds = {id(grenade): 200.0}
    grenade.vy = -80
    speeds: dict[int, float] = {}
    before = len(scene.effects.particles)
    renderer._watch_bounce(scene.effects, grenade, speeds)
    assert len(scene.effects.particles) > before and speeds[id(grenade)] == -80


# ------------------------------------------------------------------ menus in the new style (phase 20)
def all_scene_classes():  # type: ignore[no-untyped-def]
    import importlib
    import pkgutil

    import src.scenes as package
    from src.scenes.base import Scene

    for module in pkgutil.iter_modules(package.__path__):
        importlib.import_module(f"src.scenes.{module.name}")
    found, todo = set(), [Scene]
    while todo:
        for sub in todo.pop().__subclasses__():
            if sub not in found:
                found.add(sub)
                todo.append(sub)
    return found


def test_no_screen_uses_the_old_list_any_more() -> None:
    from src.scenes.menu import MainMenuScene
    from src.scenes.ui import ListMenuScene

    old = {cls.__name__ for cls in all_scene_classes() if issubclass(cls, ListMenuScene)}
    assert old <= {"ListMenuScene", "TabbedMenuScene", MainMenuScene.__name__}


def screens_without_arguments():  # type: ignore[no-untyped-def]
    from src.scenes.keybind_scene import KeyBindScene
    from src.scenes.lan_scene import LanMenuScene
    from src.scenes.menu import BattleSetupScene
    from src.scenes.mission_scenes import CampaignScene, TutorialMenuScene
    from src.scenes.mods_scene import ModsScene
    from src.scenes.options_scene import OptionsScene
    from src.scenes.remote_scene import RemoteMenuScene
    from src.scenes.scheme_editor import SchemeEditorScene
    from src.scenes.team_editor import TeamsScene

    return [
        BattleSetupScene,
        OptionsScene,
        TeamsScene,
        SchemeEditorScene,
        LanMenuScene,
        RemoteMenuScene,
        ModsScene,
        CampaignScene,
        TutorialMenuScene,
        KeyBindScene,
    ]


def test_every_screen_reaches_each_control_by_keys_and_by_mouse() -> None:
    from src.ui.scene import UiScene

    pygame.init()
    canvas = pygame.Surface((1280, 720))
    for make in screens_without_arguments():
        scene = make()
        assert isinstance(scene, UiScene), make.__name__
        tabs = range(len(scene.tabs)) if scene.tabs else [None]
        for tab in tabs:
            if tab is not None:
                scene.switch_tab(tab)
            scene.update(1 / 30, (0, 0))
            scene.draw(canvas)
            form = scene.form
            wanted = {i for i, w in enumerate(form.widgets) if w.focusable and w.enabled}
            seen, todo = {form.focus}, [form.focus]
            while todo:  # every control is reachable from the first by arrow keys
                start = todo.pop()
                for direction in ("up", "down", "left", "right"):
                    form.focus = start
                    form.move(direction)
                    if form.focus not in seen:
                        seen.add(form.focus)
                        todo.append(form.focus)
            assert wanted <= seen, (make.__name__, tab, wanted - seen)
            for index in sorted(wanted):  # the mouse finds every visible control
                widget = form.widgets[index]
                form.focus = index
                scene.draw(canvas)
                if form.visible(widget):
                    form.focus = -1
                    form.hover(widget.rect.center)
                    assert form.focus == index, (make.__name__, widget.key)
        listener = getattr(scene, "listener", None)
        if listener is not None:
            listener.close()


def test_battle_setup_builds_the_same_team_configs_as_before() -> None:
    from src.core.match import TeamConfig
    from src.core.teams import Handicap
    from src.scenes.menu import BattleSetupScene, SetupState, Slot

    BattleSetupScene.state = SetupState(team_count=3)
    setup = BattleSetupScene()
    teams = setup.teams
    setup.state.slots[:3] = [
        Slot(teams[0].id, "mensch", 125, 75, False),
        Slot(teams[1].id, "schwer", 50, 100, True),
        Slot(teams[2].id, "anfaenger", 100, 150, False),
    ]
    expected = []
    for slot, team in zip(setup.state.slots[:3], teams[:3], strict=True):
        is_ai = slot.control != "mensch"
        extra = {team.superweapon: 1} if slot.bonus and team.superweapon else {}
        expected.append(
            TeamConfig(
                team.name,
                team.color,
                is_ai,
                difficulty=slot.control if is_ai else team.difficulty,
                personality=team.personality,
                handicap=Handicap(slot.hp, slot.time, extra),
                profile=team,
            )
        )
    assert [setup.config(i) for i in range(3)] == expected


def test_battle_setup_adds_and_removes_teams_with_cards_and_dialog() -> None:
    from src.scenes.menu import MAX_TEAMS, BattleSetupScene, SetupState

    pygame.init()
    canvas = pygame.Surface((1280, 720))
    BattleSetupScene.state = SetupState()
    setup = BattleSetupScene()
    setup.draw(canvas)
    while setup.state.team_count < MAX_TEAMS:
        assert setup.form.focus_key("add")
        setup.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0))
    assert not setup.form.focus_key("add")  # full: no "+ Team" card
    ids = [setup.state.slots[i].team_id for i in range(MAX_TEAMS)]
    assert len(set(ids)) == MAX_TEAMS  # every team only once
    setup.draw(canvas)
    card = next(w for w in setup.form.widgets if w.key == "team1")
    setup.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=card.rect.center, button=1))
    assert setup.dialog is not None
    setup.draw(canvas)
    assert setup.dialog.focus_key("remove")
    setup.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0))
    assert setup.dialog is None and setup.state.team_count == MAX_TEAMS - 1
    assert setup.state.slots[MAX_TEAMS - 1].team_id == ids[1]  # parked at the end


def test_main_menu_says_why_the_rust_kernel_is_not_used(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.core import native

    monkeypatch.setattr(native, "kernel", None)
    monkeypatch.setattr(native, "problem", "veraltet: uv run build-native")
    assert native.backend_detail() == "Python (Rust-Kern veraltet: uv run build-native)"
    monkeypatch.setattr(native, "problem", "")
    assert native.backend_detail() == "Python"


# ------------------------------------------------------------------ resolution (phase 21)
def test_canvas_follows_the_aspect_ratio_and_stays_720_high() -> None:
    from src import display

    assert display.canvas_size((1920, 1080), "auto") == (1280, 720)
    assert display.canvas_size((3440, 1440), "auto") == (1720, 720)
    assert display.canvas_size((2560, 1080), "21:9") == (1706, 720)
    assert display.canvas_size((1280, 720), "32:9") == (2560, 720)
    assert display.canvas_size((800, 800), "auto") == (display.MIN_WIDTH, 720)  # never narrower
    assert display.parse_window("3440x1440") == (3440, 1440)
    assert display.parse_window("kaputt") == (1280, 720)


def test_changing_the_aspect_ratio_resizes_canvas_camera_and_hud() -> None:
    from src import display
    from src.main import Game
    from src.options import get_options

    game = Game(match_scene(seed=3))
    scene = game.scene
    game.step(1 / 30)
    assert game.canvas.get_size() == (1280, 720)
    options = get_options()
    options.aspect = "21:9"
    display.request_apply()
    game.step(1 / 30)
    assert game.canvas.get_size() == (1706, 720) and display.size() == (1706, 720)
    assert (scene.camera.screen_width, scene.camera.screen_height) == (1706, 720)
    assert scene.camera.view_width == round(1706 / scene.camera.zoom)  # more battlefield
    assert scene.hud.view_size == (1706, 720)
    for _ in range(5):
        game.step(1 / 30)
    options.aspect = "auto"
    display.request_apply()
    game.step(1 / 30)
    assert game.canvas.get_size() == (1280, 720)


def test_options_screen_offers_resolution_aspect_and_full_screen() -> None:
    from src import display
    from src.scenes.options_scene import OptionsScene

    pygame.init()
    scene = OptionsScene()
    scene.draw(pygame.Surface((1280, 720)))
    assert scene.form.focus_key("aspect") and scene.form.focus_key("window")
    assert scene.form.focus_key("fullscreen")
    display.dirty = False
    scene.form.focus_key("aspect")
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0))
    assert scene.options.aspect == "16:9" and display.dirty
    display.dirty = False
    scene.options.aspect = "auto"


# ------------------------------------------------------------------ HUD (phase 21)
def test_hud_parts_never_overlap_at_any_size_and_format() -> None:
    from src.core.match import TeamConfig
    from src.core.scheme import GameScheme
    from src.maps import RANDOM_MAP
    from src.render.hud import Hud
    from src.scenes.match_scene import MatchScene

    pygame.init()
    scheme = GameScheme()
    scheme.worms.count = 8
    scheme.turn.handover_time = 0.0
    configs = [TeamConfig(f"Team {i}", (200, 60 + i * 40, 60), True) for i in range(4)]
    scene = MatchScene(configs, RANDOM_MAP, scheme, 5)
    for width in (960, 1280, 1706, 2560):
        for scale in (1.0, 1.25, 1.5):
            hud = Hud(scene.match, (width, 720), scale)
            canvas = pygame.Surface((width, 720))
            hud.draw(canvas, False)
            rects = hud.layout()
            names = list(rects)
            for i, a in enumerate(names):
                assert canvas.get_rect().contains(rects[a]), (width, scale, a)
                for b in names[i + 1 :]:
                    assert not rects[a].colliderect(rects[b]), (width, scale, a, b)


def test_turn_ring_teams_by_health_and_help_only_at_the_start() -> None:
    scene = human_match()
    canvas = pygame.Surface((1280, 720))
    scene.draw(canvas)
    assert scene.show_help  # first turns
    scene.match.turn_number = 3
    assert not scene.show_help
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_h, mod=0))
    assert scene.show_help
    first, second = scene.match.teams
    first.worms[0].hp = 10
    scene.draw(canvas)  # the weaker team is listed second; drawing works at every phase
    assert max(scene.match.teams, key=lambda t: t.total_hp) is second


# ------------------------------------------------------------------ end of the match (phase 21)
def finished_match():  # type: ignore[no-untyped-def]
    from src.core.events import Damage, WeaponFired

    scene = match_scene(seed=17)
    match = scene.match
    red, blue = match.teams
    shooter, victim = red.worms[0], blue.worms[0]
    bus = match.world.bus
    bus.emit(WeaponFired(shooter, "bazooka"))
    bus.emit(Damage(victim, 40, victim.x, victim.y, "bazooka", shooter))
    bus.emit(Damage(red.worms[1], 7, 0, 0, "grenade", shooter))  # own goal
    for worm in blue.worms:
        worm.hp, worm.alive = 0, False
    match.skip_turn()
    for _ in range(900):
        scene.update(1 / 30, (0, 0))
        if match.phase.value == "game_over":
            break
    assert match.phase.value == "game_over"
    return scene


def test_result_cards_show_the_match_statistics() -> None:
    from src.scenes.result_scene import ResultScene, team_lines

    pygame.init()
    scene = finished_match()
    stats = scene.match.stats
    red = stats.team(0)
    lines = team_lines(scene, 0)
    assert lines[0] == f"Schaden verteilt {red.damage_dealt}  ·  erhalten {red.damage_taken}"
    assert red.damage_dealt >= 40 and red.friendly_fire >= 7
    assert lines[2] == "Beste Waffe: Bazooka"
    assert any(line.startswith("Eigentore: ") for line in lines)
    team, name, damage = stats.worm_of_the_match()
    assert team == 0 and damage >= 40 and name == scene.match.teams[0].worms[0].name
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0))
    result = scene.next_scene
    assert isinstance(result, ResultScene)
    canvas = pygame.Surface((1280, 720))
    result.update(1 / 30, (0, 0))
    result.draw(canvas)
    assert result.form.focused.key == "rematch"
    result.form.focus_key("menu")
    result.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0))
    assert type(result.next_scene).__name__ == "MainMenuScene"


def test_rematch_keeps_teams_and_rules_with_a_new_seed_quickly() -> None:
    import time

    from src.scenes.match_scene import MatchScene
    from src.scenes.result_scene import ResultScene

    pygame.init()
    scene = finished_match()
    result = ResultScene(scene)
    result.ensure_built()
    start = time.perf_counter()
    result.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0))
    elapsed = time.perf_counter() - start
    again = result.next_scene
    assert isinstance(again, MatchScene) and elapsed < 1.0
    assert [t.name for t in again.match.teams] == [t.name for t in scene.match.teams]
    assert [t.color for t in again.match.teams] == [t.color for t in scene.match.teams]
    assert again.match.scheme.worms.count == scene.match.scheme.worms.count
    assert again.seed != scene.seed and again.match.phase.value != "game_over"


def test_daily_and_mission_scenes_offer_no_rematch() -> None:
    from src.scenes.daily_scene import DailyMatchScene
    from src.scenes.mission_scenes import MissionMatchScene

    assert DailyMatchScene.rematch_available is False
    assert MissionMatchScene.results_screen is False
