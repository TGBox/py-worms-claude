"""Plan 2, phase 13: loose terrain chunks fall down (ASCII maps, physics, replays)."""

from src.core import native
from src.core.scheme import GameScheme
from src.core.terrain import HARD, Terrain
from src.core.world import World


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


# ------------------------------------------------------------------ world (13.4)
def collapse_world(mode: str = "voll") -> World:
    scheme = GameScheme()
    scheme.terrain.water_level = 380
    scheme.terrain.collapse = mode
    scheme.crates.chance = 0.0
    terrain = Terrain(400, 400)
    for x in range(400):
        terrain.fill_column(x, 300)
    for y in range(150, 170):  # a ledge held by a thin neck to the left
        for x in range(100, 220):
            terrain.data[y * 400 + x] = 1
    for y in range(150, 300):  # the pillar under the left end
        for x in range(90, 104):
            terrain.data[y * 400 + x] = 1
    return World(terrain, scheme)


def settle(world, seconds: float = 4.0) -> None:  # type: ignore[no-untyped-def]
    for _ in range(int(seconds * 60)):
        world.update(1 / 60)


def test_cut_ledge_falls_and_lands_on_the_ground() -> None:
    from src.core.events import ChunkLanded, ChunkLoosened

    world = collapse_world()
    events: list[object] = []
    world.bus.subscribe(ChunkLoosened, events.append)
    world.bus.subscribe(ChunkLanded, events.append)
    world.terrain.carve_circle(110, 160, 14)  # cut the neck above the pillar
    solid = world.terrain.solid_count()
    world.update(1 / 60)
    assert len(world.chunks) == 1 and not world.is_settled()
    settle(world)
    assert not world.chunks and world.is_settled()
    assert [type(e).__name__ for e in events] == ["ChunkLoosened", "ChunkLanded"]
    landed = events[1]
    assert landed.y > 200  # type: ignore[attr-defined]
    assert world.terrain.solid_count() == solid  # every cell is back in the grid


def test_collapse_off_keeps_overhangs() -> None:
    world = collapse_world("aus")
    world.terrain.carve_circle(110, 160, 14)
    world.update(1 / 60)
    assert not world.chunks


def test_small_collapse_keeps_big_chunks_hanging() -> None:
    world = collapse_world("klein")  # the ledge has about 2000 px: still falls
    world.terrain.carve_circle(110, 160, 14)
    world.update(1 / 60)
    assert len(world.chunks) == 1
    assert world.chunks[0].pixels <= 2500


def test_falling_chunk_hurts_and_pushes_a_worm() -> None:
    from src.core.constants import WORM_RADIUS
    from src.core.entities import Worm

    world = collapse_world()
    worm = world.add_worm(Worm("W", 0, x=180, y=300 - WORM_RADIUS - 1, grounded=True))
    world.terrain.carve_circle(110, 160, 14)
    settle(world)
    assert worm.hp < 100
    assert not world.terrain.circle_collides(worm.x, worm.y, WORM_RADIUS)  # not buried


def test_chunk_in_the_water_disappears() -> None:
    world = collapse_world()
    for x in range(120, 260):  # open a hole down to the water under the ledge
        for y in range(300, 400):
            world.terrain.data[y * 400 + x] = 0
    world.terrain.carve_circle(110, 160, 14)
    settle(world, 6.0)
    assert not world.chunks


