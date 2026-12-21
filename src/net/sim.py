"""`uv run net-sim`: LAN games without network and without a window (plan 2, 15.8).

A host and two clients run in one process, connected by in-memory pairs with artificial
latency and a virtual clock. Every "human" team is played by a local AI on its owner's computer,
AI teams by the host. The games must finish without a desync and with the same final state on
every computer. A client can leave and come back in the middle (`--rejoin`).
"""

import argparse
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from src import __version__
from src.core import mods
from src.core.ai import AIController
from src.core.constants import SIM_DT
from src.core.mapgen import generate_terrain
from src.core.match import Match, TeamConfig
from src.core.record import state_crc
from src.core.remote import RemoteGame
from src.core.scheme import GameScheme
from src.net import transport
from src.net.client import ClientEndpoint
from src.net.host import HostEndpoint
from src.net.lockstep import NetSession
from src.net.protocol import HOST_ID

MAP_SIZE = (2000, 1000, 930)
MAX_SIM_SECONDS = 60 * 60  # virtual time limit per game
CATCH_UP_STEPS = 6  # steps per frame a follower may take when it is behind


class SimError(Exception):
    pass


@dataclass
class Peer:
    name: str
    endpoint: HostEndpoint | ClientEndpoint
    ai: AIController | None = None
    drove_steps: int = 0

    @property
    def session(self) -> NetSession | None:
        return self.endpoint.session

    def attach(self, session: NetSession) -> None:
        self.ai = AIController(session.match)
        self.ai.think_steps = 400

    def frame(self) -> int:
        """One frame of the game loop: up to a few simulation steps. Returns steps taken."""
        session = self.session
        if session is None or self.ai is None:
            return 0
        steps = 0
        limit = CATCH_UP_STEPS if session.behind > 1 else 1
        while steps < limit and session.can_step():
            session.before_step()
            drove = session.drives
            if drove:  # the host's AI teams and the bot standing in for this computer's player
                self.drove_steps += 1
                self.ai.teams = {session.match.team_index}
                self.ai.update(SIM_DT)
            session.match.update(SIM_DT)
            self.endpoint.publish(session.after_step(drove))
            steps += 1
            if not drove and not session.following:
                break
        return steps


