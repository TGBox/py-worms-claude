"""Phase 8: map format (ADR-0005), PNG codec, editor document and undo."""

import random
import zlib
from pathlib import Path

import pytest

from src.core.editor import AIR, HARD, SOIL, UNDO_LIMIT, EditorDocument
from src.core.mapfile import MapData, MapItem, Marker, Spawn, load_map_folder, map_folders, save_map
from src.core.match import Match, TeamConfig
from src.core.png import PngError, decode_rgba, encode_rgba
from src.core.scheme import GameScheme
from src.core.terrain import Terrain


@pytest.fixture(autouse=True)
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("PY_WORMS_DATA_DIR", str(tmp_path))
    return tmp_path


def sample_map(width: int = 400, height: int = 200) -> MapData:
    terrain = Terrain(width, height)
    rng = random.Random(5)
    for x in range(width):
        terrain.fill_column(x, 120 + rng.randint(-20, 20))
    for x in range(min(100, width // 2), min(140, width)):
        for y in range(90 * height // 200, 96 * height // 200):
            terrain.data[y * width + x] = HARD
    return MapData(
        "Test Karte",
        terrain,
        theme="eis",
        water_level=180,
        spawns=[Spawn(50, 80, 0), Spawn(350, 80, 1), Spawn(200, 60)],
        items=[MapItem("mine", 120, 100), MapItem("barrel", 260, 90), MapItem("crate", 300, 70)],
        markers=[Marker("ziel1", 380, 90, 25)],
    )


# ------------------------------------------------------------------ png
def test_png_round_trip_and_foreign_filters() -> None:
    rng = random.Random(1)
    rgba = bytes(rng.randrange(256) for _ in range(13 * 7 * 4))
    assert decode_rgba(encode_rgba(13, 7, rgba)) == (13, 7, rgba)
    # A hand-made RGB file using the "sub" and "up" filters decodes to the same pixels.
    raw = bytearray()
    pixels = [[(x * 10, y * 20, 7) for x in range(3)] for y in range(2)]
    raw += (
        b"\x01"
        + bytes(pixels[0][0])
        + bytes((pixels[0][i][c] - pixels[0][i - 1][c]) % 256 for i in (1, 2) for c in range(3))
    )
    raw += b"\x02" + bytes(
        (pixels[1][i][c] - pixels[0][i][c]) % 256 for i in range(3) for c in range(3)
    )
    import struct

    def chunk(kind: bytes, body: bytes) -> bytes:
        return (
            struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 3, 2, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw)))
        + chunk(b"IEND", b"")
    )
    width, height, out = decode_rgba(png)
    assert (width, height) == (3, 2)
    assert out[4:8] == bytes((10, 0, 7, 255)) and out[16:20] == bytes((10, 20, 7, 255))
    with pytest.raises(PngError):
        decode_rgba(b"nope")


# ------------------------------------------------------------- map files
def test_saved_map_loads_pixel_exact(data_dir: Path) -> None:
    data = sample_map()
    folder = save_map(data)
    assert (folder / "terrain.png").exists() and (folder / "indestructible.png").exists()
    loaded = load_map_folder(folder)
    assert bytes(loaded.terrain.data) == bytes(data.terrain.data)
    assert loaded.meta() == data.meta()
    assert map_folders()["Test Karte"] == folder


def test_textured_map_keeps_its_colours() -> None:
    data = sample_map(40, 20)
    rgba = bytearray(40 * 20 * 4)
    for i in range(40 * 20):
        rgba[i * 4 : i * 4 + 4] = bytes((i % 256, 50, 200, 255 if data.terrain.data[i] else 0))
    data.texture = bytes(rgba)
    loaded = load_map_folder(save_map(data))
    assert loaded.texture is not None
    solid = [i for i in range(40 * 20) if data.terrain.data[i]]
    assert all(loaded.texture[i * 4 : i * 4 + 3] == rgba[i * 4 : i * 4 + 3] for i in solid)


def test_match_uses_map_layout() -> None:
    data = sample_map(1200, 600)
    for x in range(1200):
        data.terrain.fill_column(x, 400)
    data.spawns = [Spawn(100, 380, 0), Spawn(1000, 380, 1), Spawn(500, 380), Spawn(700, 380)]
    data.water_level = 560
    scheme = GameScheme()
    scheme.worms.count = 2
    scheme.objects.mines = scheme.objects.barrels = 0
    configs = [TeamConfig("A", (1, 1, 1)), TeamConfig("B", (2, 2, 2), is_ai=True)]
    match = Match.create(configs, data.terrain.copy(), 3, scheme, layout=data)
    xs = sorted(round(w.x) for w in match.world.worms)
    assert xs == [100, 500, 700, 1000]
    assert match.teams[0].worms[0].x == 100 and match.teams[1].worms[0].x == 1000
    kinds = sorted(o.kind.value for o in match.world.objects)
    assert kinds == ["barrel", "crate", "mine"]
    assert match.layout is data and match.layout.marker("ziel1") is not None


