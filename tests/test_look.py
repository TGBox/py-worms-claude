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