@dataclass
class LanSim:
    seed: int
    latency: float = 0.15
    worms: int = 2
    tcp: bool = False  # real sockets on localhost instead of in-memory pairs (no latency)
    clock_value: list[float] = field(default_factory=lambda: [0.0])
    log: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.clock: Callable[[], float] = lambda: self.clock_value[0]
        scheme = GameScheme()
        scheme.worms.count = self.worms
        scheme.crates.chance = 0.2
        configs = [
            TeamConfig("Gastgeber", (230, 60, 60), False),
            TeamConfig("Anna", (60, 130, 230), False),
            TeamConfig("Ben", (60, 200, 90), False),
            TeamConfig("Robo", (230, 200, 40), True, difficulty="mittel"),
        ]
        setup = RemoteGame.new(
            self.seed, "Zufällig", scheme, configs, [HOST_ID] * len(configs), __version__
        )
        server = None
        if self.tcp:
            server = transport.listen(0, "127.0.0.1")
            self.port = int(server.getsockname()[1])
        self.host = Peer(
            "Gastgeber",
            HostEndpoint(
                "Gastgeber",
                __version__,
                mods.fingerprint(),
                setup,
                "Standard",
                self.clock,
                server,
            ),
        )
        self.clients = [self.join("Anna"), self.join("Ben")]

    # ------------------------------------------------------------ setup
    def terrain(self):  # type: ignore[no-untyped-def]
        return generate_terrain(*MAP_SIZE, self.seed)

    def join(self, name: str) -> Peer:
        assert isinstance(self.host.endpoint, HostEndpoint)
        near: transport.Connection
        if self.tcp:
            near = transport.connect("127.0.0.1", self.port)
        else:
            near, far = transport.memory_pair(self.clock, self.latency)
            self.host.endpoint.add_connection(far)
        endpoint = ClientEndpoint(near, name, __version__, mods.fingerprint(), clock=self.clock)
        return Peer(name, endpoint)

    @property
    def peers(self) -> list[Peer]:
        return [self.host, *self.clients]

    def tick(self) -> None:
        self.clock_value[0] += SIM_DT
        for peer in self.peers:
            self.log += peer.endpoint.poll()
            endpoint = peer.endpoint
            if isinstance(endpoint, ClientEndpoint) and endpoint.start is not None:
                peer.attach(endpoint.open_match(self.terrain()))
            peer.frame()
            host = self.host.endpoint
            assert isinstance(host, HostEndpoint)
            if host.desync_turn is not None:
                raise SimError(f"Abweichung in Zug {host.desync_turn}")

    def lobby(self) -> None:
        host = self.host.endpoint
        assert isinstance(host, HostEndpoint)
        for _ in range(int(5 / SIM_DT)):
            self.tick()
            if self.tcp:
                time.sleep(0.002)
            if all(
                isinstance(c.endpoint, ClientEndpoint) and c.endpoint.lobby for c in self.clients
            ):
                break
        for team, client in enumerate(self.clients, start=1):
            assert isinstance(client.endpoint, ClientEndpoint)
            client.endpoint.choose(team, True)
        for _ in range(int(5 / SIM_DT)):
            self.tick()
            if host.can_start():
                break
            if self.tcp:
                time.sleep(0.002)
        if not host.can_start():
            raise SimError(f"Lobby kommt nicht zustande: {host.start_problem()}")
        match = host.setup.create_match(self.terrain())
        self.host.attach(host.start(match))
        for _ in range(int(5 / SIM_DT)):  # until every client has opened the match
            if all(c.session is not None for c in self.clients):
                return
            self.tick()
            if self.tcp:
                time.sleep(0.002)
        raise SimError("Clients öffnen die Partie nicht.")

    # ------------------------------------------------------------ run
    def run(self, rejoin_at: float | None = None) -> str:
        """Play one game; returns the final checksum (identical on every computer)."""
        self.lobby()
        left: Peer | None = None
        end = self.clock_value[0] + MAX_SIM_SECONDS
        while self.clock_value[0] < end:
            self.tick()
            if rejoin_at is not None and left is None and self.clock_value[0] >= rejoin_at:
                left = self.clients[0]
                left.endpoint.conn.close()  # type: ignore[union-attr]
                self.clients = self.clients[1:]
            elif left is not None and self.clock_value[0] >= rejoin_at + 3.0:  # type: ignore[operator]
                self.clients.insert(0, self.join(left.name))
                left, rejoin_at = None, None
            if all(p.session is not None and p.session.over for p in self.peers) and left is None:
                break
        else:
            raise SimError("Partie endet nicht im Zeitlimit.")
        for _ in range(int(2 * self.latency / SIM_DT) + 5):  # let the last checksums arrive
            self.tick()
            if self.tcp:
                time.sleep(0.002)
        return self.final_checksum()

    def close(self) -> None:
        for peer in self.peers:
            peer.endpoint.close()

    def final_checksum(self) -> str:
        checksums = {p.name: state_crc(p.session.match) for p in self.peers if p.session}
        if len(set(checksums.values())) != 1:
            raise SimError(f"Endstände unterschiedlich: {checksums}")
        turns = {p.name: len(p.session.game.turns) for p in self.peers if p.session}
        if len(set(turns.values())) != 1:
            raise SimError(f"Unterschiedlich viele Züge: {turns}")
        return next(iter(checksums.values()))


def winner(match: Match) -> str:
    alive = [t.name for t in match.teams if any(w.alive for w in t.worms)]
    return alive[0] if len(alive) == 1 else "unentschieden"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="LAN-Partien ohne Netzwerk simulieren")
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--latency", type=float, default=0.15, help="Sekunden je Richtung")
    parser.add_argument("--worms", type=int, default=2)
    parser.add_argument("--rejoin", action="store_true", help="ein Client geht und kommt zurück")
    parser.add_argument("--tcp", action="store_true", help="echte Verbindungen über localhost")
    args = parser.parse_args(argv)
    failures = 0
    start = time.perf_counter()
    for game in range(args.games):
        seed = args.seed + game
        sim = LanSim(seed, 0.0 if args.tcp else args.latency, args.worms, args.tcp)
        try:
            checksum = sim.run(rejoin_at=20.0 if args.rejoin else None)
            match = sim.host.session.match  # type: ignore[union-attr]
            print(
                f"Partie {game + 1:2d} (Seed {seed}): {match.turn_number} Züge, "
                f"Sieger {winner(match)}, Prüfsumme {checksum} auf allen Rechnern"
            )
        except SimError as error:
            failures += 1
            print(f"Partie {game + 1:2d} (Seed {seed}): FEHLER – {error}")
        finally:
            sim.close()
    seconds = time.perf_counter() - start
    print(f"{args.games - failures} von {args.games} Partien ohne Abweichung ({seconds:.0f} s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
