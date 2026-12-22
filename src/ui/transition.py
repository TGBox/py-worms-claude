"""Transitions between screens (plan 3, 16.6): the old picture fades into the new one.

Before a match the screen briefly goes dark instead. With effects off there is no transition.
"""

import pygame

from src.ui.theme import THEME

DURATION = THEME.anim * 1.5


class Transition:
    def __init__(self, snapshot: pygame.Surface, kind: str = "fade", duration: float = DURATION):
        self.snapshot = snapshot
        self.kind = kind  # "fade" or "black"
        self.duration = duration
        self.time = 0.0
        self._black = pygame.Surface(snapshot.get_size())

    @property
    def done(self) -> bool:
        return self.time >= self.duration

    def update(self, dt: float) -> None:
        self.time = min(self.duration, self.time + dt)

    def draw(self, canvas: pygame.Surface) -> None:
        t = self.time / self.duration if self.duration > 0 else 1.0
        if self.kind == "black":
            if t < 0.5:  # first half: the old picture darkens
                canvas.blit(self.snapshot, (0, 0))
                self._black.set_alpha(round(255 * t * 2))
            else:  # second half: the new picture appears out of the dark
                self._black.set_alpha(round(255 * (1 - t) * 2))
            canvas.blit(self._black, (0, 0))
            return
        self.snapshot.set_alpha(round(255 * (1 - t) ** 2))
        canvas.blit(self.snapshot, (0, 0))


def begin(canvas: pygame.Surface, old: object, new: object, enabled: bool) -> Transition | None:
    """Start the transition from the picture of `old` (still on the canvas) to `new`."""
    if not enabled:
        return None
    kind = "black" if getattr(new, "dark_transition", False) else "fade"
    return Transition(canvas.copy(), kind)
