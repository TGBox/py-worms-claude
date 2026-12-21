"""Destructible pixel terrain stored as a flat bytearray (0 = air, 1 = solid, 2 = hard).

Hard material (girders) collides like soil but is never removed by explosions.
"""

import ctypes
import math

from src.core import native
from src.core.geometry import CIRCLE_POINTS

AIR, SOIL, HARD = 0, 1, 2
LOOSE_BUFFER = 65536  # first output size for wk_find_loose (grows on demand)
_buffers: dict[int, ctypes.Array] = {}


def _int_buffer(size: int) -> ctypes.Array:
    """Reusable int32 output buffer for the kernel (allocating 600k ints per crater is slow)."""
    buffer = _buffers.get(size)
    if buffer is None:
        buffer = _buffers[size] = (ctypes.c_int32 * size)()
    return buffer


class Terrain:
    """Row-major solid/air grid.

    The hot queries use the Rust kernel when it is loaded (`src/core/native.py`); the Python code
    below is the bit-identical reference and fallback. `data` must never be resized.
    """

    def __init__(self, width: int, height: int, data: bytearray | None = None) -> None:
        self.width = width
        self.height = height
        self.data = data if data is not None else bytearray(width * height)
        if len(self.data) != width * height:
            raise ValueError("terrain data size does not match dimensions")
        # Circles (x, y, r) removed since the renderer last synced; consumed by the renderer.
        self.carved: list[tuple[int, int, int]] = []
        # Bounding boxes (x0, y0, x1, y1) of material added since the last sync (girders).
        self.added: list[tuple[int, int, int, int]] = []
        # Bounding boxes of loose chunks cut out or stamped back (plan 2, phase 13): the renderer
        # rebuilds these areas from the grid.
        self.cut: list[tuple[int, int, int, int]] = []
        # Chunks stamped back at another place: (mask, width, height, origin x/y, new x/y); the
        # renderer copies the chunk's texture from the origin before rebuilding the area.
        self.moved: list[tuple[bytes, int, int, int, int, int, int]] = []
        # Circles carved since the world last looked for loose chunks (consumed by the world).
        self.craters: list[tuple[int, int, int]] = []
        self._address = 0

    def __deepcopy__(self, memo: dict) -> "Terrain":
        """Copies get their own grid; the cached native address must not be shared."""
        clone = Terrain(self.width, self.height, bytearray(self.data))
        clone.carved = list(self.carved)
        clone.added = list(self.added)
        clone.cut = list(self.cut)
        clone.moved = list(self.moved)
        clone.craters = list(self.craters)
        memo[id(self)] = clone
        return clone

    @property
    def address(self) -> int:
        """Address of the grid storage for the native kernel (computed once)."""
        if not self._address:
            self._address = native.buffer_address(self.data)
        return self._address

    @classmethod
    def from_alpha(cls, width: int, height: int, alpha: bytes, threshold: int = 128) -> "Terrain":
        """Build terrain from one alpha byte per pixel (e.g. extracted from a PNG)."""
        table = bytes(1 if value >= threshold else 0 for value in range(256))
        return cls(width, height, bytearray(alpha.translate(table)))

    @classmethod
    def from_rows(cls, rows: list[str], solid: str = "#") -> "Terrain":
        """Build terrain from ASCII rows (handy for tests)."""
        width = len(rows[0])
        data = bytearray(1 if ch == solid else 0 for row in rows for ch in row)
        return cls(width, len(rows), data)

    def copy(self) -> "Terrain":
        return Terrain(self.width, self.height, bytearray(self.data))

    def is_solid(self, x: float, y: float) -> bool:
        # Hot path: int() truncation equals floor() once negatives are excluded.
        if x < 0 or y < 0:
            return False
        xi = int(x)
        yi = int(y)
        if xi >= self.width or yi >= self.height:
            return False
        return self.data[yi * self.width + xi] != 0

    def circle_collides(self, cx: float, cy: float, radius: float) -> bool:
        kernel = native.kernel
        if kernel is not None:
            return (
                kernel.wk_circle_collides(self.address, self.width, self.height, cx, cy, radius)
                == 1
            )
        width, height, data = self.width, self.height, self.data
        for ox, oy in CIRCLE_POINTS:
            x = cx + ox * radius
            y = cy + oy * radius
            if x < 0 or y < 0:
                continue
            xi, yi = int(x), int(y)
            if xi < width and yi < height and data[yi * width + xi] != 0:
                return True
        return False

    def _set_circle(self, cx: float, cy: float, radius: float, value: int) -> None:
        kernel = native.kernel
        if kernel is not None:
            kernel.wk_set_circle(self.address, self.width, self.height, cx, cy, radius, value)
            return
        r = int(radius)
        icx, icy = int(cx), int(cy)
        for dy in range(-r, r + 1):
            y = icy + dy
            if y < 0 or y >= self.height:
                continue
            half = int(math.sqrt(max(0, r * r - dy * dy)))
            x0 = max(0, icx - half)
            x1 = min(self.width, icx + half + 1)
            if x1 <= x0:
                continue
            start = y * self.width
            segment = self.data[start + x0 : start + x1]
            if HARD in segment:  # hard material is never changed (same as the kernel)
                segment = bytes(HARD if c == HARD else value for c in segment)
            else:
                segment = bytes([value]) * (x1 - x0)
            self.data[start + x0 : start + x1] = segment

    def carve_circle(self, cx: float, cy: float, radius: float) -> None:
        self._set_circle(cx, cy, radius, 0)
        self.carved.append((int(cx), int(cy), int(radius)))
        self.craters.append((int(cx), int(cy), int(radius)))

    # ---------------------------------------------------------- loose chunks (phase 13)
    def find_loose(self, seeds: list[tuple[int, int]], max_pixels: int) -> list[list[int]]:
        """Solid components reachable from the seeds that hang in the air (plan 2, B.4.2).

        Depth-first fill over solid cells (4-neighbourhood, pushed left, right, up, down, so it
        dives down first). A component is anchored when it touches the left, right or bottom
        edge, hard material, an earlier anchored component or grows beyond `max_pixels`.
        Returns the loose components as sorted flat indices, in seed order. The Rust kernel
        (`wk_find_loose`) is bit-identical.
        """
        if not seeds:
            return []
        kernel = native.kernel
        if kernel is not None:
            return self._find_loose_native(kernel, seeds, max_pixels)
        width, height, data = self.width, self.height, self.data
        size = width * height
        marks = bytearray(size)  # 0 unvisited, 1 current fill, 2 done
        loose: list[list[int]] = []
        for sx, sy in seeds:
            if not (0 <= sx < width and 0 <= sy < height):
                continue
            start = sy * width + sx
            if data[start] == AIR or marks[start]:
                continue
            marks[start] = 1
            stack = [start]  # depth first: the fill dives down and finds the ground quickly
            component: list[int] = []
            anchored = False
            while stack:
                cell = stack.pop()
                component.append(cell)
                x, y = cell % width, cell // width
                if x == 0 or x == width - 1 or y == height - 1 or data[cell] == HARD:
                    anchored = True
                    break
                if len(component) > max_pixels:
                    anchored = True
                    break
                touches_done = False
                for neighbour in (cell - 1, cell + 1, cell - width, cell + width):
                    if neighbour < 0 or neighbour >= size or data[neighbour] == AIR:
                        continue
                    mark = marks[neighbour]
                    if mark == 0:
                        marks[neighbour] = 1
                        stack.append(neighbour)
                    elif mark == 2:
                        touches_done = True
                if touches_done:
                    anchored = True
                    break
            for cell in component:
                marks[cell] = 2
            for cell in stack:
                marks[cell] = 2
            if not anchored:
                loose.append(sorted(component))
        return loose

    def _find_loose_native(
        self, kernel: object, seeds: list[tuple[int, int]], max_pixels: int
    ) -> list[list[int]]:
        flat = [value for seed in seeds for value in seed]
        seed_array = (ctypes.c_int32 * len(flat))(*flat)
        largest = min(self.width * self.height, len(seeds) * (max_pixels + 1)) + len(seeds)
        capacity = min(largest, LOOSE_BUFFER)
        while True:  # usually nothing is loose: start small, grow only when the kernel asks
            out = _int_buffer(capacity)
            count = kernel.wk_find_loose(  # type: ignore[attr-defined]
                self.address,
                self.width,
                self.height,
                seed_array,
                len(seeds),
                max_pixels,
                out,
                capacity,
            )
            if count >= 0 or capacity >= largest:
                break
            capacity = largest
        loose: list[list[int]] = []
        position = 0
        for _ in range(count):
            size = out[position]
            loose.append(list(out[position + 1 : position + 1 + size]))
            position += 1 + size
        return loose

    def remove_cells(self, cells: list[int]) -> tuple[int, int, int, int]:
        """Clear the given cells (a loose chunk); returns and records their bounding box."""
        width = self.width
        data = self.data
        for cell in cells:
            data[cell] = AIR
        xs = [cell % width for cell in cells]
        box = (min(xs), cells[0] // width, max(xs) + 1, cells[-1] // width + 1)
        self.cut.append(box)
        return box

    def stamp(
        self,
        mask: bytes,
        width: int,
        height: int,
        x0: int,
        y0: int,
        origin: tuple[int, int] | None = None,
    ) -> int:
        """Put a chunk back into the grid at (x0, y0); never overwrites solid cells.

        Returns the number of cells set; records the bounding box (and, with `origin`, where the
        chunk came from) for the renderer.
        """
        if origin is not None:
            self.moved.append((mask, width, height, origin[0], origin[1], x0, y0))
        placed = 0
        data, map_width, map_height = self.data, self.width, self.height
        for row in range(height):
            y = y0 + row
            if not 0 <= y < map_height:
                continue
            base = row * width
            for column in range(width):
                if not mask[base + column]:
                    continue
                x = x0 + column
                if 0 <= x < map_width and data[y * map_width + x] == AIR:
                    data[y * map_width + x] = SOIL
                    placed += 1
        self.cut.append(
            (max(0, x0), max(0, y0), min(map_width, x0 + width), min(map_height, y0 + height))
        )
        return placed

    def fill_circle(self, cx: float, cy: float, radius: float) -> None:
        self._set_circle(cx, cy, radius, 1)

    def fill_segment(
        self, x0: float, y0: float, x1: float, y1: float, thickness: float, value: int = HARD
    ) -> tuple[int, int, int, int]:
        """Fill a thick line (a rotated rectangle) with `value`; returns its bounding box."""
        half = thickness / 2
        dx, dy = x1 - x0, y1 - y0
        length_sq = dx * dx + dy * dy or 1.0
        bx0 = max(0, int(min(x0, x1) - half) - 1)
        bx1 = min(self.width, int(max(x0, x1) + half) + 2)
        by0 = max(0, int(min(y0, y1) - half) - 1)
        by1 = min(self.height, int(max(y0, y1) + half) + 2)
        for y in range(by0, by1):
            row = y * self.width
            for x in range(bx0, bx1):
                px, py = x + 0.5 - x0, y + 0.5 - y0
                t = max(0.0, min(1.0, (px * dx + py * dy) / length_sq))
                ex, ey = px - t * dx, py - t * dy
                if ex * ex + ey * ey <= half * half:
                    self.data[row + x] = value
        box = (bx0, by0, bx1, by1)
        self.added.append(box)
        return box

    def segment_is_free(self, x0: float, y0: float, x1: float, y1: float, thickness: float) -> bool:
        """No hard material along the segment (girders must not overlap other girders)."""
        steps = int(math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2) / 2) + 1
        for i in range(steps + 1):
            t = i / steps
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            xi, yi = int(x), int(y)
            inside = 0 <= xi < self.width and 0 <= yi < self.height
            if inside and self.data[yi * self.width + xi] == HARD:
                return False
        return True

    def fill_column(self, x: int, top: int) -> None:
        """Make column x solid from row `top` down to the bottom edge."""
        if not 0 <= x < self.width:
            return
        top = max(0, min(self.height, top))
        count = self.height - top
        if count > 0:
            self.data[top * self.width + x :: self.width] = b"\x01" * count

    def surface_y(self, x: float, start_y: int = 0) -> int | None:
        """First solid row in column x at or below start_y, or None."""
        xi = int(x)
        if not 0 <= xi < self.width:
            return None
        column = self.data[xi :: self.width]
        start = max(0, start_y)
        found = [i for i in (column.find(SOIL, start), column.find(HARD, start)) if i >= 0]
        return min(found) if found else None

    def normal_at(self, x: float, y: float, radius: int = 5) -> tuple[float, float]:
        """Approximate surface normal pointing away from solid ground."""
        kernel = native.kernel
        if kernel is not None:
            out = (ctypes.c_double * 2)()
            kernel.wk_normal_at(self.address, self.width, self.height, x, y, radius, out)
            return (out[0], out[1])
        nx = ny = 0.0
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                if dx * dx + dy * dy <= radius * radius and self.is_solid(x + dx, y + dy):
                    nx -= dx
                    ny -= dy
        length = math.sqrt(nx * nx + ny * ny)  # not hypot: must match the Rust kernel
        if length < 1e-6:
            return (0.0, -1.0)
        return (nx / length, ny / length)

    def solid_count(self) -> int:
        return len(self.data) - self.data.count(AIR)
