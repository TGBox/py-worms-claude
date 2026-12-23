"""Plan 2, phase 15: LAN menu, lobbies and the lockstep match scene (headless)."""

import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

pygame = pytest.importorskip("pygame")

from src import __version__
from src.core import mods, persistence
from src.core.match import TeamConfig
from src.core.remote import RemoteGame, list_games
from src.core.scheme import GameScheme
from src.maps import RANDOM_MAP
from src.net import transport
from src.net.client import ClientEndpoint
from src.net.host import HostEndpoint
from src.net.protocol import HOST_ID
from src.scenes.lan_scene import (
    ClientLobbyScene,
    HostLobbyScene,
    LanMenuScene,
    NetMatchScene,
    load_lan_settings,
    save_lan_settings,
)
from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

DT = 1 / 30


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv(persistence.DATA_DIR_ENV, str(tmp_path / "data"))
    from src import options

    options.reset_cache()
    pygame.init()


def lan_setup(worms: int = 1) -> RemoteGame:
    scheme = GameScheme()
    scheme.worms.count = worms
    scheme.turn.turn_time = 6.0  # the players do nothing: turns end by time
    scheme.crates.chance = 0.0
    configs = [
        TeamConfig("Gastgeber", (230, 60, 60), False),
        TeamConfig("Anna", (60, 130, 230), False),
        TeamConfig("Robo", (230, 200, 40), True),
    ]
    return RemoteGame.new(5, RANDOM_MAP, scheme, configs, [HOST_ID] * 3, __version__)


def pump(*scenes, frames: int = 1, canvas=None):  # type: ignore[no-untyped-def]
    for _ in range(frames):
        for scene in scenes:
            scene.update(DT, (0, 0))
            if canvas is not None:
                scene.draw(canvas)


def test_lan_menu_remembers_the_name_and_reports_bad_addresses() -> None:
    settings = load_lan_settings()
    settings["name"] = "Dani"
    save_lan_settings(settings)
    scene = LanMenuScene()
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    scene.update(DT, (0, 0))
    scene.draw(canvas)
    labels = [item.label() for item in scene.items()]
    assert labels[0] == "Dein Name: Dani"
    assert "Spiel eröffnen" in labels
    scene._join("127.0.0.1", 9)  # nobody listens there
    assert "Keine Verbindung" in scene.message
    scene.listener.close()


def test_lobbies_start_a_lan_match_that_stays_in_sync() -> None:
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    near, far = transport.memory_pair()
    host = HostEndpoint("Dani", __version__, mods.fingerprint(), lan_setup(), "Standard")
    host.add_connection(far)
    client = ClientEndpoint(near, "Anna", __version__, mods.fingerprint())
    host_lobby, client_lobby = HostLobbyScene(host), ClientLobbyScene(client)
    pump(host_lobby, client_lobby, frames=3, canvas=canvas)
    assert client.lobby is not None
    team_item = client_lobby.items()[0]
    team_item.change(1)  # first free human team
    team_item.change(1)  # the next one: Anna
    client_lobby.items()[1].change(1)  # ready
    pump(host_lobby, client_lobby, frames=3, canvas=canvas)
    assert host.setup.teams[1]["owner"] == client.player_id
    assert host.can_start()
    start = next(i for i in host_lobby.items() if i.label() == "Spiel starten")
    start.change(1)
    host_scene = host_lobby.next_scene
    assert isinstance(host_scene, NetMatchScene)
    pump(client_lobby, frames=2)
    client_scene = client_lobby.next_scene
    assert isinstance(client_scene, NetMatchScene)
    scenes = (host_scene, client_scene)
    seen_waiting = False
    for _ in range(int(80 / DT)):
        pump(*scenes)
        seen_waiting = seen_waiting or bool(client_scene.waiting_for())
        if host_scene.session.match.turn_number >= 6:
            break
    for scene in scenes:
        scene.draw(canvas)
    pump(*scenes, frames=10)
    host_turns = [(t.number, t.checksum_after) for t in host_scene.session.game.turns]
    client_turns = [(t.number, t.checksum_after) for t in client_scene.session.game.turns]
    shared = min(len(host_turns), len(client_turns))
    assert shared >= 4 and host_turns[:shared] == client_turns[:shared]
    assert host.desync_turn is None and client.desync_turn is None
    assert seen_waiting  # the client waited for the host's turns
    owners = {host_scene.session.game.owner(t.team) for t in host_scene.session.game.turns}
    assert owners == {HOST_ID, client.player_id}


