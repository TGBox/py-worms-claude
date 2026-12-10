"""Map editor document (Phase 8): drawing tools, objects, undo/redo. No pygame.

Every change is one undo step: the cells of the changed box before and after (compressed),
plus the map's metadata (objects, start points, markers, theme, water level).
"""

import copy
import math
import zlib
from dataclasses import dataclass

from src.core.mapfile import ITEM_KINDS, MapData, MapItem, Marker, Spawn
from src.core.mapgen import generate_for_options
from src.core.terrain import Terrain

UNDO_LIMIT = 50
AIR, SOIL, HARD = 0, 1, 2


@dataclass
class _Step:
    box: tuple[int, int, int, int] | None  # x0, y0, x1, y1 of changed cells
    before: bytes  # zlib-compressed rows of the box
    after: bytes
    meta_before: dict
    meta_after: dict


class EditorDocument:
    def __init__(self, data: MapData) -> None:
        self.data = data
        self.undo_stack: list[_Step] = []
        self.redo_stack: list[_Step] = []
        self.dirty: list[tuple[int, int, int, int]] = []  # boxes the view must redraw
        self.full_redraw = False
        self._snapshot: bytes | None = None
        self._meta: dict | None = None
        self._box: list[int] | None = None
        self.next_marker = 1

    @property
    def terrain(self) -> Terrain:
        return self.data.terrain

    # ------------------------------------------------------------- undo frame
    def _meta_state(self) -> dict:
        d = self.data
        return copy.deepcopy(
            {
                "theme": d.theme,
                "water": d.water_level,
                "spawns": d.spawns,
                "items": d.items,
                "markers": d.markers,
            }
        )

    def _apply_meta(self, meta: dict) -> None:
        d = self.data
        d.theme, d.water_level = meta["theme"], meta["water"]
        d.spawns = copy.deepcopy(meta["spawns"])
        d.items = copy.deepcopy(meta["items"])
        d.markers = copy.deepcopy(meta["markers"])

    def begin(self) -> None:
        """Start an undo step (a brush stroke may span many calls until `commit`)."""
        if self._snapshot is None:
            self._snapshot = bytes(self.terrain.data)
            self._meta = self._meta_state()
            self._box = None

    def _touch(self, x0: float, y0: float, x1: float, y1: float) -> tuple[int, int, int, int]:
        t = self.terrain
        box = (
            max(0, int(x0)),
            max(0, int(y0)),
            min(t.width, int(x1) + 1),
            min(t.height, int(y1) + 1),
        )
        if self._box is None:
            self._box = list(box)
        else:
            b = self._box
            b[0], b[1], b[2], b[3] = (
                min(b[0], box[0]),
                min(b[1], box[1]),
                max(b[2], box[2]),
                max(b[3], box[3]),
            )
        self.dirty.append(box)
        return box

    def _rows(self, data: bytes | bytearray, box: tuple[int, int, int, int]) -> bytes:
        x0, y0, x1, y1 = box
        w = self.terrain.width
        return b"".join(bytes(data[y * w + x0 : y * w + x1]) for y in range(y0, y1))

    def _put_rows(self, packed: bytes, box: tuple[int, int, int, int]) -> None:
        x0, y0, x1, y1 = box
        w, data = self.terrain.width, self.terrain.data
        rows = zlib.decompress(packed)
        span = x1 - x0
        for i, y in enumerate(range(y0, y1)):
            data[y * w + x0 : y * w + x1] = rows[i * span : (i + 1) * span]
        self.dirty.append(box)

    def commit(self) -> None:
        if self._snapshot is None:
            return
        meta_after = self._meta_state()
        box = tuple(self._box) if self._box is not None else None
        changed_meta = meta_after != self._meta
        if box is not None and (box[2] <= box[0] or box[3] <= box[1]):
            box = None
        before = after = b""
        if box is not None:
            before = zlib.compress(self._rows(self._snapshot, box), 1)
            after = zlib.compress(self._rows(self.terrain.data, box), 1)
            if before == after:
                box, before, after = None, b"", b""
        if box is not None or changed_meta:
            self.undo_stack.append(_Step(box, before, after, self._meta or {}, meta_after))  # type: ignore[arg-type]
            del self.undo_stack[:-UNDO_LIMIT]
            self.redo_stack.clear()
        self._snapshot = self._meta = self._box = None

    def _single(self, action) -> None:  # type: ignore[no-untyped-def]
        open_frame = self._snapshot is not None
        self.begin()
        action()
        if not open_frame:
            self.commit()

    def undo(self) -> bool:
        self.commit()
        if not self.undo_stack:
            return False
        step = self.undo_stack.pop()
        if step.box is not None:
            self._put_rows(step.before, step.box)
        self._apply_meta(step.meta_before)
        self.redo_stack.append(step)
        return True

    def redo(self) -> bool:
        self.commit()
        if not self.redo_stack:
            return False
        step = self.redo_stack.pop()
        if step.box is not None:
            self._put_rows(step.after, step.box)
        self._apply_meta(step.meta_after)
        self.undo_stack.append(step)
        return True

    # ---------------------------------------------------------------- drawing
    def _span(self, y: int, x0: float, x1: float, value: int) -> None:
        t = self.terrain
        if not 0 <= y < t.height:
            return
        a, b = max(0, math.ceil(x0)), min(t.width - 1, math.floor(x1))
        if b >= a:
            t.data[y * t.width + a : y * t.width + b + 1] = bytes([value]) * (b - a + 1)

    def brush(self, x: float, y: float, radius: float, value: int) -> None:
        """A filled circle of `value` (air = eraser, soil, hard)."""

        def draw() -> None:
            self._touch(x - radius, y - radius, x + radius, y + radius)
            for row in range(math.floor(y - radius), math.ceil(y + radius) + 1):
                dy = row - y
                if abs(dy) <= radius:
                    half = math.sqrt(radius * radius - dy * dy)
                    self._span(row, x - half, x + half, value)

        self._single(draw)

    def line(self, x0: float, y0: float, x1: float, y1: float, radius: float, value: int) -> None:
        """Brush stroke between two mouse positions (no gaps on fast moves)."""
        steps = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / max(1.0, radius / 2)))
        for i in range(steps + 1):
            t = i / steps
            self.brush(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, radius, value)

    def rect(self, x0: float, y0: float, x1: float, y1: float, value: int) -> None:
        left, right = sorted((x0, x1))
        top, bottom = sorted((y0, y1))

        def draw() -> None:
            self._touch(left, top, right, bottom)
            for row in range(math.ceil(top), math.floor(bottom) + 1):
                self._span(row, left, right, value)

        self._single(draw)

    def ellipse(self, x0: float, y0: float, x1: float, y1: float, value: int) -> None:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = abs(x1 - x0) / 2, abs(y1 - y0) / 2
        if rx < 0.5 or ry < 0.5:
            return

        def draw() -> None:
            self._touch(cx - rx, cy - ry, cx + rx, cy + ry)
            for row in range(math.ceil(cy - ry), math.floor(cy + ry) + 1):
                k = 1 - ((row - cy) / ry) ** 2
                if k >= 0:
                    half = rx * math.sqrt(k)
                    self._span(row, cx - half, cx + half, value)

        self._single(draw)

    def polygon(self, points: list[tuple[float, float]], value: int) -> None:
        """Even-odd scanline fill of a closed polygon."""
        if len(points) < 3:
            return

        def draw() -> None:
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            self._touch(min(xs), min(ys), max(xs), max(ys))
            count = len(points)
            for row in range(math.ceil(min(ys)), math.floor(max(ys)) + 1):
                y = row + 0.5
                crossings = []
                for i in range(count):
                    (ax, ay), (bx, by) = points[i], points[(i + 1) % count]
                    if (ay <= y < by) or (by <= y < ay):
                        crossings.append(ax + (y - ay) * (bx - ax) / (by - ay))
                crossings.sort()
                for a, b in zip(crossings[::2], crossings[1::2], strict=False):
                    self._span(row, a, b, value)

        self._single(draw)

    def fill(self, x: float, y: float, value: int) -> None:
        """Flood fill (4-neighbours) of the connected area under the cursor."""
        t = self.terrain
        sx, sy = int(x), int(y)
        if not (0 <= sx < t.width and 0 <= sy < t.height):
            return
        w, data = t.width, t.data
        target = data[sy * w + sx]
        if target == value:
            return

        def draw() -> None:
            stack = [(sx, sy)]
            x_min, y_min, x_max, y_max = sx, sy, sx, sy
            while stack:
                px, py = stack.pop()
                row = py * w
                if data[row + px] != target:
                    continue
                left = px
                while left > 0 and data[row + left - 1] == target:
                    left -= 1
                right = px
                while right < w - 1 and data[row + right + 1] == target:
                    right += 1
                data[row + left : row + right + 1] = bytes([value]) * (right - left + 1)
                x_min, x_max = min(x_min, left), max(x_max, right)
                y_min, y_max = min(y_min, py), max(y_max, py)
                for ny in (py - 1, py + 1):
                    if 0 <= ny < t.height:
                        nrow = ny * w
                        nx = left
                        while nx <= right:
                            if data[nrow + nx] == target:
                                stack.append((nx, ny))
                                while nx <= right and data[nrow + nx] == target:
                                    nx += 1
                            nx += 1
            self._touch(x_min, y_min, x_max, y_max)

        self._single(draw)

    def generate(self, options: object, seed: int) -> None:
        """„Neue Insel“: replace the whole terrain with a generated one (undoable)."""

        def draw() -> None:
            t = self.terrain
            fresh = generate_for_options(t.width, t.height, options, seed)
            t.data[:] = fresh.data
            self._touch(0, 0, t.width - 1, t.height - 1)
            self.full_redraw = True

        self._single(draw)

    def import_rgba(self, rgba: bytes, keep_colors: bool = True) -> None:
        """PNG import: alpha = ground, colours become the map texture."""
        t = self.terrain
        if len(rgba) != t.width * t.height * 4:
            raise ValueError("Bildgröße passt nicht zur Karte")

        def draw() -> None:
            t.data[:] = rgba[3::4].translate(bytes(1 if v >= 128 else 0 for v in range(256)))
            self._touch(0, 0, t.width - 1, t.height - 1)
            self.full_redraw = True

        self._single(draw)
        self.data.texture = bytes(rgba) if keep_colors else None

    # ---------------------------------------------------------- objects, meta
    def place(self, kind: str, x: float, y: float, team: int = -1) -> None:
        def act() -> None:
            if kind == "spawn":
                self.data.spawns.append(Spawn(x, y, team))
            elif kind == "marker":
                ids = {m.id for m in self.data.markers}
                while f"ziel{self.next_marker}" in ids:
                    self.next_marker += 1
                self.data.markers.append(Marker(f"ziel{self.next_marker}", x, y))
            elif kind in ITEM_KINDS:
                self.data.items.append(MapItem(kind, x, y))
            else:
                raise ValueError(f"Unbekanntes Objekt '{kind}'")

        self._single(act)

    def remove_near(self, x: float, y: float, reach: float = 16.0) -> bool:
        """Delete the nearest object, start point or marker within reach."""
        d = self.data
        candidates = [(lst, item) for lst in (d.spawns, d.items, d.markers) for item in lst]
        near = [
            (math.hypot(item.x - x, item.y - y), i, lst, item)
            for i, (lst, item) in enumerate(candidates)
            if math.hypot(item.x - x, item.y - y) <= reach
        ]
        if not near:
            return False
        _, _, lst, item = min(near, key=lambda n: (n[0], n[1]))
        self._single(lambda: lst.remove(item))
        return True

    def set_theme(self, theme: str) -> None:
        self._single(lambda: setattr(self.data, "theme", theme))

    def set_water(self, level: int) -> None:
        t = self.terrain
        self._single(lambda: setattr(self.data, "water_level", max(100, min(t.height, level))))
