"""Find LAN games (plan 2, 15.3): the host announces itself by UDP broadcast once a second.

Both sides are best effort: without a network (or with a firewall that blocks UDP) the list
simply stays empty and the player types the host's address instead.
"""

import json
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from src.net.protocol import DISCOVERY_PORT, ProtocolError, encode, make, validate

ANNOUNCE_EVERY = 1.0
FORGET_AFTER = 3.5


@dataclass
class FoundGame:
    address: str  # IP of the host
    port: int
    name: str
    players: int
    slots: int
    game_version: str
    started: bool
    seen: float


class Announcer:
    """Host side: broadcasts `announce` messages while the lobby (or game) is open."""

    def __init__(
        self,
        port: int = DISCOVERY_PORT,
        clock: Callable[[], float] = time.monotonic,
        target: str = "<broadcast>",
    ) -> None:
        self.port = port
        self.clock = clock
        self.target = target
        self._last = -ANNOUNCE_EVERY
        self.sock: socket.socket | None = None
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            self.sock.setblocking(False)
        except OSError:
            self.sock = None

    def update(self, info: dict[str, Any]) -> None:
        """Call every frame; sends at most once per second. `info`: announce fields."""
        now = self.clock()
        if self.sock is None or now - self._last < ANNOUNCE_EVERY:
            return
        self._last = now
        try:
            self.sock.sendto(encode(make("announce", **info)), (self.target, self.port))
        except OSError:
            pass  # no network right now: try again in a second

    def close(self) -> None:
        if self.sock is not None:
            self.sock.close()
            self.sock = None


@dataclass
class Listener:
    """Client side: collects the announcements of the last few seconds."""

    port: int = DISCOVERY_PORT
    clock: Callable[[], float] = time.monotonic
    found: dict[tuple[str, int], FoundGame] = field(default_factory=dict)
    sock: socket.socket | None = None
    error: str = ""

    def __post_init__(self) -> None:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if hasattr(socket, "SO_REUSEPORT"):
                try:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
                except OSError:
                    pass
            sock.bind(("", self.port))
            sock.setblocking(False)
            self.sock = sock
        except OSError as error:
            self.error = f"Suche im Netzwerk nicht möglich ({error.strerror or error})."

    def poll(self) -> list[FoundGame]:
        now = self.clock()
        while self.sock is not None:
            try:
                data, (address, _port) = self.sock.recvfrom(4096)
            except (BlockingIOError, InterruptedError):
                break
            except OSError:
                break
            game = parse_announce(data, address, now)
            if game is not None:
                self.found[(game.address, game.port)] = game
        for key in [k for k, g in self.found.items() if now - g.seen > FORGET_AFTER]:
            del self.found[key]
        return sorted(self.found.values(), key=lambda g: (g.name, g.address))

    def close(self) -> None:
        if self.sock is not None:
            self.sock.close()
            self.sock = None


def parse_announce(data: bytes, address: str, now: float) -> FoundGame | None:
    try:
        message = validate(json.loads(data.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError, ProtocolError):
        return None
    if message["t"] != "announce":
        return None
    try:
        return FoundGame(
            address,
            int(message["port"]),
            str(message["name"])[:24],
            int(message["players"]),
            int(message["slots"]),
            str(message["game_version"]),
            bool(message["started"]),
            now,
        )
    except (TypeError, ValueError):
        return None
