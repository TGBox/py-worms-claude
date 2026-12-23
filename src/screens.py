"""`uv run screens`: a gallery of fixed scenes rendered without a window (plan 3, 16.1).

Every phase of plan 3 changes how the game looks. The gallery shows the same moments before and
after a change: menus, aiming, charging, a flight, an explosion, the weapon menu, pause and game
over. The pictures go to `build/screens/<label>/` and are not checked in.
"""

import argparse
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

DT = 1 / 30
SEED = 4242


def _match(worms: int = 3, seed: int = SEED, teams: int = 2):  # type: ignore[no-untyped-def]
    from src.core.match import TeamConfig
    from src.core.scheme import GameScheme
    from src.maps import RANDOM_MAP
    from src.scenes.match_scene import MatchScene
    from src.settings import TEAM_COLORS, TEAM_NAMES

    scheme = GameScheme()
    scheme.worms.count = worms
    scheme.turn.handover_time = 0.0
    scheme.crates.chance = 0.0
    configs = [TeamConfig(TEAM_NAMES[i], TEAM_COLORS[i], is_ai=i > 0) for i in range(teams)]
    scene = MatchScene(configs, RANDOM_MAP, scheme, seed)
    run(scene, 60)
    return scene


def run(scene, frames: int) -> None:  # type: ignore[no-untyped-def]
    import pygame

    from src import display

    # Matches are drawn every frame as in the game: the animations (drawing the weapon,
    # squash, effects) advance while drawing.
    canvas = pygame.Surface(display.size()) if hasattr(scene, "renderer") else None
    for _ in range(frames):
        scene.update(DT, (0, 0))
        if canvas is not None:
            scene.draw(canvas)


def _aimed(charge_frames: int = 0, flight_frames: int = 0):  # type: ignore[no-untyped-def]
    scene = _match()
    match = scene.match
    match.select_weapon_key("bazooka")
    for _ in range(18):
        match.aim(0.04)
    run(scene, 10)
    if charge_frames:
        match.start_charge()
        run(scene, charge_frames)
    if flight_frames:
        match.release_charge()
        run(scene, flight_frames)
    return scene


def _explosion(radius: float = 50, frames: int = 4):  # type: ignore[no-untyped-def]
    scene = _match()
    match = scene.match
    enemy = next(w for w in match.world.worms if w.team_index == 1)
    scene.camera.center_on(enemy.x, enemy.y)
    scene.free_camera = 5.0
    match.world.explode(enemy.x - 20, enemy.y + 6, radius, round(radius), source="bazooka")
    run(scene, frames)
    return scene


def _hail():  # type: ignore[no-untyped-def]
    """Five air strike explosions in a row, a few frames apart (plan 3, phase 19)."""
    scene = _match()
    world = scene.match.world
    enemy = next(w for w in world.worms if w.team_index == 1)
    scene.camera.center_on(enemy.x, enemy.y)
    scene.free_camera = 5.0
    for i in range(5):
        x = enemy.x - 120 + 60 * i
        y = next((y for y in range(world.terrain.height) if world.terrain.is_solid(x, y)), 0)
        world.explode(x, y, 30, 30, source="airstrike")
        run(scene, 3)
    return scene


def _weapon_menu():  # type: ignore[no-untyped-def]
    scene = _match(seed=99)
    scene.menu.toggle()
    run(scene, 8)  # fully glided in
    return scene


def _paused():  # type: ignore[no-untyped-def]
    scene = _match()
    scene.set_paused(True)
    return scene


def _game_over():  # type: ignore[no-untyped-def]
    scene = _match(worms=1)
    match = scene.match
    for worm in match.world.worms:
        if worm.team_index == 1:
            worm.hp = 0
            worm.alive = False
    match.skip_turn()
    for _ in range(600):
        scene.update(DT, (0, 0))
        if scene.match.phase.value == "game_over":
            break
    run(scene, 20)
    return scene


