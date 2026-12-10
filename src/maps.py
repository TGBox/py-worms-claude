"""Map loading: procedural islands, PNG maps from assets/maps (transparent = air) and map
folders from the editor (ADR-0005: terrain.png, indestructible.png, map.json)."""

from dataclasses import dataclass
from pathlib import Path

import pygame

from src.core.constants import WORLD_HEIGHT, WORLD_WIDTH
from src.core.mapfile import MapData, MapFileError, load_map_folder, map_folders
from src.core.mapgen import generate_for_options, generate_terrain
from src.core.persistence import assets_dir
from src.core.terrain import Terrain

RANDOM_MAP = "Zufällig"


def maps_dir() -> Path:
    return assets_dir() / "maps"


def available_maps() -> list[str]:
    """Selectable map names; the random generator always comes first."""
    directory = maps_dir()
    names = sorted(p.stem for p in directory.glob("*.png")) if directory.is_dir() else []
    folders = [name for name in map_folders() if name not in names]
    return [RANDOM_MAP, *names, *folders]


@dataclass
class LoadedMap:
    terrain: Terrain
    texture: pygame.Surface | None
    name: str
    data: MapData | None = None  # editor maps: start points, objects, markers, theme, water


def load_png_map(path: Path) -> LoadedMap:
    """Scale a PNG to the world size; its alpha channel defines solid ground."""
    image = pygame.image.load(str(path))
    image = image.convert_alpha() if pygame.display.get_surface() else image
    if image.get_size() != (WORLD_WIDTH, WORLD_HEIGHT):
        image = pygame.transform.scale(image, (WORLD_WIDTH, WORLD_HEIGHT))
    rgba = pygame.image.tobytes(image, "RGBA")
    terrain = Terrain.from_alpha(WORLD_WIDTH, WORLD_HEIGHT, rgba[3::4])
    texture = pygame.image.frombytes(rgba, (WORLD_WIDTH, WORLD_HEIGHT), "RGBA")
    return LoadedMap(terrain, texture, path.stem)


def load_map(
    name: str, seed: int, water_level: int, terrain_options: object | None = None
) -> LoadedMap:
    """Load a named map, falling back to a generated island if the file is unusable."""
    folder = map_folders().get(name) if name != RANDOM_MAP else None
    if folder is not None:
        try:
            return loaded_from_data(load_map_folder(folder))
        except MapFileError as error:
            print(error)
    elif name != RANDOM_MAP:
        path = maps_dir() / f"{name}.png"
        try:
            loaded = load_png_map(path)
            if loaded.terrain.solid_count() > 0:
                return loaded
        except (pygame.error, OSError, FileNotFoundError) as error:
            print(f"Karte '{name}' konnte nicht geladen werden: {error}")
    if terrain_options is not None:
        terrain = generate_for_options(WORLD_WIDTH, WORLD_HEIGHT, terrain_options, seed)
    else:
        terrain = generate_terrain(WORLD_WIDTH, WORLD_HEIGHT, water_level, seed)
    return LoadedMap(terrain, None, RANDOM_MAP)


def loaded_from_data(data: MapData) -> LoadedMap:
    """Wrap an editor map for the match scene (texture only for imported pictures)."""
    texture = None
    if data.texture is not None:
        size = (data.terrain.width, data.terrain.height)
        texture = pygame.image.frombytes(data.texture, size, "RGBA")
    return LoadedMap(data.terrain.copy(), texture, data.name, data)


def read_picture(path: Path, size: tuple[int, int]) -> bytes:
    """PNG import for the editor: any picture pygame reads, scaled to the map size (RGBA)."""
    image = pygame.image.load(str(path))
    if image.get_size() != size:
        image = pygame.transform.scale(image, size)
    return pygame.image.tobytes(image, "RGBA")
