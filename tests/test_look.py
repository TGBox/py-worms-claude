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
    assert scene.item_rects and all(rect.left < 100 for _, rect in scene.item_rects)
    _index, rect = scene.item_rects[1]
    scene.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=rect.center, rel=(0, 0)))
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
