"""The host of a LAN game (plan 2, B.6): lobby, relay of frames, checksums, rejoin.

The host owns the listening socket (optional: tests and `net-sim` add in-memory connections).
It keeps the lobby state, assigns teams, starts the match and, during the match, relays every
frame to all other computers, compares the checksums and drives AI teams and players who left.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from src.core.match import Match
from src.core.remote import RemoteGame
from src.net import transport
from src.net.lockstep import GONE, NetSession, start_message
from src.net.protocol import (
    HOST_ID,
    MAX_PLAYERS,
    PING_INTERVAL,
    TIMEOUT,
    ProtocolError,
    compatibility_problem,
    make,
)


@dataclass
class Player:
    id: int
    name: str
    conn: transport.Connection | None  # None: the host itself
    ready: bool = False
    last_seen: float = 0.0


@dataclass
class Waiting:
    conn: transport.Connection
    since: float


@dataclass
class HostEndpoint:
    name: str
    game_version: str
    mods_hash: str
    setup: RemoteGame  # teams, scheme, map and seed of the lobby (owners change in the lobby)
    scheme_name: str = ""
    clock: Callable[[], float] = time.monotonic
    server: Any = None  # listening socket (None: only added connections)
    players: dict[int, Player] = field(default_factory=dict)
    waiting: list[Waiting] = field(default_factory=list)
    session: NetSession | None = None
    desync_turn: int | None = None
    terrain_crc: int | None = None
    lost: str = ""  # hosts do not lose their game
    checksums: dict[int, dict[int, str]] = field(default_factory=dict)  # turn -> player -> crc
    _next_id: int = 1
    _last_ping: float = 0.0

    def __post_init__(self) -> None:
        self.players[HOST_ID] = Player(HOST_ID, self.name, None, True, self.clock())

    # ------------------------------------------------------------ lobby
    @property
    def clients(self) -> list[Player]:
        return [p for p in self.players.values() if p.conn is not None]

    @property
    def started(self) -> bool:
        return self.session is not None

    def add_connection(self, conn: transport.Connection) -> None:
        self.waiting.append(Waiting(conn, self.clock()))

    def lobby_message(self) -> dict[str, Any]:
        players = [
            {
                "id": p.id,
                "name": p.name,
                "ready": p.ready,
                "online": p.conn is not None or p.id == 0,
            }
            for p in sorted(self.players.values(), key=lambda p: p.id)
        ]
        teams = [
            {"name": t["name"], "color": t["color"], "is_ai": t["is_ai"], "owner": t["owner"]}
            for t in self.setup.teams
        ]
        return make(
            "lobby", players=players, teams=teams, map=self.setup.map_name, scheme=self.scheme_name
        )

    def broadcast_lobby(self) -> None:
        self.send_all(self.lobby_message())

    def human_teams(self) -> list[int]:
        return [i for i, t in enumerate(self.setup.teams) if not t["is_ai"]]

    def set_owner(self, team: int, player_id: int) -> None:
        if self.started or self.setup.teams[team]["is_ai"] or player_id not in self.players:
            return
        self.setup.teams[team]["owner"] = player_id
        self.broadcast_lobby()

    def cycle_owner(self, team: int, direction: int) -> None:
        ids = sorted(self.players)
        owner = int(self.setup.teams[team]["owner"])
        index = ids.index(owner) if owner in ids else 0
        self.set_owner(team, ids[(index + direction) % len(ids)])

    def owner_name(self, owner: int) -> str:
        player = self.players.get(owner)
        return player.name if player else "?"

    def can_start(self) -> bool:
        clients = [p for p in self.clients if not p.conn.closed]  # type: ignore[union-attr]
        return bool(clients) and all(p.ready for p in clients) and not self.started

    def start_problem(self) -> str:
        if not self.clients:
            return "Warte auf Mitspieler im Netzwerk …"
        unready = [p.name for p in self.clients if not p.ready]
        if unready:
            return f"Noch nicht bereit: {', '.join(unready)}"
        return ""

    def start(self, match: Match, terrain_crc: int | None = None) -> NetSession:
        """Start the match prepared from `self.setup` (the scene creates it from the map).

        `terrain_crc` lets the clients check that their copy of the map is the same.
        """
        self.session = NetSession(self.setup, HOST_ID, match)
        self.terrain_crc = terrain_crc
        self.send_all(self._start_message())
        return self.session

    def _start_message(self) -> dict[str, Any]:
        assert self.session is not None
        message = start_message(self.session)
        if self.terrain_crc is not None:
            message["terrain_crc"] = self.terrain_crc
        return message

    # ------------------------------------------------------------ traffic
    def send_all(self, message: dict[str, Any], except_id: int | None = None) -> None:
        for player in self.clients:
            if player.id != except_id and player.conn is not None:
                player.conn.send(message)

    def publish(self, messages: list[dict[str, Any]]) -> None:
        """Messages of our own session (frames we drove, our checksums)."""
        for message in messages:
            if message["t"] == "frame":
                self.send_all(message)
            elif message["t"] == "turn_end":
                self._checksum(HOST_ID, message)

    def poll(self) -> list[str]:
        """Accept, read and answer; returns notices for the player (German)."""
        notices: list[str] = []
        now = self.clock()
        if self.server is not None:
            for conn in transport.accept_all(self.server):
                self.add_connection(conn)
        for waiting in list(self.waiting):
            try:
                messages = waiting.conn.poll()
            except ProtocolError:
                messages = []
                waiting.conn.close()
            hello = next((m for m in messages if m["t"] == "hello"), None)
            if hello is not None:
                self.waiting.remove(waiting)
                notice = self._welcome(waiting.conn, hello)
                if notice:
                    notices.append(notice)
            elif waiting.conn.closed or now - waiting.since > TIMEOUT:
                waiting.conn.close()
                self.waiting.remove(waiting)
        for player in list(self.clients):
            conn = player.conn
            assert conn is not None
            try:
                for message in conn.poll():
                    player.last_seen = now
                    self._handle(player, message)
            except ProtocolError as error:
                conn.error = str(error)
                conn.close()
            if not conn.closed and now - player.last_seen > TIMEOUT:
                conn.error = "Keine Antwort mehr."
                conn.close()
            if conn.closed:
                notices.append(self._leave(player))
        if now - self._last_ping >= PING_INTERVAL:
            self._last_ping = now
            self.send_all(make("ping"))
        return notices

    def _welcome(self, conn: transport.Connection, hello: dict[str, Any]) -> str:
        problem = compatibility_problem(hello, self.game_version, self.mods_hash)
        name = str(hello["player_name"])[:20] or "Spieler"
        returning = None
        if self.started and self.session is not None:
            returning = next(
                (
                    p
                    for p in self.players.values()
                    if p.conn is None and p.id != HOST_ID and p.name == name
                ),
                None,
            )
            if returning is None and not problem:
                problem = (
                    "Das Spiel läuft schon – nur Spieler, die es verlassen haben, können zurück."
                )
        elif len(self.players) >= MAX_PLAYERS and not problem:
            problem = f"Das Spiel ist voll ({MAX_PLAYERS} Rechner)."
        if problem:
            conn.send(make("reject", reason=problem))
            conn.close()
            return ""
        if returning is not None and self.session is not None:
            returning.conn = conn
            returning.last_seen = self.clock()
            session = self.session
            session.dropped[returning.id] = session.match.turn_number + 1
            conn.send(make("welcome", player_id=returning.id))
            conn.send(self._start_message())
            self.send_all(self._dropped_message(), except_id=returning.id)
            return f"{name} ist zurück und spielt ab dem nächsten Zug wieder selbst."
        player = Player(self._next_id, self._unique(name), conn, False, self.clock())
        self._next_id += 1
        self.players[player.id] = player
        conn.send(make("welcome", player_id=player.id))
        self.broadcast_lobby()
        return f"{player.name} ist beigetreten."

    def _unique(self, name: str) -> str:
        taken = {p.name for p in self.players.values()}
        candidate, number = name, 2
        while candidate in taken:
            candidate, number = f"{name} {number}", number + 1
        return candidate

    def _dropped_message(self) -> dict[str, Any]:
        assert self.session is not None
        return make("dropped", dropped={str(k): v for k, v in self.session.dropped.items()})

    def _leave(self, player: Player) -> str:
        reason = player.conn.error if player.conn is not None else ""
        player.conn = None
        if not self.started or self.session is None:
            del self.players[player.id]
            for team in self.setup.teams:
                if int(team["owner"]) == player.id:
                    team["owner"] = HOST_ID
            self.broadcast_lobby()
            return f"{player.name} hat das Spiel verlassen."
        self.session.dropped[player.id] = GONE
        self.send_all(self._dropped_message())
        extra = f" ({reason})" if reason else ""
        return f"{player.name} ist weg{extra} – die KI übernimmt sein Team."

    def _handle(self, player: Player, message: dict[str, Any]) -> None:
        kind = message["t"]
        if kind == "ping":
            player.conn.send(make("pong"))  # type: ignore[union-attr]
        elif kind == "ready" and not self.started:
            self._ready(player, int(message["team"]), bool(message["ready"]))
        elif kind == "frame" and self.session is not None:
            self.session.receive_frame(message)
            self.send_all(message, except_id=player.id)
        elif kind == "turn_end" and self.session is not None:
            self._checksum(player.id, message)
        elif kind == "bye":
            player.conn.close()  # type: ignore[union-attr]

    def _ready(self, player: Player, team: int, ready: bool) -> None:
        for index, entry in enumerate(self.setup.teams):
            if int(entry["owner"]) == player.id and index != team:
                entry["owner"] = HOST_ID
        if 0 <= team < len(self.setup.teams) and not self.setup.teams[team]["is_ai"]:
            owner = int(self.setup.teams[team]["owner"])
            if owner in (HOST_ID, player.id):
                self.setup.teams[team]["owner"] = player.id
        player.ready = ready
        self.broadcast_lobby()

    def _checksum(self, player_id: int, message: dict[str, Any]) -> None:
        turn, checksum = int(message["turn"]), str(message["checksum"])
        known = self.checksums.setdefault(turn, {})
        known[player_id] = checksum
        own = known.get(HOST_ID)
        if own is None:
            return
        if any(value != own for value in known.values()) and self.desync_turn is None:
            self.desync_turn = turn
            self.send_all(make("desync", turn=turn))
        for old in [t for t in self.checksums if t < turn - 20]:
            del self.checksums[old]

    def close(self) -> None:
        self.send_all(make("bye"))
        for player in self.clients:
            if player.conn is not None:
                player.conn.close()
        for waiting in self.waiting:
            waiting.conn.close()
        if self.server is not None:
            try:
                self.server.close()
            except OSError:
                pass
