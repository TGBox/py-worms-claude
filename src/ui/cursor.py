"""The red reticle from the match as the focus cursor: it glides to the focused element."""

import pygame

from src.render.title import draw_reticle


class GlideCursor:
    def __init__(self, calm: bool = False) -> None:
        self.pos: tuple[float, float] | None = None
        self.target: tuple[float, float] | None = None
        self.calm = calm  # effects off: jump instead of gliding

    def aim(self, target: tuple[float, float] | None) -> None:
        self.target = target
        if self.pos is None or self.calm:
            self.pos = target

    def update(self, dt: float) -> None:
        if self.target is None or self.pos is None:
            self.pos = self.target
            return
        k = min(1.0, dt * 16)
        self.pos = (
            self.pos[0] + (self.target[0] - self.pos[0]) * k,
            self.pos[1] + (self.target[1] - self.pos[1]) * k,
        )

    def draw(self, canvas: pygame.Surface) -> None:
        if self.pos is not None:
            draw_reticle(canvas, self.pos)
