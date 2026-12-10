"""Determinism across machines (plan 3b.6, ADR-0010).

A fixed AI match must end in exactly the same state on every operating system and with both
physics backends. The expected checksum was recorded on Linux (CPython 3.13); CI runs this test
on Windows and Linux. If it fails on one system only, some simulation code uses platform maths
(`math.sin` & co.) instead of `src.core.dmath`.
"""

import functools

from src.core import native
from src.core.ai import AIController
from src.core.constants import SIM_DT
from src.core.mapgen import generate_terrain
from src.core.match import Match, Phase, TeamConfig
from src.core.record import MatchRecord, state_crc
from src.core.scheme import GameScheme

SEED = 2026
TURNS = 12
EXPECTED = "772ae659"  # update on purpose after balance/physics changes


@functools.cache
def golden_match() -> Match:
    scheme = GameScheme()
    scheme.worms.count = 2
    scheme.crates.chance = 0.6
    configs = [TeamConfig(f"T{i}", (i * 60, 0, 0), True) for i in range(3)]
    match = Match.create(configs, generate_terrain(2000, 1000, 930, SEED), SEED, scheme)
    ai = AIController(match)
    ai.think_steps = 1_000_000
    for _ in range(int(TURNS * 60 / SIM_DT)):
        ai.update(SIM_DT)
        match.update(SIM_DT)
        if match.turn_number > TURNS or match.phase == Phase.GAME_OVER:
            break
    return match


def test_golden_match_checksum_on_every_platform() -> None:
    match = golden_match()
    assert match.turn_number > 6 or match.phase == Phase.GAME_OVER
    assert state_crc(match) == EXPECTED


def test_record_replays_to_the_same_checksum() -> None:
    match = golden_match()
    record = MatchRecord.from_match(match, "Zufällig")
    terrain = generate_terrain(2000, 1000, 930, SEED)
    replayed = MatchRecord.from_dict(record.to_dict()).replay(terrain)
    assert state_crc(replayed) == record.checksum
    if native.available():
        with native.disabled():  # the Python backend reaches the same state from the log
            terrain = generate_terrain(2000, 1000, 930, SEED)
            assert state_crc(record.replay(terrain)) == record.checksum
