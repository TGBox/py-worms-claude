"""Map folders (ADR-0005): terrain.png, indestructible.png (optional) and map.json.

Pure core code (own PNG codec), so editor maps round-trip pixel-exactly in headless tests.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.core.persistence import assets_dir, load_json, save_json, user_dir
from src.core.png import decode_rgba, encode_rgba
from src.core.terrain import Terrain

MAP_VERSION = 1
ITEM_KINDS = ("mine", "barrel", "crate")
SOIL = (126, 92, 62)  # colour of untextured ground in terrain.png (only seen in other programs)
HARD = (120, 128, 140)


class MapFileError(ValueError):
    pass


@dataclass
class Spawn:
    x: float
    y: float
    team: int = -1  # -1: any team


@dataclass
class MapItem:
    kind: str  # mine | barrel | crate
    x: float
    y: float


@dataclass
class Marker:
    """A named spot for missions (Phase 9): goals, triggers, camera targets."""

    id: str
    x: float
    y: float
    radius: float = 30.0


@dataclass
class MapData:
    name: str
    terrain: Terrain
    theme: str = "erde"
    water_level: int = 900
    spawns: list[Spawn] = field(default_factory=list)
    items: list[MapItem] = field(default_factory=list)
    markers: list[Marker] = field(default_factory=list)
    texture: bytes | None = None  # RGBA colours from an imported picture

    def meta(self) -> dict[str, Any]:
        return {
            "version": MAP_VERSION,
            "name": self.name,
            "theme": self.theme,
            "water_level": self.water_level,
            "width": self.terrain.width,
            "height": self.terrain.height,
            "textured": self.texture is not None,
            "spawns": [{"x": s.x, "y": s.y, "team": s.team} for s in self.spawns],
            "objects": [{"kind": i.kind, "x": i.x, "y": i.y} for i in self.items],
            "markers": [{"id": m.id, "x": m.x, "y": m.y, "radius": m.radius} for m in self.markers],
        }

    def marker(self, marker_id: str) -> Marker | None:
        return next((m for m in self.markers if m.id == marker_id), None)


def slug(name: str) -> str:
    text = re.sub(r"[^\w\- ]", "", name.strip(), flags=re.UNICODE).strip().replace(" ", "-")
    return text.lower() or "karte"


def user_maps_dir() -> Path:
    return user_dir("maps")


def bundled_maps_dir() -> Path:
    return assets_dir() / "maps"


def map_folders() -> dict[str, Path]:
    """Display name -> folder, bundled maps first, own maps override equal names."""
    found: dict[str, Path] = {}
    for root in (bundled_maps_dir(), user_maps_dir()):
        if not root.is_dir():
            continue
        for meta in sorted(root.glob("*/map.json")):
            try:
                name = load_json(meta).get("name") or meta.parent.name
            except (OSError, ValueError):
                continue
            found[str(name)] = meta.parent
    return found


def terrain_rgba(data: MapData) -> bytes:
    """terrain.png pixels: texture colours (or soil) where solid, transparent air."""
    cells = bytes(data.terrain.data)
    solid = cells.translate(bytes([0] + [255] * 255))
    if data.texture is not None:
        rgba = bytearray(data.texture)
    else:
        rgba = bytearray(len(cells) * 4)
        for c in range(3):
            table = bytes([0, SOIL[c], HARD[c]] + [SOIL[c]] * 253)
            rgba[c::4] = cells.translate(table)
    rgba[3::4] = solid
    return bytes(rgba)


def save_map(data: MapData, directory: Path | None = None) -> Path:
    folder = directory or user_maps_dir() / slug(data.name)
    folder.mkdir(parents=True, exist_ok=True)
    terrain = data.terrain
    size = (terrain.width, terrain.height)
    (folder / "terrain.png").write_bytes(encode_rgba(*size, terrain_rgba(data)))
    hard_path = folder / "indestructible.png"
    cells = bytes(terrain.data)
    if 2 in cells:
        alpha = cells.translate(bytes([0, 0, 255] + [0] * 253))
        rgba = bytearray(len(cells) * 4)
        rgba[3::4] = alpha
        hard_path.write_bytes(encode_rgba(*size, bytes(rgba)))
    elif hard_path.exists():
        hard_path.unlink()
    save_json(folder / "map.json", data.meta())
    return folder


def load_map_folder(folder: Path) -> MapData:
    try:
        meta = load_json(folder / "map.json")
        width, height, rgba = decode_rgba((folder / "terrain.png").read_bytes())
    except (OSError, ValueError) as error:
        raise MapFileError(f"Karte '{folder.name}' ist unlesbar: {error}") from error
    if int(meta.get("version", 1)) > MAP_VERSION:
        raise MapFileError(f"Karte '{folder.name}' braucht eine neuere Spielversion")
    cells = bytearray(rgba[3::4].translate(bytes(1 if v >= 128 else 0 for v in range(256))))
    hard_path = folder / "indestructible.png"
    if hard_path.exists():
        hw, hh, hard = decode_rgba(hard_path.read_bytes())
        if (hw, hh) != (width, height):
            raise MapFileError("indestructible.png hat eine andere Größe als terrain.png")
        for index, value in enumerate(hard[3::4]):
            if value >= 128:
                cells[index] = 2
    terrain = Terrain(width, height, cells)
    return MapData(
        name=str(meta.get("name", folder.name)),
        terrain=terrain,
        theme=str(meta.get("theme", "erde")),
        water_level=int(meta.get("water_level", height - 100)),
        spawns=[
            Spawn(float(s["x"]), float(s["y"]), int(s.get("team", -1)))
            for s in meta.get("spawns", [])
        ],
        items=[
            MapItem(str(i["kind"]), float(i["x"]), float(i["y"]))
            for i in meta.get("objects", [])
            if i.get("kind") in ITEM_KINDS
        ],
        markers=[
            Marker(str(m["id"]), float(m["x"]), float(m["y"]), float(m.get("radius", 30)))
            for m in meta.get("markers", [])
        ],
        texture=rgba if meta.get("textured") else None,
    )
