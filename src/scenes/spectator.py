"""Spectator mode (Phase 10.7): an AI-vs-AI match running behind the main menu.

Random map, reduced effects, no HUD and no sound; a finished match is replaced by a new one.
"""

import random

import pygame

from src import display
from src.core.ai import AIController
from src.core.constants import SIM_DT
from src.core.match import Match, Phase, TeamConfig
from src.core.scheme import load_scheme_by_name
from src.maps import RANDOM_MAP, load_map
from src.render.camera import Camera
from src.render.effects import Effects
from src.render.terrain_view import TerrainView
from src.render.themes import theme
from src.render.world_renderer import WorldRenderer
from src.settings import TEAM_COLORS, TEAM_NAMES

THEMES = ("erde", "eis", "mond", "lava", "suess")
MAX_MATCH_SECONDS = 240.0  # a match that drags on is replaced as well


class SpectatorMatch:
    def __init__(self, seed: int | None = None, focus_shift: float = 0.0) -> None:
        self.rng = random.Random(seed)
        self.focus_shift = focus_shift
        self.matches = 0
        self.ticks = 0
        self._accumulator = 0.0
        self._new_match()

    def _new_match(self) -> None:
        seed = self.rng.randrange(1_000_000)
        scheme = load_scheme_by_name("Standard").copy()
        scheme.terrain.theme = self.rng.choice(THEMES)
        scheme.turn.turn_time = 20
        scheme.turn.handover_time = 0
        scheme.worms.count = 3
        loaded = load_map(RANDOM_MAP, seed, scheme.terrain.water_level, scheme.terrain)
        level = self.rng.choice(("mittel", "schwer"))
        configs = [
            TeamConfig(TEAM_NAMES[i], TEAM_COLORS[i], is_ai=True, difficulty=level)
            for i in range(2)
        ]
        self.match = Match.create(configs, loaded.terrain, seed, scheme)
        terrain = self.match.world.terrain
        view = TerrainView(terrain, None, seed, theme(scheme.terrain.theme))
        self.renderer = WorldRenderer(self.match, view, display.size())
        self.camera = Camera(*display.size(), terrain.width, terrain.height)
        self.camera.center_on(self.match.active_worm.x, self.match.active_worm.y)
        self.effects = Effects(seed, 0.4)  # "reduziert"
        self.ai = AIController(self.match)
        self.started = 0
        self.matches += 1

    def step(self) -> None:
        match = self.match
        self.ai.update(SIM_DT)
        match.update(SIM_DT)
        self.ticks += 1
        self.started += 1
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
        # the menu covers the left side: keep the action right of the centre
        self.camera.follow(target.x - self.focus_shift, target.y, SIM_DT, stiffness=2.5)
        if match.phase == Phase.GAME_OVER or self.started * SIM_DT > MAX_MATCH_SECONDS:
            self._new_match()

    def update(self, dt: float) -> None:
        self._accumulator = min(self._accumulator + dt, SIM_DT * 4)
        while self._accumulator >= SIM_DT:
            self._accumulator -= SIM_DT
            self.step()

    def draw(self, canvas: pygame.Surface, dim: bool = True) -> None:
        if canvas.get_size() != (self.camera.screen_width, self.camera.screen_height):
            self.camera.resize(*canvas.get_size())
        self.renderer.draw(canvas, self.camera, self.effects, SIM_DT)
        if dim:
            shade = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
            shade.fill((10, 12, 20, 150))  # keep text on top readable
            canvas.blit(shade, (0, 0))
