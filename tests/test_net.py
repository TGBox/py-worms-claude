"""Plan 2, phase 15: LAN multiplayer (protocol, connections, lockstep, host and client)."""

import socket
import time
from pathlib import Path

import pytest

from src import __version__
from src.core import mods, persistence
from src.core.constants import SIM_DT
from src.core.record import state_crc
from src.net import protocol, transport
from src.net.client import ClientEndpoint
from src.net.host import HostEndpoint
from src.net.lockstep import GONE
from src.net.protocol import HOST_ID, ProtocolError
from src.net.sim import LanSim, SimError


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(persistence.DATA_DIR_ENV, str(tmp_path / "data"))


# ------------------------------------------------------------------ protocol (15.1)
def sample_messages() -> list[dict]:
    make = protocol.make
    return [
        make(
            "hello",
            protocol=1,
            game_version="1.5.0",
            kernel="rust-6",
            mods_hash="",
            player_name="Ä",
        ),
        make("ready", team=1, ready=True),
        make("welcome", player_id=2),
        make("reject", reason="Das Spiel ist voll."),
        make("lobby", players=[{"id": 0, "name": "Host"}], teams=[], map="Canyon", scheme="Profi"),
        make(
            "start", game={"x": 1}, partial=[[3, "move", [-1, 0.016], 4]], confirmed=7, dropped={}
        ),
        make("desync", turn=4),
        make("dropped", dropped={"1": GONE}),
        make("frame", turn=3, upto=120, commands=[[117, "aim", [0.03], 3]]),
        make("turn_end", turn=3, checksum="0badf00d"),
        make("ping"),
        make("pong"),
        make("bye"),
        make(
            "announce",
            name="Dani",
            port=47820,
            players=1,
            slots=4,
            game_version="1.5",
            started=False,
        ),
    ]


def test_every_message_survives_a_round_trip_in_one_stream() -> None:
    messages = sample_messages()
    assert {m["t"] for m in messages} == set(protocol.FIELDS)
    stream = b"".join(protocol.encode(m) for m in messages)
    decoder = protocol.Decoder()
    received = []
    for start in range(0, len(stream), 7):  # arbitrary TCP chunking
        received += decoder.feed(stream[start : start + 7])
    assert received == messages


def test_broken_messages_raise_protocol_errors_in_german() -> None:
    with pytest.raises(ProtocolError, match="Unbekannte Nachricht"):
        protocol.decode(b'{"t":"hack"}')
    with pytest.raises(ProtocolError, match="unvollständig"):
        protocol.make("frame", turn=1)
    with pytest.raises(ProtocolError, match="Unlesbare"):
        protocol.Decoder().feed(b"{kaputt\n")
    with pytest.raises(ProtocolError, match="zu groß"):
        protocol.Decoder().feed(b"x" * (protocol.MAX_LINE + 1))


def test_compatibility_checks_version_and_mods() -> None:
    hello = protocol.make(
        "hello", protocol=1, game_version="1.5.0", kernel="", mods_hash="abc", player_name="A"
    )
    assert protocol.compatibility_problem(hello, "1.5.0", "abc") == ""
    assert "Spielversion" in protocol.compatibility_problem(hello, "1.4.0", "abc")
    assert "Mods" in protocol.compatibility_problem(hello, "1.5.0", "")
    hello["protocol"] = 99
    assert "Netzwerk-Version" in protocol.compatibility_problem(hello, "1.5.0", "abc")


# ------------------------------------------------------------------ sockets (15.2)
def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def wait_for(condition, seconds: float = 3.0) -> None:  # type: ignore[no-untyped-def]
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return
        time.sleep(0.005)
    raise AssertionError("Zeitüberschreitung")


