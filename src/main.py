"""Entry point: window management, letterboxed rendering and the scene loop."""

import sys

import pygame

from src import display
from src.controls import Action, get_controls
from src.gamepad import GamepadMapper
from src.scenes.base import Scene
from src.settings import COLOR_BACKGROUND, FPS, TITLE
from src.ui.transition import Transition

MOUSE_EVENTS = (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION)


def letterbox(window_size: tuple[int, int], canvas_size: tuple[int, int]) -> pygame.Rect:
    """Largest rect with the canvas aspect ratio, centred in the window."""
    window_w, window_h = window_size
    canvas_w, canvas_h = canvas_size
    scale = min(window_w / canvas_w, window_h / canvas_h)
    width, height = max(1, round(canvas_w * scale)), max(1, round(canvas_h * scale))
    return pygame.Rect((window_w - width) // 2, (window_h - height) // 2, width, height)


def fit_window(wanted: tuple[int, int]) -> tuple[int, int]:
    """The wished window size, but never larger than the desktop (minus a frame)."""
    try:
        if pygame.display.get_driver() == "dummy":  # headless (tests, gallery): no desktop
            return wanted
        desktops = pygame.display.get_desktop_sizes()
    except (pygame.error, AttributeError):
        desktops = []
    if not desktops:
        return wanted
    desk_w, desk_h = desktops[0]
    scale = min(1.0, (desk_w - 40) / wanted[0], (desk_h - 80) / wanted[1])
    if scale >= 1.0:
        return wanted
    return (max(640, round(wanted[0] * scale)), max(360, round(wanted[1] * scale)))


class Game:
    def __init__(self, scene: Scene | None = None) -> None:
        pygame.init()
        pygame.display.set_caption(TITLE)
        from src.options import get_options

        options = get_options()
        self.window_size = fit_window(display.parse_window(options.window))
        self.is_fullscreen = False
        self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        size = display.canvas_size(self.screen.get_size(), options.aspect)
        display.set_size(size)
        display.dirty = False
        self.canvas = pygame.Surface(size).convert()
        if options.fullscreen:
            self.toggle_fullscreen(save=False)
        self.clock = pygame.time.Clock()
        self.running = True
        self.gamepad = GamepadMapper()
        if scene is None:
            from src.scenes.menu import MainMenuScene

            scene = MainMenuScene()
        self.scene = scene
        self.transition: Transition | None = None

    def toggle_fullscreen(self, save: bool = True) -> None:
        self.is_fullscreen = not self.is_fullscreen
        try:
            if self.is_fullscreen:
                self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            else:
                self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        except pygame.error:  # no full screen here (headless): stay in the window
            self.is_fullscreen = False
        if save:
            from src.options import get_options, save_options

            options = get_options()
            options.fullscreen = self.is_fullscreen
            save_options(options)
        self.fit_canvas()

    def apply_display(self) -> None:
        """Window size, full screen and aspect ratio from the options (options screen)."""
        from src.options import get_options

        display.dirty = False
        options = get_options()
        if options.fullscreen != self.is_fullscreen:
            self.toggle_fullscreen(save=False)
        if not self.is_fullscreen:
            wanted = fit_window(display.parse_window(options.window))
            if wanted != self.window_size or self.screen.get_size() != wanted:
                self.window_size = wanted
                self.screen = pygame.display.set_mode(wanted, pygame.RESIZABLE)
        self.fit_canvas()

    def fit_canvas(self) -> None:
        """Give the canvas the width of the chosen aspect ratio; tell the scene."""
        from src.options import get_options

        size = display.canvas_size(self.screen.get_size(), get_options().aspect)
        if size == self.canvas.get_size():
            return
        display.set_size(size)
        self.canvas = pygame.Surface(size).convert()
        self.transition = None
        self.scene.resize(size)

    def to_canvas(self, pos: tuple[int, int]) -> tuple[int, int]:
        rect = letterbox(self.screen.get_size(), self.canvas.get_size())
        x = (pos[0] - rect.x) * self.canvas.get_width() / rect.width
        y = (pos[1] - rect.y) * self.canvas.get_height() / rect.height
        return (int(x), int(y))

    def handle_events(self) -> None:
        events = []
        for event in pygame.event.get():
            events.extend(self.gamepad.translate(event) or [event])
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
                continue
            if event.type == pygame.KEYDOWN and get_controls().matches(
                Action.FULLSCREEN, event.key
            ):
                self.toggle_fullscreen()
                continue
            if event.type == pygame.VIDEORESIZE and not self.is_fullscreen:
                self.window_size = (max(320, event.w), max(180, event.h))
                self.fit_canvas()
            if event.type in MOUSE_EVENTS:
                attributes = dict(event.dict)
                attributes["pos"] = self.to_canvas(event.pos)
                if "rel" in attributes:
                    rect = letterbox(self.screen.get_size(), self.canvas.get_size())
                    factor = self.canvas.get_width() / rect.width
                    attributes["rel"] = (event.rel[0] * factor, event.rel[1] * factor)
                event = pygame.event.Event(event.type, attributes)
            self.scene.handle_event(event)

    def update(self, dt: float) -> None:
        if display.dirty:
            self.apply_display()
        if self.transition is not None:
            self.transition.update(dt)
            if self.transition.done:
                self.transition = None
        self.scene.update(dt, self.to_canvas(pygame.mouse.get_pos()))
        if self.scene.quit_requested:
            self.running = False
        elif self.scene.next_scene is not None:
            self.switch(self.scene.next_scene)

    def switch(self, scene: Scene) -> None:
        """Change the scene with a transition from the last picture (plan 3, 16.6)."""
        from src.options import get_options
        from src.ui import backdrop, transition

        old = self.scene
        picture = getattr(old, "backdrop_picture", None)
        if picture is not None:  # the main menu's battle behind the sub menus
            shot = picture(self.canvas.get_size())
            if shot is not None:
                backdrop.capture(shot)
        self.scene = scene
        enabled = get_options().effect_factor > 0
        self.transition = transition.begin(self.canvas, old, scene, enabled)

    def draw(self) -> None:
        self.scene.draw(self.canvas)
        if self.transition is not None:
            self.transition.draw(self.canvas)
        self.screen.fill(COLOR_BACKGROUND)
        rect = letterbox(self.screen.get_size(), self.canvas.get_size())
        if rect.size == self.canvas.get_size():
            self.screen.blit(self.canvas, rect)
        else:
            self.screen.blit(pygame.transform.smoothscale(self.canvas, rect.size), rect)
        pygame.display.flip()

    def step(self, dt: float) -> None:
        """One frame of the game loop (also used by the headless smoke test)."""
        self.handle_events()
        self.update(dt)
        self.draw()

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self.step(dt)
        pygame.quit()
        sys.exit(0)


def _report(message: str) -> None:
    """Print to stderr if there is one: windowed PyInstaller builds have no console streams."""
    if sys.stderr is not None:
        print(message, file=sys.stderr)


def run_smoke(seconds: float) -> int:
    """Start-up check for builds (plan 2, phase 11.3): menu, then an AI match, no input.

    Returns the process exit code: 0 = fine, 1 = exception, 3 = Rust kernel required but missing
    (environment variable PY_WORMS_REQUIRE_NATIVE=1, used by the exe check in CI).
    """
    import os
    import traceback

    from src.core import native

    try:
        if os.environ.get("PY_WORMS_REQUIRE_NATIVE") == "1" and not native.available():
            _report("Smoke-Test: Rust-Kernel fehlt")
            return 3
        game = Game()
        dt = 1 / FPS
        for _ in range(FPS):  # one second of main menu (spectator match, fonts, icons)
            game.step(dt)
        from src.core.match import TeamConfig
        from src.core.scheme import load_scheme_by_name
        from src.maps import RANDOM_MAP
        from src.scenes.match_scene import MatchScene
        from src.settings import TEAM_COLORS, TEAM_NAMES

        scheme = load_scheme_by_name("Standard").copy()
        scheme.worms.count = 2
        configs = [TeamConfig(TEAM_NAMES[i], TEAM_COLORS[i], is_ai=True) for i in range(2)]
        game.scene = MatchScene(configs, RANDOM_MAP, scheme, seed=7)
        for _ in range(int(seconds * FPS)):
            game.step(dt)
        _report(f"Smoke-Test bestanden ({seconds:g} s, Physik {native.backend_name()})")
        return 0
    except Exception:  # noqa: BLE001 - every failure must end in a non-zero exit code
        _report(traceback.format_exc())
        return 1
    finally:
        pygame.quit()


def main() -> None:
    args = sys.argv[1:]
    if args[:1] == ["--smoke"]:
        seconds = float(args[1]) if len(args) > 1 else 10.0
        sys.exit(run_smoke(seconds))
    from src.core import mods

    mods.activate_saved()  # weapons of the mods chosen in the workshop (plan 2, phase 14)
    Game().run()


if __name__ == "__main__":
    main()
