"""Minimal scene interface used by the application loop."""

import pygame


class Scene:
    def __init__(self) -> None:
        self.next_scene: Scene | None = None
        self.quit_requested = False

    def handle_event(self, event: pygame.event.Event) -> None:
        """Mouse positions in events are already converted to canvas coordinates."""

    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        pass

    def draw(self, canvas: pygame.Surface) -> None:
        pass

    def resize(self, size: tuple[int, int]) -> None:
        """The canvas got a new size (resolution or aspect ratio changed, plan 3 phase 21)."""