# ----------------------------------------------------------- editor ops
def doc() -> EditorDocument:
    return EditorDocument(MapData("E", Terrain(300, 200)))


def test_tools_change_cells() -> None:
    d = doc()
    t = d.terrain
    d.brush(50, 50, 10, SOIL)
    assert t.is_solid(50, 50) and t.is_solid(58, 50) and not t.is_solid(62, 50)
    d.brush(50, 50, 4, AIR)
    assert not t.is_solid(50, 50) and t.is_solid(57, 50)
    d.rect(100, 20, 140, 40, HARD)
    assert t.data[30 * 300 + 120] == HARD
    d.ellipse(160, 100, 220, 140, SOIL)
    assert t.is_solid(190, 120) and not t.is_solid(161, 101)
    d.polygon([(10, 150), (60, 150), (35, 190)], SOIL)
    assert t.is_solid(35, 160) and not t.is_solid(12, 185)
    d.line(200, 20, 280, 20, 3, SOIL)
    assert all(t.is_solid(x, 20) for x in range(200, 281, 5))


def test_fill_fills_an_enclosed_cave_only() -> None:
    d = doc()
    t = d.terrain
    d.rect(100, 100, 200, 160, SOIL)
    d.rect(120, 120, 180, 140, AIR)
    d.fill(150, 130, SOIL)
    assert t.is_solid(150, 130) and not t.is_solid(50, 50)
    d.fill(10, 10, SOIL)  # the open sky
    assert t.solid_count() == 300 * 200
    d.undo()
    assert not t.is_solid(10, 10)


def test_objects_markers_remove_and_meta() -> None:
    d = doc()
    d.place("spawn", 10, 10, team=1)
    d.place("mine", 50, 50)
    d.place("marker", 80, 80)
    d.place("marker", 90, 90)
    assert [m.id for m in d.data.markers] == ["ziel1", "ziel2"]
    assert d.remove_near(52, 51)
    assert not d.data.items
    assert not d.remove_near(250, 190)
    d.set_theme("mond")
    d.set_water(150)
    assert d.data.theme == "mond" and d.data.water_level == 150
    d.undo()
    d.undo()
    assert d.data.theme == "erde"
    d.undo()
    assert len(d.data.items) == 1
    with pytest.raises(ValueError):
        d.place("ufo", 1, 1)


def test_undo_fifty_steps_restores_the_start_and_redo_replays() -> None:
    d = doc()
    d.rect(0, 150, 299, 199, SOIL)
    d.undo_stack.clear()
    start = bytes(d.terrain.data)
    start_meta = d.data.meta()
    rng = random.Random(2)
    i = 0
    while len(d.undo_stack) < UNDO_LIMIT:  # some random operations change nothing
        i += 1
        kind = i % 5
        x, y = rng.uniform(0, 300), rng.uniform(0, 200)
        if kind == 0:
            d.begin()
            d.line(x, y, x + 30, y + 10, 6, SOIL)
            d.commit()
        elif kind == 1:
            d.brush(x, y, 12, AIR)
        elif kind == 2:
            d.ellipse(x, y, x + 40, y + 20, HARD)
        elif kind == 3:
            d.place("barrel", x, y)
        else:
            d.fill(x, y, SOIL if not d.terrain.is_solid(x, y) else AIR)
    after = bytes(d.terrain.data)
    assert len(d.undo_stack) == UNDO_LIMIT and after != start
    while d.undo():
        pass
    assert bytes(d.terrain.data) == start and d.data.meta() == start_meta
    while d.redo():
        pass
    assert bytes(d.terrain.data) == after
    d.brush(5, 5, 3, SOIL)  # one more step drops the oldest
    assert len(d.undo_stack) == UNDO_LIMIT


def test_generate_and_import_are_undoable() -> None:
    d = doc()
    d.generate(GameScheme().terrain, 4)
    assert d.terrain.solid_count() > 0 and d.full_redraw
    d.undo()
    assert d.terrain.solid_count() == 0
    rgba = bytearray(300 * 200 * 4)
    rgba[3::4] = bytes([255]) * (300 * 100) + bytes(300 * 100)
    d.import_rgba(bytes(rgba))
    assert d.terrain.is_solid(10, 10) and not d.terrain.is_solid(10, 150)
    assert d.data.texture is not None