def test_tcp_connections_carry_messages_and_notice_closing() -> None:
    port = free_port()
    server = transport.listen(port, "127.0.0.1")
    try:
        client = transport.connect("127.0.0.1", port)
        accepted: list[transport.SocketConnection] = []
        wait_for(lambda: accepted.extend(transport.accept_all(server)) or bool(accepted))
        host_side = accepted[0]
        big = protocol.make(
            "start", game={"blob": "x" * 300_000}, partial=[], confirmed=0, dropped={}
        )
        client.send(protocol.make("ping"))
        host_side.send(big)
        got: list[dict] = []
        wait_for(lambda: got.extend(host_side.poll()) or bool(got))
        assert got == [protocol.make("ping")]
        received: list[dict] = []
        wait_for(lambda: received.extend(client.poll()) or bool(received))
        assert received[0]["game"]["blob"] == "x" * 300_000
        client.close()
        wait_for(lambda: host_side.poll() == [] and host_side.closed)
        assert host_side.error == ""
    finally:
        server.close()


def test_a_real_socket_lobby_welcomes_and_rejects() -> None:
    port = free_port()
    sim = LanSim(5)
    setup = sim.host.endpoint.setup  # type: ignore[union-attr]
    host = HostEndpoint(
        "Dani", __version__, mods.fingerprint(), setup, "Standard", server=transport.listen(port)
    )
    try:
        good = ClientEndpoint(
            transport.connect("127.0.0.1", port), "Anna", __version__, mods.fingerprint()
        )
        bad = ClientEndpoint(transport.connect("127.0.0.1", port), "Alt", "0.9", mods.fingerprint())

        def settle() -> bool:
            host.poll()
            good.poll()
            bad.poll()
            return good.lobby is not None and bool(bad.lost)

        wait_for(settle)
        assert good.player_id == 1
        assert [p["name"] for p in good.lobby["players"]] == ["Dani", "Anna"]  # type: ignore[index]
        assert "Spielversion" in bad.lost
        good.choose(1, True)
        wait_for(lambda: (host.poll(), good.poll()) and host.can_start())
        assert host.setup.teams[1]["owner"] == 1
    finally:
        host.close()


# ------------------------------------------------------------------ lobby rules (15.4)
def test_lobby_assigns_teams_limits_players_and_frees_teams_of_leavers() -> None:
    sim = LanSim(6)
    host = sim.host.endpoint
    assert isinstance(host, HostEndpoint)
    for _ in range(30):
        sim.tick()
    anna, ben = (c.endpoint for c in sim.clients)
    assert isinstance(anna, ClientEndpoint) and isinstance(ben, ClientEndpoint)
    assert not host.can_start() and "Noch nicht bereit" in host.start_problem()
    anna.choose(1, True)
    ben.choose(1, True)  # already taken by Anna: Ben gets nothing
    for _ in range(30):
        sim.tick()
    assert host.setup.teams[1]["owner"] == anna.player_id
    assert ben.my_teams() == []
    assert 1 not in ben.free_teams() and 2 in ben.free_teams()
    assert 3 not in ben.free_teams()  # AI team
    host.cycle_owner(2, 1)  # the host can hand a team to a player
    assert host.setup.teams[2]["owner"] == 1
    third, fourth = sim.join("Cleo"), sim.join("Dora")
    sim.clients += [third, fourth]
    for _ in range(30):
        sim.tick()
    assert third.endpoint.player_id is not None  # type: ignore[union-attr]
    assert "voll" in fourth.endpoint.lost  # type: ignore[union-attr]
    anna.conn.close()
    for _ in range(30):
        sim.tick()
    assert host.setup.teams[1]["owner"] == HOST_ID
    assert "Anna hat das Spiel verlassen." in sim.log


# ------------------------------------------------------------------ lockstep (15.5–15.7)
def test_lan_game_with_latency_ends_identically_on_every_computer() -> None:
    sim = LanSim(3, latency=0.15, worms=1)
    checksum = sim.run()
    for peer in sim.peers:
        session = peer.session
        assert session is not None and session.over
        assert state_crc(session.match) == checksum
    host_session = sim.host.session
    assert host_session is not None
    owners = {host_session.game.owner(entry.team) for entry in host_session.game.turns}
    assert owners == {HOST_ID, 1, 2}  # every computer drove turns
    assert sim.host.endpoint.desync_turn is None  # type: ignore[union-attr]


