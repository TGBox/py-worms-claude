"""Turns the logical terrain grid into a textured, alpha-masked pygame surface."""

import random

import pygame

from src.core.terrain import HARD, Terrain
from src.render.themes import Theme, theme

GRASS_DEPTH = 5
_ALPHA_TABLE = bytes([0, 255] + [255] * 254)
GIRDER_COLOR = (150, 158, 172)
GIRDER_EDGE = (84, 90, 104)


def _lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        round(a[0] + (b[0] - a[0]) * t),
        round(a[1] + (b[1] - a[1]) * t),
        round(a[2] + (b[2] - a[2]) * t),
    )


def generate_texture(
    terrain: Terrain, seed: int = 0, palette: Theme | None = None
) -> pygame.Surface:
    """Procedural soil texture with depth shading, pebbles and grass on top edges."""
    palette = palette or theme("erde")
    soil, soil_dark, grass_color = palette.soil, palette.soil_dark, palette.grass
    width, height = terrain.width, terrain.height
    rng = random.Random(seed)
    texture = pygame.Surface((width, height), pygame.SRCALPHA)
    for y in range(height):
        texture.fill((*_lerp(soil, soil_dark, y / height), 255), (0, y, width, 1))
    for _ in range(width * height // 260):
        x, y = rng.randrange(width), rng.randrange(height)
        shade = rng.choice((-26, -16, 14, 22))
        base = _lerp(soil, soil_dark, y / height)
        color = tuple(max(0, min(255, c + shade)) for c in base)
        pygame.draw.circle(texture, (*color, 255), (x, y), rng.choice((1, 1, 2, 3)))

    # Grass: solid pixels with air somewhere in the GRASS_DEPTH pixels above them.
    # Bitwise big-int operations process the whole map at C speed.
    size = width * height
    solid = int.from_bytes(terrain.data, "big")
    covered = solid
    for k in range(1, GRASS_DEPTH + 1):
        shifted = bytes(k * width) + bytes(terrain.data[: size - k * width])
        covered &= int.from_bytes(shifted, "big")
    grass = (solid & ~covered).to_bytes(size, "big")
    mask = int.from_bytes(grass.translate(_ALPHA_TABLE), "big")
    rgba = bytearray(pygame.image.tobytes(texture, "RGBA"))
    for channel, value in enumerate(grass_color):
        current = int.from_bytes(rgba[channel::4], "big")
        fill = int.from_bytes(bytes([value]) * size, "big")
        rgba[channel::4] = ((current & ~mask) | (fill & mask)).to_bytes(size, "big")
    return pygame.image.frombytes(bytes(rgba), (width, height), "RGBA")


class TerrainView:
    """Keeps a drawable surface in sync with the destructible terrain."""

    def __init__(
        self,
        terrain: Terrain,
        texture: pygame.Surface | None = None,
        seed: int = 0,
        palette: Theme | None = None,
    ):
        self.terrain = terrain
        if texture is None or texture.get_size() != (terrain.width, terrain.height):
            texture = generate_texture(terrain, seed, palette)
        self._texture = bytearray(pygame.image.tobytes(texture, "RGBA"))  # chunks repaint it
        rgba = bytearray(self._texture)
        rgba[3::4] = bytes(terrain.data).translate(_ALPHA_TABLE)
        self.surface = pygame.image.frombytes(bytes(rgba), (terrain.width, terrain.height), "RGBA")
        if pygame.display.get_surface() is not None:
            self.surface = self.surface.convert_alpha()  # much faster blits
        terrain.carved.clear()

    def sync(self) -> None:
        """Apply circles carved since the last call, pixel-exact with the logic grid."""
        width, height = self.terrain.width, self.terrain.height
        for mask, chunk_width, chunk_height, ox, oy, x, y in self.terrain.moved:
            self._move_texture(mask, chunk_width, chunk_height, ox, oy, x, y)
        self.terrain.moved.clear()
        boxes = [
            (
                max(0, cx - r - 1),
                max(0, cy - r - 1),
                min(width, cx + r + 2),
                min(height, cy + r + 2),
            )
            for cx, cy, r in self.terrain.carved
        ]
        boxes += self.terrain.cut  # loose chunks cut out or stamped back (phase 13)
        for x0, y0, x1, y1 in boxes:
            if x1 <= x0 or y1 <= y0:
                continue
            patch = bytearray()
            alpha = bytearray()
            for y in range(y0, y1):
                row = y * width
                patch += self._texture[(row + x0) * 4 : (row + x1) * 4]
                alpha += self.terrain.data[row + x0 : row + x1]
            patch[3::4] = bytes(alpha).translate(_ALPHA_TABLE)
            rect = pygame.Rect(x0, y0, x1 - x0, y1 - y0)
            self.surface.fill((0, 0, 0, 0), rect)
            self.surface.blit(pygame.image.frombytes(bytes(patch), rect.size, "RGBA"), rect)
            if HARD in alpha:  # keep girders steel-coloured next to fresh craters
                self._paint_hard(x0, y0, x1, y1)
        self.terrain.carved.clear()
        self.terrain.cut.clear()
        for x0, y0, x1, y1 in self.terrain.added:
            self._paint_hard(x0, y0, x1, y1)
        self.terrain.added.clear()

    def _move_texture(
        self, mask: bytes, width: int, height: int, ox: int, oy: int, x: int, y: int
    ) -> None:
        """A landed chunk keeps its look: copy its texels from where it was cut out."""
        map_width, map_height = self.terrain.width, self.terrain.height
        source = bytes(self._texture)  # read the old texels even if the areas overlap
        for row in range(height):
            sy, ty = oy + row, y + row
            if not (0 <= sy < map_height and 0 <= ty < map_height):
                continue
            for column in range(width):
                if not mask[row * width + column]:
                    continue
                sx, tx = ox + column, x + column
                if 0 <= sx < map_width and 0 <= tx < map_width:
                    s, d = (sy * map_width + sx) * 4, (ty * map_width + tx) * 4
                    self._texture[d : d + 4] = source[s : s + 4]

    def chunk_surface(
        self, mask: bytes, width: int, height: int, ox: int, oy: int
    ) -> pygame.Surface:
        """A falling chunk as its own picture, cut from the terrain texture at its origin."""
        map_width = self.terrain.width
        patch = bytearray()
        for row in range(height):
            start = ((oy + row) * map_width + ox) * 4
            patch += self._texture[start : start + width * 4]
        patch[3::4] = bytes(255 if cell else 0 for cell in mask)
        return pygame.image.frombytes(bytes(patch), (width, height), "RGBA")

    def _paint_hard(self, x0: int, y0: int, x1: int, y1: int) -> None:
        """Draw hard material (girders) in steel colours on top of the terrain surface."""
        width, height, data = self.terrain.width, self.terrain.height, self.terrain.data
        for y in range(y0, y1):
            row = y * width
            for x in range(x0, x1):
                if data[row + x] != HARD:
                    continue
                edge = any(
                    not (0 <= nx < width and 0 <= ny < height) or data[ny * width + nx] != HARD
                    for nx, ny in ((x, y - 1), (x, y + 1), (x - 1, y), (x + 1, y))
                )
                self.surface.set_at((x, y), (*(GIRDER_EDGE if edge else GIRDER_COLOR), 255))