def _results():  # type: ignore[no-untyped-def]
    """An AI match played for a while, then decided: the result cards (plan 3, 21.3)."""
    from src.core.match import TeamConfig
    from src.core.scheme import GameScheme
    from src.maps import RANDOM_MAP
    from src.scenes.match_scene import MatchScene
    from src.scenes.result_scene import ResultScene
    from src.settings import TEAM_COLORS, TEAM_NAMES

    scheme = GameScheme()
    scheme.worms.count = 3
    scheme.turn.handover_time = 0.0
    scheme.crates.chance = 0.0
    configs = [TeamConfig(TEAM_NAMES[i], TEAM_COLORS[i], is_ai=True) for i in range(3)]
    scene = MatchScene(configs, RANDOM_MAP, scheme, SEED)
    for _ in range(2400):
        scene.update(DT, (0, 0))
        if scene.match.phase.value == "game_over":
            break
    for worm in scene.match.world.worms:
        if worm.team_index != 0:
            worm.hp, worm.alive = 0, False
    scene.match.skip_turn()
    for _ in range(600):
        scene.update(DT, (0, 0))
        if scene.match.phase.value == "game_over":
            break
    result = ResultScene(scene)
    run(result, 3)
    return result


def _main_menu():  # type: ignore[no-untyped-def]
    from src.scenes.menu import MainMenuScene

    scene = MainMenuScene()
    run(scene, 45)
    return scene


