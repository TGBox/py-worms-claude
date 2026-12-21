"""LAN protocol (plan 2, B.6.2): JSON lines, one message per line.

Every message is a dict with the kind in "t" and the fields listed in `FIELDS`. Messages are
checked on both ends, so a broken or foreign peer produces a `ProtocolError` (German text for
the player) instead of a crash deep in the game.
"""

import json
from typing import Any

PROTOCOL_VERSION = 1
GAME_PORT = 47820
DISCOVERY_PORT = 47821
MAX_LINE = 8 * 1024 * 1024  # a rejoin sends the whole match record
MAX_PLAYERS = 4  # computers per game, the host included (plan 2, C.3.6)
HOST_ID = 0  # player id of the host; AI teams and dropped players are driven by it
FRAME_EVERY = 3  # ticks between two frames of the driving peer (20 per second)
PING_INTERVAL = 2.0
TIMEOUT = 10.0

FIELDS: dict[str, tuple[str, ...]] = {
    # client -> host
    "hello": ("protocol", "game_version", "kernel", "mods_hash", "player_name"),
    "ready": ("team", "ready"),
    # host -> client
    "welcome": ("player_id",),
    "reject": ("reason",),
    "lobby": ("players", "teams", "map", "scheme"),
    "start": ("game", "partial", "confirmed", "dropped"),
    "desync": ("turn",),
    "dropped": ("dropped",),
    # both directions (frames of the driving peer are relayed by the host)
    "frame": ("turn", "upto", "commands"),
    "turn_end": ("turn", "checksum"),
    "ping": (),
    "pong": (),
    "bye": (),
    # LAN discovery (UDP, plan 15.3)
    "announce": ("name", "port", "players", "slots", "game_version", "started"),
}


class ProtocolError(Exception):
    """A message that cannot be understood (German text for the player)."""


def make(kind: str, **fields: Any) -> dict[str, Any]:
    message = {"t": kind, **fields}
    validate(message)
    return message


def validate(message: Any) -> dict[str, Any]:
    if not isinstance(message, dict):
        raise ProtocolError("Ungültige Nachricht im Netzwerk.")
    kind = message.get("t")
    if kind not in FIELDS:
        raise ProtocolError(f"Unbekannte Nachricht im Netzwerk: {kind!r}")
    missing = [name for name in FIELDS[kind] if name not in message]
    if missing:
        raise ProtocolError(f"Nachricht '{kind}' unvollständig: {', '.join(missing)} fehlt.")
    return message


def encode(message: dict[str, Any]) -> bytes:
    validate(message)
    text = json.dumps(message, separators=(",", ":"), ensure_ascii=False)
    return text.encode("utf-8") + b"\n"


def decode(line: bytes) -> dict[str, Any]:
    try:
        return validate(json.loads(line.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ProtocolError("Unlesbare Nachricht im Netzwerk.") from error


class Decoder:
    """Collects bytes from a stream and returns the complete messages."""

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list[dict[str, Any]]:
        self._buffer += data
        messages = []
        while True:
            end = self._buffer.find(b"\n")
            if end < 0:
                break
            line = bytes(self._buffer[:end])
            del self._buffer[: end + 1]
            if line.strip():
                messages.append(decode(line))
        if len(self._buffer) > MAX_LINE:
            raise ProtocolError("Nachricht im Netzwerk ist zu groß.")
        return messages


def compatibility_problem(hello: dict[str, Any], game_version: str, mods_hash: str) -> str:
    """Why a joining computer cannot play with us ("" = it can)."""
    if hello["protocol"] != PROTOCOL_VERSION:
        return "Andere Netzwerk-Version – bitte beide dieselbe Spielversion verwenden."
    if hello["game_version"] != game_version:
        return (
            f"Andere Spielversion ({hello['game_version']}, Gastgeber {game_version}) – "
            "bitte beide dieselbe Version verwenden."
        )
    if hello["mods_hash"] != mods_hash:
        return "Andere Mods aktiv – alle Rechner brauchen dieselben Mods (Werkstatt → Mods)."
    return ""
