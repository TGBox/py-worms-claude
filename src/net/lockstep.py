"""Lockstep over the recorded match commands (plan 2, B.6.3). No sockets, no pygame.

Every computer simulates the whole match. Per turn exactly one computer *drives*: the owner of
the active team, or the host for AI teams and for players who left. The driver simulates at
once and sends its commands in frames ("all commands before tick `upto`"). Everybody else
*follows*: it applies the received commands at their tick and may only simulate ticks that are
confirmed by a frame. At the end of every turn each computer records the turn (as in a turn
file) and reports its checksum to the host, which detects a desync.
"""

from dataclasses import dataclass, field
from typing import Any

from src.core.match import COMMANDS, Command, Match, Phase
from src.core.remote import RemoteGame, Session, TurnEntry, _pack, _unpack, record_turn
from src.net.protocol import FRAME_EVERY, HOST_ID, ProtocolError, make

GONE = -1  # resume turn of a player who is still away


@dataclass
class NetSession:
    game: RemoteGame
    me: int
    match: Match
    # owner -> first turn they drive again (GONE: still away); their teams are AI meanwhile
    dropped: dict[int, int] = field(default_factory=dict)
    pending: dict[int, list[Command]] = field(default_factory=dict)  # absolute tick -> commands
    confirmed: int = 0  # ticks below this are known from the driver's frames
    sent_log: int = 0  # match.log entries already sent (or received from others)
    last_frame: int = 0  # tick of the last frame we sent
    local: Session = field(init=False)
    turn_ended: TurnEntry | None = None  # set for one step after a turn was recorded
    _final_recorded: bool = False

    def __post_init__(self) -> None:
        self.local = Session(self.game, self.me, self.match)
        self.local.mark_turn_start()
        self.sent_log = len(self.match.log)
        self.last_frame = self.match.tick
        self.confirmed = max(self.confirmed, self.match.tick)

    # ------------------------------------------------------------ roles
    def is_away(self, owner: int, turn: int | None = None) -> bool:
        if owner not in self.dropped:
            return False
        resume = self.dropped[owner]
        turn = self.match.turn_number if turn is None else turn
        return resume == GONE or turn < resume

    def driver(self, team_index: int | None = None, turn: int | None = None) -> int:
        """Player id of the computer that steers this team (in the given turn)."""
        index = self.match.team_index if team_index is None else team_index
        owner = self.game.owner(index)
        if self.game.teams[index]["is_ai"] or self.is_away(owner, turn):
            return HOST_ID
        return owner

    @property
    def over(self) -> bool:
        return self.match.phase == Phase.GAME_OVER

    @property
    def following(self) -> bool:
        """Known commands of another computer are still waiting to be simulated."""
        return self.match.tick < self.confirmed

    @property
    def drives(self) -> bool:
        """This computer steers the current turn right now (input or AI allowed)."""
        return not self.over and not self.following and self.driver() == self.me

    @property
    def ai_steers(self) -> bool:
        """The host's AI steers the current turn (AI team or a player who left)."""
        if not self.drives or self.me != HOST_ID:
            return False
        index = self.match.team_index
        return bool(self.game.teams[index]["is_ai"]) or self.is_away(self.game.owner(index))

    @property
    def human_steers(self) -> bool:
        return self.drives and not self.ai_steers

    def can_step(self) -> bool:
        if self.over:
            return False
        return self.following or self.driver() == self.me

    @property
    def behind(self) -> int:
        return max(0, self.confirmed - self.match.tick)

    # ------------------------------------------------------------ stepping
    def before_step(self) -> None:
        """Apply the driver's commands for this tick (call right before `match.update`)."""
        if not self.following:
            return
        for command in self.pending.pop(self.match.tick, ()):
            self.match.apply(command)
        self.sent_log = len(self.match.log)  # received commands are not sent again

    def after_step(self, drove: bool) -> list[dict[str, Any]]:
        """Messages to send after one simulated tick. `drove`: we drove this tick."""
        out: list[dict[str, Any]] = []
        match = self.match
        self.turn_ended = None
        turn_over = self.local.turn_over
        if drove and (turn_over or match.tick - self.last_frame >= FRAME_EVERY):
            out.append(self.frame())
        if turn_over and not self._final_recorded:
            entry = record_turn(self.local)
            self._final_recorded = self.over  # at game over the last turn is recorded once
            self.turn_ended = entry
            out.append(make("turn_end", turn=entry.number, checksum=entry.checksum_after))
        return out

    def flush(self) -> list[dict[str, Any]]:
        """A frame with commands entered between steps (e.g. while paused); [] if none."""
        if self.drives and len(self.match.log) > self.sent_log:
            return [self.frame()]
        return []

    def frame(self) -> dict[str, Any]:
        new = self.match.log[self.sent_log :]
        self.sent_log = len(self.match.log)
        self.last_frame = self.match.tick
        self.confirmed = max(self.confirmed, self.match.tick)
        return make("frame", turn=self.match.turn_number, upto=self.match.tick, commands=_pack(new))

    def receive_frame(self, message: dict[str, Any]) -> None:
        try:
            commands = _unpack(message["commands"])
            upto = int(message["upto"])
        except (TypeError, ValueError, KeyError) as error:
            raise ProtocolError("Beschädigter Spielzug im Netzwerk.") from error
        for command in commands:
            if command.name not in COMMANDS:
                raise ProtocolError(f"Unbekannter Spielbefehl im Netzwerk: {command.name}")
            if command.tick < self.match.tick:
                raise ProtocolError("Spielzug kam zu spät an – Partie nicht mehr synchron.")
            self.pending.setdefault(command.tick, []).append(command)
        self.confirmed = max(self.confirmed, upto)

    # ------------------------------------------------------------ rejoin
    def partial(self) -> list[list[Any]]:
        """Commands of the current, unrecorded turn plus the known future ones (absolute)."""
        done = self.match.log[self.local.turn_start_log :]
        future = [c for tick in sorted(self.pending) for c in self.pending[tick]]
        return _pack(list(done) + future)

    def load_partial(self, packed: list[list[Any]], confirmed: int) -> None:
        for command in _unpack(packed):
            self.pending.setdefault(command.tick, []).append(command)
        self.confirmed = max(self.confirmed, confirmed)


def start_message(session: NetSession) -> dict[str, Any]:
    """Everything a (re)joining computer needs to reach the host's state."""
    return make(
        "start",
        game=session.game.to_dict(),
        partial=session.partial(),
        confirmed=session.confirmed,
        dropped={str(k): v for k, v in session.dropped.items()},
    )


def parse_dropped(data: dict[str, Any]) -> dict[int, int]:
    return {int(k): int(v) for k, v in data.items()}
