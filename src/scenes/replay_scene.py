"""Replay of the last round (Phase 10.2) from a snapshot plus the recorded commands."""

import copy

import pygame

from src import display
from src.core.constants import SIM_DT
from src.core.match import Match
from src.render import fonts
from src.render.camera import Camera
from src.render.effects import Effects
from src.render.terrain_view import TerrainView
from src.render.themes import theme
from src.render.world_renderer import WorldRenderer
from src.scenes.base import Scene
from src.settings import COLOR_TEXT


class RoundPlayer:
    """Steps a copy of a snapshot through the commands up to `end_tick` (headless or drawn)."""

    def __init__(
        self,
        snapshot: Match,
        commands: list,
        end_tick: int,
        seed: int = 0,
        steady: bool = False,  # type: ignore[type-arg]
    ) -> None:
        """`steady`: the camera only moves when the action leaves the middle (small GIFs)."""
        self.steady = steady
        self.match = copy.deepcopy(snapshot)
        self.match.log = []
        self.end_tick = end_tick
        self.by_tick: dict[int, list] = {}  # type: ignore[type-arg]
        for command in commands:
            if self.match.tick <= command.tick < end_tick:
                self.by_tick.setdefault(command.tick, []).append(command)
        terrain = self.match.world.terrain
        palette = theme(self.match.scheme.terrain.theme)
        self.view_size = display.size()
        self.renderer = WorldRenderer(
            self.match, TerrainView(terrain, None, seed, palette), self.view_size
        )
        self.camera = Camera(*self.view_size, terrain.width, terrain.height)
        self.camera.center_on(self.match.active_worm.x, self.match.active_worm.y)
        self.effects = Effects(seed, 1.0)

    @property
    def done(self) -> bool:
        return self.match.tick >= self.end_tick

    def step(self) -> None:
        match = self.match
        for command in self.by_tick.get(match.tick, ()):
            match.apply(command)
        match.update(SIM_DT)
        for event in match.world.bus.drain():
            self.effects.spawn(event)
            self.renderer.animator.on_event(event)
        self.effects.update(SIM_DT, match.world.terrain, match.world.water_level, match.world.wind)
        world = match.world
        target = (
            world.projectiles[0]
            if world.projectiles
            else (world.actors[0] if world.actors else match.active_worm)
        )
        if not self.steady:
            self.camera.follow(target.x, target.y, SIM_DT, stiffness=5.0)
            return
        camera = self.camera
        sx, sy = target.x - camera.x, target.y - camera.y
        margin_x, margin_y = camera.view_width * 0.3, camera.view_height * 0.3
        if not (
            margin_x < sx < camera.view_width - margin_x
            and margin_y < sy < camera.view_height - margin_y
        ):
            camera.center_on(target.x, target.y)  # jump instead of gliding

    def draw(self, canvas: pygame.Surface) -> None:
        self.renderer.draw(canvas, self.camera, self.effects, SIM_DT)


class ReplayScene(Scene):
    """Shows the last round again, then returns to the match (any key skips)."""

    def __init__(self, back: Scene, snapshot: Match, commands: list, end_tick: int) -> None:  # type: ignore[type-arg]
        super().__init__()
        self.back = back
        self.player = RoundPlayer(snapshot, commands, end_tick)
        self._accumulator = 0.0

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            self.next_scene = self.back

    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        self._accumulator = min(self._accumulator + dt, SIM_DT * 8)
        while self._accumulator >= SIM_DT and not self.player.done:
            self._accumulator -= SIM_DT
            self.player.step()
        if self.player.done:
            self.back.next_scene = None
            self.next_scene = self.back

    def resize(self, size: tuple[int, int]) -> None:
        self.player.camera.resize(*size)

    def draw(self, canvas: pygame.Surface) -> None:
        self.player.draw(canvas)
        label = fonts.outlined("Wiederholung (Taste: zurück)", 32, COLOR_TEXT)
        canvas.blit(label, label.get_rect(midtop=(canvas.get_width() // 2, 16)))