def test_lost_host_offers_to_continue_by_turn_file() -> None:
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    near, far = transport.memory_pair()
    host = HostEndpoint("Dani", __version__, mods.fingerprint(), lan_setup(), "Standard")
    host.add_connection(far)
    client = ClientEndpoint(near, "Anna", __version__, mods.fingerprint())
    host_lobby, client_lobby = HostLobbyScene(host), ClientLobbyScene(client)
    pump(host_lobby, client_lobby, frames=3)
    client.choose(1, True)
    pump(host_lobby, client_lobby, frames=3)
    host_lobby._start()
    pump(client_lobby, frames=2)
    client_scene = client_lobby.next_scene
    assert isinstance(client_scene, NetMatchScene)
    host.close()
    pump(client_scene, frames=3, canvas=canvas)
    assert client_scene.stopped and "beendet" in client.lost
    client_scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_s))
    assert client_scene.saved_to is not None and client_scene.saved_to.exists()
    assert len(list_games()) == 1
    client_scene.draw(canvas)
    client_scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert isinstance(client_scene.next_scene, LanMenuScene)
    client_scene.next_scene.listener.close()


def test_mouse_aimed_turns_stay_in_sync_over_lan() -> None:
    """Plan 3, 17.1: mouse aiming only produces the normal commands, so LAN stays in sync."""
    near, far = transport.memory_pair()
    host = HostEndpoint("Dani", __version__, mods.fingerprint(), lan_setup(), "Standard")
    host.add_connection(far)
    client = ClientEndpoint(near, "Anna", __version__, mods.fingerprint())
    host_lobby, client_lobby = HostLobbyScene(host), ClientLobbyScene(client)
    pump(host_lobby, client_lobby, frames=3)
    client.choose(1, True)
    pump(host_lobby, client_lobby, frames=3)
    host_lobby._start()
    pump(client_lobby, frames=2)
    host_scene, client_scene = host_lobby.next_scene, client_lobby.next_scene
    assert isinstance(host_scene, NetMatchScene) and isinstance(client_scene, NetMatchScene)
    fired = False
    for _ in range(int(60 / DT)):
        pump(host_scene, client_scene)
        session = client_scene.session
        if not fired and session.human_steers and session.match.phase.value == "aiming":
            worm = session.match.active_worm
            client_scene.match.select_weapon_key("bazooka")
            cx, cy = client_scene.camera.to_canvas(worm.x, worm.y)
            target = (cx - 140 * worm.facing, cy - 90)  # behind: it turns, then aims up
            client_scene.handle_event(
                pygame.event.Event(pygame.MOUSEMOTION, pos=target, rel=(3, 3), buttons=(0, 0, 0))
            )
            client_scene.mouse_pos = target
            pump(host_scene, client_scene, frames=4)
            client_scene.handle_event(
                pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=target, button=1)
            )
            pump(host_scene, client_scene, frames=10)
            client_scene.handle_event(
                pygame.event.Event(pygame.MOUSEBUTTONUP, pos=target, button=1)
            )
            fired = True
        if fired and host_scene.session.match.turn_number >= 5:
            break
    pump(host_scene, client_scene, frames=10)
    assert fired
    host_turns = [(t.number, t.checksum_after) for t in host_scene.session.game.turns]
    client_turns = [(t.number, t.checksum_after) for t in client_scene.session.game.turns]
    shared = min(len(host_turns), len(client_turns))
    assert shared >= 3 and host_turns[:shared] == client_turns[:shared]
    names = {c.name for t in host_scene.session.game.turns for c in t.commands}
    assert {"face", "aim", "start_charge", "release_charge"} <= names
    assert host.desync_turn is None and client.desync_turn is None


def test_only_the_host_offers_a_rematch_in_a_new_lobby(monkeypatch: pytest.MonkeyPatch) -> None:
    import src.scenes.lan_scene as lan

    near, far = transport.memory_pair()
    host = HostEndpoint("Dani", __version__, mods.fingerprint(), lan_setup(), "Standard")
    host.add_connection(far)
    client = ClientEndpoint(near, "Anna", __version__, mods.fingerprint())
    host_lobby, client_lobby = HostLobbyScene(host), ClientLobbyScene(client)
    pump(host_lobby, client_lobby, frames=3)
    client_lobby.items()[0].change(1)
    client_lobby.items()[0].change(1)
    client_lobby.items()[1].change(1)
    pump(host_lobby, client_lobby, frames=3)
    next(i for i in host_lobby.items() if i.label() == "Spiel starten").change(1)
    host_scene = host_lobby.next_scene
    pump(client_lobby, frames=2)
    client_scene = client_lobby.next_scene
    assert host_scene.rematch_available and not client_scene.rematch_available
    assert "Gastgeber" in client_scene.rematch_note and not host_scene.can_replay

    opened = []

    def fake_lobby(name, setup, scheme_name):  # type: ignore[no-untyped-def]
        opened.append((name, setup, scheme_name))
        return HostLobbyScene(
            HostEndpoint(name, __version__, mods.fingerprint(), setup, scheme_name)
        )

    monkeypatch.setattr(lan, "open_host_lobby", fake_lobby)
    lobby = host_scene.rematch()
    assert isinstance(lobby, HostLobbyScene) and client_scene.rematch() is None
    name, setup, scheme_name = opened[0]
    old = host_scene.session.game
    assert [t["name"] for t in setup.teams] == [t["name"] for t in old.teams]
    assert setup.seed != old.seed and scheme_name == "Standard" and name == "Dani"