def test_lan_game_equals_the_same_game_from_its_turn_file() -> None:
    from src.core.remote import RemoteGame, open_game

    sim = LanSim(4, latency=0.05, worms=1)
    checksum = sim.run()
    game = sim.clients[1].session.game  # type: ignore[union-attr]
    replayed = open_game(RemoteGame.from_dict(game.to_dict()), 0, sim.terrain())
    assert state_crc(replayed.match) == checksum


def test_player_who_leaves_is_replaced_by_the_ai_and_takes_over_again() -> None:
    sim = LanSim(5, latency=0.1, worms=2)
    checksum = sim.run(rejoin_at=15.0)
    assert "Anna ist weg – die KI übernimmt sein Team." in sim.log
    assert "Anna ist zurück und spielt ab dem nächsten Zug wieder selbst." in sim.log
    rejoined = sim.clients[0]
    assert rejoined.name == "Anna" and rejoined.session is not None
    assert state_crc(rejoined.session.match) == checksum
    assert rejoined.drove_steps > 0  # Anna's computer drove again after coming back
    host_session = sim.host.session
    assert host_session is not None and host_session.dropped[1] != GONE


def test_a_desync_is_detected_by_the_checksums() -> None:
    sim = LanSim(7, latency=0.0, worms=1)
    sim.lobby()
    victim = sim.clients[0].session
    assert victim is not None
    victim.match.world.worms[0].hp -= 7  # this computer's world silently differs
    with pytest.raises(SimError, match="Abweichung in Zug 1"):
        for _ in range(int(120 / SIM_DT)):
            sim.tick()
    for _ in range(5):
        sim.clients[1].endpoint.poll()
    assert sim.clients[1].endpoint.desync_turn == 1


def test_frames_with_unknown_commands_are_refused() -> None:
    sim = LanSim(8, latency=0.0, worms=1)
    sim.lobby()
    session = sim.clients[0].session
    assert session is not None
    with pytest.raises(ProtocolError, match="Unbekannter Spielbefehl"):
        session.receive_frame(protocol.make("frame", turn=1, upto=5, commands=[[0, "quit", [], 1]]))


def test_host_leaving_ends_the_game_for_the_clients() -> None:
    sim = LanSim(9, latency=0.0, worms=1)
    sim.lobby()
    sim.host.endpoint.close()
    for _ in range(5):
        for client in sim.clients:
            client.endpoint.poll()
    assert all("beendet" in c.endpoint.lost for c in sim.clients)  # type: ignore[union-attr]


def test_package_version_matches_pyproject() -> None:
    """The handshake compares this version, so it must follow every release."""
    import tomllib

    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    assert __version__ == data["project"]["version"]


# ------------------------------------------------------------------ discovery (15.3)
def test_announcements_are_found_and_forgotten() -> None:
    from src.net.discovery import FORGET_AFTER, Announcer, Listener, parse_announce

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port = int(probe.getsockname()[1])
    now = [0.0]
    listener = Listener(port, clock=lambda: now[0])
    announcer = Announcer(port, clock=lambda: now[0], target="127.0.0.1")
    info = {
        "name": "Danis Spiel",
        "port": 47820,
        "players": 2,
        "slots": 4,
        "game_version": __version__,
        "started": False,
    }
    try:
        announcer.update(info)
        announcer.update(info)  # at most once per second
        found: list = []
        wait_for(lambda: found.extend(listener.poll()) or bool(found))
        assert len(found) == 1 and found[0].name == "Danis Spiel"
        assert found[0].address == "127.0.0.1" and found[0].slots == 4
        now[0] += FORGET_AFTER + 0.1
        assert listener.poll() == []
    finally:
        announcer.close()
        listener.close()
    assert parse_announce(b"kaputt", "1.2.3.4", 0.0) is None
    assert parse_announce(protocol.encode(protocol.make("ping")), "1.2.3.4", 0.0) is None


def test_lan_game_over_real_tcp_connections_on_localhost() -> None:
    sim = LanSim(11, worms=1, tcp=True)
    try:
        checksum = sim.run()
    finally:
        sim.close()
    assert all(state_crc(p.session.match) == checksum for p in sim.peers if p.session)