class _HeldWeapons:
    """Every weapon in a worm's hand, at twice the size (plan 3, 18.4)."""

    def __init__(self) -> None:
        import math

        from src.core.weapons import all_weapons

        self.scene = _match(worms=1)
        self.weapons = [w.key for w in all_weapons()]
        self.angle = math.radians(30)

    def draw(self, canvas) -> None:  # type: ignore[no-untyped-def]
        import pygame

        from src.render import fonts
        from src.ui.theme import CHALK

        animator = self.scene.renderer.animator
        worm = self.scene.match.active_worm
        anim = animator.anim(worm)
        worm.aim, worm.facing = self.angle, 1
        width, height = canvas.get_size()
        small = pygame.Surface((width // 2, height // 2))
        small.fill((52, 70, 96))
        columns = 9
        cell_w, cell_h = small.get_width() // columns, 58

        class Spot:  # a camera that puts the worm in the middle of a cell
            def __init__(self, x: float, y: float) -> None:
                self.point = (x, y)

            def to_screen(self, wx: float, wy: float) -> tuple[float, float]:
                return self.point

        for index, key in enumerate(self.weapons):
            cx = (index % columns) * cell_w + cell_w // 2
            cy = (index // columns) * cell_h + 26
            anim.weapon, anim.draw, anim.weapon_angle = key, 1.0, self.angle
            anim.pose, anim.blend = "aim", 1.0
            animator.draw(small, Spot(cx - 4, cy), worm)  # type: ignore[arg-type]
            label = fonts.text(key, 9, CHALK)
            small.blit(label, label.get_rect(midtop=(cx, cy + 14)))
        pygame.transform.scale(small, (width, height), canvas)


def _simple(factory: Callable[[], object], frames: int = 3) -> Callable[[], object]:
    def make():  # type: ignore[no-untyped-def]
        scene = factory()
        run(scene, frames)
        return scene

    return make


def _team_dialog():  # type: ignore[no-untyped-def]
    from src.scenes.menu import BattleSetupScene

    scene = BattleSetupScene()
    run(scene, 2)
    scene.open_team(1)
    return scene


def _weapon_table():  # type: ignore[no-untyped-def]
    from src.scenes.scheme_editor import SchemeEditorScene

    scene = SchemeEditorScene()
    scene.switch_tab(scene.tabs.index("Waffen"))
    run(scene, 2)
    return scene


def scenes() -> dict[str, Callable[[], object]]:
    from src.scenes.keybind_scene import KeyBindScene
    from src.scenes.lan_scene import LanMenuScene
    from src.scenes.menu import BattleSetupScene
    from src.scenes.mission_scenes import CampaignScene, TutorialMenuScene
    from src.scenes.mods_scene import ModsScene
    from src.scenes.options_scene import OptionsScene
    from src.scenes.scheme_editor import SchemeEditorScene
    from src.scenes.team_editor import TeamsScene

    return {
        "01_hauptmenue": _main_menu,
        "02_battle_einrichten": _simple(BattleSetupScene),
        "02b_team_dialog": _team_dialog,
        "03_optionen": _simple(OptionsScene),
        "04_teams": _simple(TeamsScene),
        "05_schema_editor": _simple(SchemeEditorScene),
        "05b_waffentabelle": _weapon_table,
        "06_lan": _simple(LanMenuScene),
        "07_mods": _simple(ModsScene),
        "08_kampagne": _simple(CampaignScene),
        "09_tastenbelegung": _simple(KeyBindScene),
        "09b_tutorial": _simple(TutorialMenuScene),
        "10_zielen": _aimed,
        "11_laden": lambda: _aimed(charge_frames=14),
        "12_flug": lambda: _aimed(charge_frames=14, flight_frames=22),
        "13_explosion": _explosion,
        "13b_explosion_klein": lambda: _explosion(18, 3),
        "13c_explosion_gross": lambda: _explosion(100, 5),
        "13d_luftschlag": _hail,
        "13e_rauch": lambda: _explosion(50, 30),
        "14_waffenmenue": _weapon_menu,
        "15_pause": _paused,
        "16_spielende": _game_over,
        "16b_ergebnis": _results,
        "17_waffen_in_der_hand": _HeldWeapons,
    }


def render(names: list[str] | None, out: Path, aspect: str = "16:9") -> list[Path]:
    import pygame

    from src.core import persistence

    if not os.environ.get(persistence.DATA_DIR_ENV):  # never touch the player's own data
        os.environ[persistence.DATA_DIR_ENV] = tempfile.mkdtemp(prefix="py-worms-screens-")
    from src import display, options

    options.reset_cache()
    size = display.canvas_size((1280, 720), aspect)  # 21:9 etc.: the wide-screen gallery
    display.set_size(size)
    pygame.init()
    pygame.display.set_mode(size)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, factory in scenes().items():
        if names and not any(part in name for part in names):
            continue
        scene = factory()
        canvas = pygame.Surface(size)
        scene.draw(canvas)  # type: ignore[attr-defined]
        listener = getattr(scene, "listener", None)
        if listener is not None:
            listener.close()
        picture = getattr(scene, "backdrop_picture", None)
        if picture is not None:  # as in the game: the menus show the main menu's battle
            from src.ui import backdrop

            shot = picture(canvas.get_size())
            if shot is not None:
                backdrop.capture(shot)
        path = out / f"{name}.png"
        pygame.image.save(canvas, str(path))
        written.append(path)
    return written


def contact_sheet(paths: list[Path], out: Path, columns: int = 4, scale: float = 0.3) -> Path:
    """All pictures on one page with their names (quick review of a whole phase)."""
    import pygame

    from src.render import fonts

    images = [pygame.image.load(str(p)) for p in paths]
    width = int(images[0].get_width() * scale)
    height = int(images[0].get_height() * scale)
    rows = (len(images) + columns - 1) // columns
    sheet = pygame.Surface((columns * (width + 8) + 8, rows * (height + 30) + 8))
    sheet.fill((24, 26, 32))
    for index, (path, image) in enumerate(zip(paths, images, strict=True)):
        x = 8 + (index % columns) * (width + 8)
        y = 8 + (index // columns) * (height + 30)
        sheet.blit(pygame.transform.smoothscale(image, (width, height)), (x, y + 22))
        sheet.blit(fonts.text(path.stem, 16, (220, 224, 232)), (x, y))
    pygame.image.save(sheet, str(out))
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Bildergalerie fester Spielszenen erzeugen")
    parser.add_argument("--label", default="aktuell", help="Unterordner, z. B. vorher/nachher")
    parser.add_argument("--out", default="build/screens")
    parser.add_argument("--sheet", action="store_true", help="zusätzlich eine Übersichtsseite")
    parser.add_argument("--format", default="16:9", help="Bildformat: 16:9, 16:10, 21:9, 32:9")
    parser.add_argument("names", nargs="*", help="nur Szenen, deren Name das enthält")
    args = parser.parse_args(argv)
    written = render(args.names, Path(args.out) / args.label, args.format)
    for path in written:
        print(path)
    if args.sheet and written:
        print(contact_sheet(written, Path(args.out) / f"{args.label}_uebersicht.png"))
    print(f"{len(written)} Bilder in {Path(args.out) / args.label}")


if __name__ == "__main__":
    sys.exit(main())
