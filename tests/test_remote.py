"""Phase 5b: remote matches by turn files."""

from pathlib import Path

import pytest

from src.core import persistence
from src.core.ai import AIController
from src.core.constants import SIM_DT
from src.core.mapgen import generate_terrain
from src.core.match import Match, Phase, TeamConfig, replay
from src.core.record import state_crc
from src.core.remote import (
    RemoteError,
    RemoteGame,
    Session,
    game_path,
    list_games,
    my_player,
    open_game,
    record_turn,
    remember_player,
)
from src.core.scheme import GameScheme

SEED = 77


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv(persistence.DATA_DIR_ENV, str(tmp_path / "data"))
    return tmp_path / "data"


def terrain():  # type: ignore[no-untyped-def]
    return generate_terrain(2000, 1000, 930, SEED)


def new_game() -> RemoteGame:
    scheme = GameScheme()
    scheme.worms.count = 2
    configs = [TeamConfig("Anna", (200, 0, 0), True), TeamConfig("Ben", (0, 0, 200), True)]
    return RemoteGame.new(SEED, "Zufällig", scheme, configs, owners=[0, 1], game_version="test")


def play_my_turns(session: Session) -> None:
    """Let the AI play the local player's turns (stands in for the human)."""
    ai = AIController(session.match)
    ai.think_steps = 1_000_000
    match = session.match
    while session.my_turn:
        for _ in range(int(120 / SIM_DT)):
            ai.update(SIM_DT)
            match.update(SIM_DT)
            if session.turn_over:
                break
        record_turn(session)


def test_ten_turns_by_files_equal_hotseat(tmp_path: Path) -> None:
    game = new_game()
    session = open_game(game, 0, terrain())
    path = tmp_path / "partie.wurmzug"
    turns = 0
    while turns < 10 and session.match.phase != Phase.GAME_OVER:
        play_my_turns(session)  # this player's turn(s)
        session.game.save(path)
        turns = len(session.game.turns)
        other = 1 - session.me
        session = open_game(RemoteGame.load(path), other, terrain())  # the other computer
    assert len(session.game.turns) >= 10 or session.match.phase == Phase.GAME_OVER
    # Hotseat: the same commands in one continuous match.
    hotseat = Match.create(game.configs(), terrain(), SEED, game.game_scheme())
    replay(hotseat, list(session.match.log), session.match.tick, SIM_DT)
    assert state_crc(hotseat) == state_crc(session.match)


def test_manipulated_file_is_detected(tmp_path: Path) -> None:
    game = new_game()
    session = open_game(game, 0, terrain())
    play_my_turns(session)
    data = session.game.to_dict()
    turn = data["turns"][0]
    for entry in turn["commands"]:
        if entry[1] == "aim":
            entry[2] = [entry[2][0] + 0.3]
            break
    else:
        turn["commands"].insert(0, [0, "move", [1, SIM_DT], 30])
    with pytest.raises(RemoteError, match="Abweichung in Zug 1"):
        open_game(RemoteGame.from_dict(data), 1, terrain())


def test_file_stays_small_and_lists() -> None:
    game = new_game()
    session = open_game(game, 0, terrain())
    while len(session.game.turns) < 30 and session.match.phase != Phase.GAME_OVER:
        session.me = session.game.owner(session.match.team_index)
        play_my_turns(session)
    path = session.game.save(game_path(session.game))
    assert path.stat().st_size < 100_000
    remember_player(game, 0)
    assert my_player(game) == 0
    assert [g.game_id for _, g in list_games()] == [game.game_id]


def test_not_a_turn_file(tmp_path: Path) -> None:
    path = tmp_path / "x.wurmzug"
    path.write_text('{"version": 1, "kind": "scheme"}', encoding="utf-8")
    with pytest.raises(RemoteError):
        RemoteGame.load(path)
