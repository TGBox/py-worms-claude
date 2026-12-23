"""Smooth-follow camera with zoom (pure math, no pygame; plan 3, B.1).

Coordinates come in three kinds:

- **world**: simulation pixels.
- **layer**: the world layer the renderer draws into. It is `screen / zoom` big, so at zoom 1 it
  is the screen itself. `to_screen()` returns layer coordinates (the name predates the zoom).
- **canvas**: the final picture (screen pixels). Sharp overlays (names, crosshair, HUD) and
  mouse positions use canvas coordinates: `to_canvas()`, `to_world()`.
"""

import math

SKY_MARGIN = 300  # how far the camera may look above the top of the world
MAX_ZOOM = 2.5
ZOOM_STEP = 1.25  # one wheel notch / key press


class Camera:
    def __init__(self, view_width: int, view_height: int, world_width: int, world_height: int):
        self.screen_width = view_width
        self.screen_height = view_height
        self.world_width = world_width
        self.world_height = world_height
        self.x = 0.0
        self.y = 0.0
        self.zoom = 1.0
        self.target_zoom = 1.0
        self.zoom_anchor: tuple[float, float] | None = None  # canvas point that stays put
        self.view_width = view_width  # world pixels visible (= layer size)
        self.view_height = view_height

    # ------------------------------------------------------------------ zoom
    @property
    def min_zoom(self) -> float:
        """Small enough to show the whole map (overview)."""
        return min(1.0, self.screen_width / self.world_width)

    @property
    def layer_size(self) -> tuple[int, int]:
        return (self.view_width, self.view_height)

    @property
    def scale(self) -> float:
        """Canvas pixels per layer pixel."""
        return self.screen_width / self.view_width

    def clamp_zoom(self, zoom: float) -> float:
        return min(MAX_ZOOM, max(self.min_zoom, zoom))

    def set_zoom(self, zoom: float, anchor: tuple[float, float] | None = None) -> None:
        """Zoom at once, keeping the world point under `anchor` (canvas, default centre)."""
        zoom = self.clamp_zoom(zoom)
        ax, ay = anchor if anchor is not None else (self.screen_width / 2, self.screen_height / 2)
        wx, wy = self.to_world(ax, ay)
        self.zoom = zoom
        self.view_width = max(1, round(self.screen_width / zoom))
        self.view_height = max(1, round(self.screen_height / zoom))
        self.x = wx - ax / self.scale
        self.y = wy - ay / self.scale
        self._clamp()

    def resize(self, width: int, height: int) -> None:
        """A new canvas size: keep zoom and centre."""
        cx, cy = self.x + self.view_width / 2, self.y + self.view_height / 2
        self.screen_width, self.screen_height = width, height
        self.zoom = self.clamp_zoom(self.zoom)
        self.target_zoom = self.clamp_zoom(self.target_zoom)
        self.view_width = max(1, round(width / self.zoom))
        self.view_height = max(1, round(height / self.zoom))
        self.center_on(cx, cy)

    def zoom_to(self, zoom: float, anchor: tuple[float, float] | None = None) -> None:
        """Glide to a zoom level (see `step_zoom`)."""
        self.target_zoom = self.clamp_zoom(zoom)
        self.zoom_anchor = anchor

    def step_zoom(self, dt: float, speed: float = 10.0) -> None:
        if abs(self.target_zoom - self.zoom) < 0.002:
            if self.zoom != self.target_zoom:
                self.set_zoom(self.target_zoom, self.zoom_anchor)
            return
        blend = 1.0 - math.exp(-speed * dt)
        self.set_zoom(self.zoom + (self.target_zoom - self.zoom) * blend, self.zoom_anchor)

    # ------------------------------------------------------------------ movement
    def _clamp(self) -> None:
        max_x = max(0.0, self.world_width - self.view_width)
        max_y = max(0.0, self.world_height - self.view_height)
        if self.view_width >= self.world_width:  # overview: centre the map horizontally
            self.x = (self.world_width - self.view_width) / 2
        else:
            self.x = min(max(self.x, 0.0), max_x)
        self.y = min(max(self.y, -SKY_MARGIN), max_y)

    def center_on(self, x: float, y: float) -> None:
        self.x = x - self.view_width / 2
        self.y = y - self.view_height / 2
        self._clamp()

    def follow(self, x: float, y: float, dt: float, stiffness: float = 4.0) -> None:
        blend = 1.0 - math.exp(-stiffness * dt)
        self.x += (x - self.view_width / 2 - self.x) * blend
        self.y += (y - self.view_height / 2 - self.y) * blend
        self._clamp()

    def pan(self, dx: float, dy: float) -> None:
        """Move by canvas pixels (mouse drag)."""
        self.x += dx / self.scale
        self.y += dy / self.scale
        self._clamp()

    # ------------------------------------------------------------------ mapping
    def to_screen(self, x: float, y: float) -> tuple[int, int]:
        """World → layer pixels (where the renderer draws)."""
        return (round(x - self.x), round(y - self.y))

    def to_canvas(self, x: float, y: float) -> tuple[int, int]:
        """World → canvas pixels (sharp overlays)."""
        scale = self.scale
        return (round((x - self.x) * scale), round((y - self.y) * scale))

    def visible(self, x: float, y: float, margin: float = 0.0) -> bool:
        """Is the world point inside the view (grown by `margin` px)? Used to skip drawing."""
        return (
            self.x - margin <= x <= self.x + self.view_width + margin
            and self.y - margin <= y <= self.y + self.view_height + margin
        )

    def to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Canvas pixels (mouse) → world."""
        scale = self.scale
        return (sx / scale + self.x, sy / scale + self.y)
