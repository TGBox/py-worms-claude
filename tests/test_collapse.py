"""Plan 2, phase 13: loose terrain chunks fall down (ASCII maps, physics, replays)."""

from src.core import native
from src.core.terrain import HARD, Terrain


def loose(rows: list[str], seeds: list[tuple[int, int]], limit: int = 1000) -> list[int]:
    terrain = Terrain.from_rows(rows)
    with native.disabled():
        reference = terrain.find_loose(seeds, limit)
    assert terrain.find_loose(seeds, limit) == reference  # both backends (if built)
    return [len(chunk) for chunk in reference]


def test_overhang_without_support_is_loose() -> None:
    rows = [
        "..........",
        "..###.....",
        "..###.....",
        "..........",
        "##########",
    ]
    assert loose(rows, [(3, 1)]) == [6]


def test_ground_touching_the_edges_is_anchored() -> None:
    rows = [
        "..........",
        "....##....",
        "....##....",
        "##########",
    ]
    assert loose(rows, [(4, 1), (0, 3)]) == []


def test_bridge_falls_when_both_ends_are_cut() -> None:
    rows = [
        "..........",
        ".########.",
        "..........",
        "#........#",
        "##########",
    ]
    assert loose(rows, [(1, 1), (5, 1)]) == [8]  # one chunk, the second seed is inside it


def test_hard_material_anchors_a_chunk() -> None:
    terrain = Terrain.from_rows(["......", ".###..", "......", "######"])
    terrain.data[1 * 6 + 3] = HARD
    assert terrain.find_loose([(1, 1)], 100) == []


def test_big_chunks_stay_hanging_over_the_limit() -> None:
    rows = [".#####....", ".#####....", "..........", "##########"]
    assert loose(rows, [(1, 0)], limit=5) == []
    assert loose(rows, [(1, 0)], limit=10) == [10]


def test_carving_records_craters_for_the_world() -> None:
    terrain = Terrain.from_rows(["#####", "#####"])
    terrain.carve_circle(2, 1, 1)
    assert terrain.craters == [(2, 1, 1)]
