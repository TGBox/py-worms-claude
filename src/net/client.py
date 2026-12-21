"""A computer that joined a LAN game (plan 2, B.6)."""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from src.core.remote import RemoteGame, open_game
from src.core.terrain import Terrain
from src.net import transport
from src.net.lockstep import NetSession, parse_dropped
from src.net.protocol import PING_INTERVAL, PROTOCOL_VERSION, TIMEOUT, ProtocolError, make


@dataclass
class ClientEndpoint:
    conn: transport.Connection
    name: str
    game_version: str
    mods_hash: str
    kernel: str = ""
    clock: Callable[[], float] = time.monotonic
    player_id: int | None = None
    lobby: dict[str, Any] | None = None
    start: dict[str, Any] | None = None  # the start message, until the scene opened the match
    session: NetSession | None = None
    desync_turn: int | None = None
    lost: str = ""  # why the game is over for us ("" = still connected)
    team: int = -1
    ready: bool = False
    _early: list[dict[str, Any]] = field(default_factory=list)
    _last_seen: float = field(default=0.0)
    _last_ping: float = field(default=0.0)

    def __post_init__(self) -> None:
        self._last_seen = self.clock()
        self.conn.send(
            make(
                "hello",
                protocol=PROTOCOL_VERSION,
                game_version=self.game_version,
                kernel=self.kernel,
                mods_hash=self.mods_hash,
                player_name=self.name,
            )
        )

    # ------------------------------------------------------------ lobby
    def choose(self, team: int, ready: bool) -> None:
        self.team, self.ready = team, ready
        self.conn.send(make("ready", team=team, ready=ready))

    def my_teams(self) -> list[int]:
        if self.lobby is None or self.player_id is None:
            return []
        return [i for i, t in enumerate(self.lobby["teams"]) if t["owner"] == self.player_id]

    def free_teams(self) -> list[int]:
        """Human teams we may pick (not taken by another player)."""
        if self.lobby is None:
            return []
        return [
            i
            for i, t in enumerate(self.lobby["teams"])
            if not t["is_ai"] and t["owner"] in (0, self.player_id)
        ]

    def player_name(self, player_id: int) -> str:
        if self.lobby is None:
            return "?"
        return next((p["name"] for p in self.lobby["players"] if p["id"] == player_id), "?")

    # ------------------------------------------------------------ game
    def open_match(self, terrain: Terrain) -> NetSession:
        """Build the match from the start message (replays every finished turn)."""
        assert self.start is not None and self.player_id is not None
        message, self.start = self.start, None
        game = RemoteGame.from_dict(message["game"])
        replayed = open_game(game, self.player_id, terrain)
        session = NetSession(
            game, self.player_id, replayed.match, parse_dropped(message["dropped"])
        )
        session.load_partial(message["partial"], int(message["confirmed"]))
        self.session = session
        early, self._early = self._early, []
        for queued in early:
            self._handle(queued)
        return session

    def publish(self, messages: list[dict[str, Any]]) -> None:
        for message in messages:
            self.conn.send(message)

    def poll(self) -> list[str]:
        notices: list[str] = []
        if self.lost:
            return notices
        now = self.clock()
        try:
            for message in self.conn.poll():
                self._last_seen = now
                notice = self._handle(message)
                if notice:
                    notices.append(notice)
        except ProtocolError as error:
            self.conn.error = str(error)
            self.conn.close()
        if not self.lost and not self.conn.closed and now - self._last_seen > TIMEOUT:
            self.conn.error = "Der Gastgeber antwortet nicht mehr."
            self.conn.close()
        if self.conn.closed and not self.lost:
            self.lost = self.conn.error or "Der Gastgeber hat das Spiel verlassen."
            notices.append(self.lost)
        if now - self._last_ping >= PING_INTERVAL and not self.conn.closed:
            self._last_ping = now
            self.conn.send(make("ping"))
        return notices

    def _handle(self, message: dict[str, Any]) -> str:
        kind = message["t"]
        if kind == "welcome":
            self.player_id = int(message["player_id"])
        elif kind == "reject":
            self.lost = str(message["reason"])
            self.conn.close()
            return self.lost
        elif kind == "lobby":
            self.lobby = message
        elif kind == "start":
            self.start = message
        elif kind in ("frame", "dropped") and self.session is None and self.start is not None:
            self._early.append(message)  # the scene has not opened the match yet
        elif kind == "frame" and self.session is not None:
            self.session.receive_frame(message)
        elif kind == "dropped" and self.session is not None:
            self.session.dropped = parse_dropped(message["dropped"])
        elif kind == "desync":
            self.desync_turn = int(message["turn"])
        elif kind == "ping":
            self.conn.send(make("pong"))
        elif kind == "bye":
            self.lost = "Der Gastgeber hat das Spiel beendet."
            self.conn.close()
            return self.lost
        return ""

    def close(self) -> None:
        self.conn.send(make("bye"))
        self.conn.close()
