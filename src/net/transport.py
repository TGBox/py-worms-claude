"""Connections for the LAN game: TCP sockets and an in-memory pair for tests and `net-sim`.

Everything is non-blocking and polled once per frame from the game loop, so there are no
threads and no locks (deviation from B.6.1, see the decision log of phase 15).
"""

import collections
import socket
import time
from collections.abc import Callable
from typing import Any, Protocol

from src.net.protocol import Decoder, ProtocolError, encode

RECV_CHUNK = 65536


class Connection(Protocol):
    closed: bool
    error: str  # why the connection closed ("" = closed normally)

    def send(self, message: dict[str, Any]) -> None: ...

    def poll(self) -> list[dict[str, Any]]: ...

    def close(self) -> None: ...


class SocketConnection:
    """One TCP connection; `poll` flushes pending output and returns complete messages."""

    def __init__(self, sock: socket.socket, peer: str = "") -> None:
        sock.setblocking(False)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        self.sock = sock
        self.peer = peer
        self.closed = False
        self.error = ""
        self._out = bytearray()
        self._decoder = Decoder()

    def send(self, message: dict[str, Any]) -> None:
        if not self.closed:
            self._out += encode(message)
            self._flush()

    def _flush(self) -> None:
        while self._out and not self.closed:
            try:
                sent = self.sock.send(self._out)
            except (BlockingIOError, InterruptedError):
                return
            except OSError as error:
                self._fail(f"Verbindung unterbrochen ({error.strerror or error}).")
                return
            del self._out[:sent]

    def poll(self) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        if self.closed:
            return messages
        self._flush()
        while not self.closed:
            try:
                data = self.sock.recv(RECV_CHUNK)
            except (BlockingIOError, InterruptedError):
                break
            except OSError as error:
                self._fail(f"Verbindung unterbrochen ({error.strerror or error}).")
                break
            if not data:
                self._fail("")
                break
            try:
                messages += self._decoder.feed(data)
            except ProtocolError as error:
                self._fail(str(error))
        return messages

    def _fail(self, error: str) -> None:
        self.error = error
        self.close()

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            self.sock.close()
        except OSError:
            pass


def listen(port: int, host: str = "") -> socket.socket:
    """Open the host's listening socket (raises OSError, e.g. when the port is taken)."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host, port))
    server.listen(8)
    server.setblocking(False)
    return server


def accept_all(server: socket.socket) -> list[SocketConnection]:
    accepted = []
    while True:
        try:
            sock, address = server.accept()
        except (BlockingIOError, InterruptedError):
            return accepted
        except OSError:
            return accepted
        accepted.append(SocketConnection(sock, f"{address[0]}:{address[1]}"))


def connect(host: str, port: int, timeout: float = 3.0) -> SocketConnection:
    """Connect to a host (blocking up to `timeout`); raises OSError with the reason."""
    sock = socket.create_connection((host, port), timeout=timeout)
    return SocketConnection(sock, f"{host}:{port}")


class MemoryConnection:
    """One end of an in-memory pair. Messages arrive after `latency` seconds of `clock`."""

    def __init__(self, clock: Callable[[], float], latency: float) -> None:
        self.clock = clock
        self.latency = latency
        self.closed = False
        self.error = ""
        self.inbox: collections.deque[tuple[float, bytes]] = collections.deque()
        self.other: MemoryConnection | None = None
        self._decoder = Decoder()

    def send(self, message: dict[str, Any]) -> None:
        if self.closed or self.other is None or self.other.closed:
            return
        self.other.inbox.append((self.clock() + self.latency, encode(message)))

    def poll(self) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        now = self.clock()
        while self.inbox and self.inbox[0][0] <= now:
            messages += self._decoder.feed(self.inbox.popleft()[1])
        if not messages and not self.inbox and self.other is not None and self.other.closed:
            self.closed = True
        return messages

    def close(self) -> None:
        self.closed = True


def memory_pair(
    clock: Callable[[], float] = time.monotonic, latency: float = 0.0
) -> tuple[MemoryConnection, MemoryConnection]:
    first, second = MemoryConnection(clock, latency), MemoryConnection(clock, latency)
    first.other, second.other = second, first
    return first, second