def test_renderer_draws_the_falling_chunk_and_keeps_its_texture() -> None:
    """13.5: a falling chunk is drawn as a picture; after landing its texels moved along."""
    import os

    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame

    from src.core.entities import Worm
    from src.core.events import ChunkLanded
    from src.core.match import Match, Team
    from src.core.rng import RngStreams
    from src.render.camera import Camera
    from src.render.effects import Effects
    from src.render.terrain_view import TerrainView
    from src.render.themes import theme
    from src.render.world_renderer import WorldRenderer

    pygame.init()
    world = collapse_world()
    world.add_worm(Worm("A", 0, x=330, y=292, grounded=True))
    world.add_worm(Worm("B", 1, x=360, y=292, grounded=True))
    teams = [Team(f"T{t}", (200, 0, 0), False, [world.worms[t]]) for t in range(2)]
    match = Match(world, teams, RngStreams(1))
    view = TerrainView(world.terrain, None, 1, theme("erde"))
    renderer = WorldRenderer(match, view, (400, 400))
    camera = Camera(400, 400, 400, 400)
    effects = Effects(1, 1.0)
    canvas = pygame.Surface((400, 400))
    cut_texel = bytes(view._texture[(160 * 400 + 200) * 4 : (160 * 400 + 200) * 4 + 4])
    world.terrain.carve_circle(110, 160, 14)
    landed: list[ChunkLanded] = []
    world.bus.subscribe(ChunkLanded, landed.append)
    drawn = False
    for _ in range(240):
        world.update(1 / 60)
        for event in world.bus.drain():
            effects.spawn(event)
        renderer.draw(canvas, camera, effects, 1 / 60)
        drawn = drawn or bool(renderer._chunk_pictures)
    assert drawn and landed and not renderer._chunk_pictures
    event = landed[0]
    x, y = event.x + (200 - event.chunk.origin_x), event.y + (160 - event.chunk.origin_y)
    moved = bytes(view._texture[(y * 400 + x) * 4 : (y * 400 + x) * 4 + 4])
    assert moved == cut_texel  # the piece looks the same where it landed
    assert view.surface.get_at((x, y)).a == 255


def test_erdrutsch_scheme_and_party_rule() -> None:
    from src.core.scheme import load_scheme_by_name

    scheme = load_scheme_by_name("Erdrutsch")
    assert scheme.terrain.collapse == "voll" and "broeselboden" in scheme.rules.party_rules
    world = collapse_world("aus")
    world.collapse_override = "voll"  # what the party rule "Bröselboden" does for a round
    world.terrain.carve_circle(110, 160, 14)
    world.update(1 / 60)
    assert len(world.chunks) == 1


def test_expert_ai_knows_where_the_ground_falls_away() -> None:
    """13.7: a crater below the enemy on the ledge would cut it loose; nothing is changed."""
    from src.core.ai import collapse_spots
    from src.core.constants import WORM_RADIUS
    from src.core.entities import Worm

    world = collapse_world()
    enemy = world.add_worm(Worm("E", 1, x=200, y=150 - WORM_RADIUS - 1, grounded=True))
    before = bytes(world.terrain.data)
    spots = collapse_spots(world, [enemy])
    assert spots
    assert bytes(world.terrain.data) == before and not world.terrain.carved
    world.scheme.terrain.collapse = "aus"
    assert collapse_spots(world, [enemy]) == []


def test_replay_with_collapse_is_identical_on_both_backends() -> None:
    """13.8: an AI match with "Erdrutsch: Voll" replays exactly from its command log."""
    from src.core.ai import AIController
    from src.core.mapgen import generate_terrain
    from src.core.match import Match, TeamConfig, replay
    from src.core.record import state_crc

    def make() -> Match:
        scheme = GameScheme()
        scheme.worms.count = 2
        scheme.terrain.collapse = "voll"
        configs = [TeamConfig("A", (1, 1, 1), True), TeamConfig("B", (2, 2, 2), True)]
        terrain = generate_terrain(2000, 1000, 930, 31, caves=10, platforms=6)
        return Match.create(configs, terrain, 31, scheme)

    ticks = 60 * 45
    match = make()
    ai = AIController(match)
    ai.think_steps = 1_000_000
    loosened = 0
    for _ in range(ticks):
        ai.update(1 / 60)
        match.update(1 / 60)
        loosened += len(match.world.chunks)
    assert loosened > 0  # the match really had falling chunks
    fresh = replay(make(), match.log, ticks, 1 / 60)
    assert state_crc(fresh) == state_crc(match)
    with native.disabled():
        python = replay(make(), match.log, ticks, 1 / 60)
    assert state_crc(python) == state_crc(match)
