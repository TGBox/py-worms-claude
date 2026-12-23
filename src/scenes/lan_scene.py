"""LAN games (plan 2, phase 15): menu, lobbies of host and client, and the match scene."""

import os
import socket
import zlib
from pathlib import Path

import pygame

from src import __version__
from src.core import mods
from src.core.constants import SIM_DT
from src.core.persistence import load_json, save_json, user_dir
from src.core.remote import RemoteError, RemoteGame, backend_tag, game_path, remember_player
from src.maps import RANDOM_MAP, LoadedMap, available_maps, load_map
from src.net import transport
from src.net.client import ClientEndpoint
from src.net.discovery import Announcer, FoundGame, Listener
from src.net.host import HostEndpoint
from src.net.lockstep import NetSession
from src.net.protocol import GAME_PORT, HOST_ID, MAX_PLAYERS, ProtocolError
from src.render import fonts
from src.scenes.base import Scene
from src.scenes.match_scene import MatchScene
from src.scenes.ui import MenuItem
from src.settings import COLOR_ACCENT, COLOR_MUTED, COLOR_PRIMARY, COLOR_TEXT
from src.ui.items import ItemsScene

FIREWALL_HINT = (
    "Windows fragt beim ersten Eröffnen nach der Firewall: „Zugriff zulassen“ für private Netzwerke.",
    f"Alle Rechner brauchen dieselbe Spielversion ({__version__}) und dieselben Mods.",
)
CATCH_UP_AFTER = 30  # ticks behind the driver before a follower simulates in time lapse
CATCH_UP_STEPS = 240  # extra steps per frame while catching up (rejoin)


# ---------------------------------------------------------------------- settings
def _settings_path() -> Path:
    return user_dir("lan") / "lan.json"


def load_lan_settings() -> dict[str, str]:
    path = _settings_path()
    default = {
        "name": os.environ.get("USERNAME") or os.environ.get("USER") or "Spieler",
        "address": "",
    }
    try:
        stored = load_json(path) if path.is_file() else {}
    except (OSError, ValueError, TypeError):
        stored = {}
    return {
        key: str(stored.get(key, value))[: 20 if key == "name" else 64]
        for key, value in default.items()
    }


def save_lan_settings(settings: dict[str, str]) -> None:
    save_json(_settings_path(), {"version": 1, **settings})


def local_addresses() -> list[str]:
    """IPv4 addresses of this computer that others in the LAN can type in (best effort)."""
    found: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))  # no packet is sent; picks the outgoing interface
            found.append(probe.getsockname()[0])
    except OSError:
        pass
    try:
        for address in socket.gethostbyname_ex(socket.gethostname())[2]:
            if address not in found:
                found.append(address)
    except OSError:
        pass
    return [a for a in found if not a.startswith("127.")] or ["127.0.0.1"]


def terrain_crc(loaded: LoadedMap) -> int:
    return zlib.crc32(bytes(loaded.terrain.data))


def load_lan_map(game: RemoteGame) -> LoadedMap:
    scheme = game.game_scheme()
    return load_map(game.map_name, game.seed, scheme.terrain.water_level, scheme.terrain)


def map_problem(map_name: str) -> str:
    if map_name == RANDOM_MAP or map_name in available_maps():
        return ""
    return f"Die Karte „{map_name}“ fehlt auf diesem Rechner."


# ---------------------------------------------------------------------- menu
class LanMenuScene(ItemsScene):
    title = "LAN-Spiel"
    subtitle = "Mehrere Rechner im selben Netzwerk, ein Spiel"
    footer = FIREWALL_HINT
    font_size = 28

    def __init__(self, message: str = "") -> None:
        super().__init__()
        self.settings = load_lan_settings()
        self.listener = Listener()
        self.games: list[FoundGame] = []
        if message:
            self.notify(message)

    def back(self) -> None:
        from src.scenes.menu import MainMenuScene

        self.listener.close()
        self.next_scene = MainMenuScene()

    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        super().update(dt, mouse_pos)
        self.games = self.listener.poll()

    def items(self) -> list[MenuItem]:
        items = [
            MenuItem(
                lambda: f"Dein Name: {self.settings['name']}",
                lambda _d: None,
                text=self._rename,
                current_text=lambda: self.settings["name"],
                hint="Enter: Namen ändern (so sehen dich die anderen)",
            ),
            MenuItem(
                lambda: "Spiel eröffnen",
                lambda _d: self._host(),
                COLOR_PRIMARY,
                hint="Teams, Karte und Schema aus „Battle einrichten“",
            ),
            MenuItem(
                lambda: f"Adresse eingeben: {self.settings['address'] or '…'}",
                lambda _d: None,
                text=self._join_address,
                current_text=lambda: self.settings["address"],
                hint="IP-Adresse des Gastgebers, z. B. 192.168.178.20",
            ),
        ]
        if not self.games:
            searching = self.listener.error or "Suche Spiele im Netzwerk …"
            items.append(
                MenuItem(lambda s=searching: s, lambda _d: None, COLOR_MUTED, enabled=False)
            )
        for game in self.games:

            def label(game: FoundGame = game) -> str:
                state = "läuft" if game.started else f"{game.players}/{game.slots} Rechner"
                version = (
                    "" if game.game_version == __version__ else f" · Version {game.game_version}"
                )
                return f"{game.name} ({state}) · {game.address}{version}"

            items.append(MenuItem(label, lambda _d, g=game: self._join(g.address, g.port)))
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    def _rename(self, text: str) -> None:
        name = text.strip()[:20]
        if name:
            self.settings["name"] = name
            save_lan_settings(self.settings)

    def _join_address(self, text: str) -> None:
        address = text.strip()
        if not address:
            return
        self.settings["address"] = address
        save_lan_settings(self.settings)
        host, _, port = address.partition(":")
        self._join(host, int(port) if port.isdigit() else GAME_PORT)

    def _join(self, host: str, port: int) -> None:
        try:
            conn = transport.connect(host, port)
        except OSError as error:
            self.notify(f"Keine Verbindung zu {host}: {error.strerror or error}")
            return
        client = ClientEndpoint(
            conn, self.settings["name"], __version__, mods.fingerprint(), backend_tag()
        )
        self.listener.close()
        self.next_scene = ClientLobbyScene(client)

    def _host(self) -> None:
        from src.scenes.menu import BattleSetupScene

        setup_scene = BattleSetupScene()
        state = setup_scene.state
        configs = [setup_scene.config(i) for i in range(state.team_count)]
        seed = (
            state.seed
            if state.seed is not None
            else int.from_bytes(os.urandom(3), "big") % 1_000_000
        )
        setup = RemoteGame.new(
            seed,
            setup_scene.map_name(),
            setup_scene.scheme(),
            configs,
            [HOST_ID] * len(configs),
            __version__,
        )
        lobby = open_host_lobby(self.settings["name"], setup, state.scheme_name)
        if isinstance(lobby, str):
            self.notify(lobby)
            return
        self.listener.close()
        self.next_scene = lobby


# ---------------------------------------------------------------------- lobbies
def open_host_lobby(name: str, setup: RemoteGame, scheme_name: str) -> "HostLobbyScene | str":
    """Open the game port and the host's lobby; a German error text if the port is taken."""
    try:
        server = transport.listen(GAME_PORT)
    except OSError as error:
        return f"Spiel kann nicht eröffnet werden (Port {GAME_PORT}): {error.strerror or error}"
    host = HostEndpoint(name, __version__, mods.fingerprint(), setup, scheme_name, server=server)
    return HostLobbyScene(host)


def team_line(team: dict, owner_name: str) -> str:
    if team["is_ai"]:
        return f"{team['name']}: Computer"
    return f"{team['name']}: {owner_name}"


class HostLobbyScene(ItemsScene):
    title = "LAN-Spiel · Gastgeber"
    footer = FIREWALL_HINT
    font_size = 26

    def __init__(self, host: HostEndpoint) -> None:
        super().__init__()
        self.host = host
        self.announcer = Announcer()
        self.subtitle = "Deine Adresse: " + ", ".join(local_addresses())

    def back(self) -> None:
        self.host.close()
        self.announcer.close()
        self.next_scene = LanMenuScene()

    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        super().update(dt, mouse_pos)
        for notice in self.host.poll():
            self.notify(notice)
        self.announcer.update(
            {
                "name": f"Spiel von {self.host.name}",
                "port": GAME_PORT,
                "players": len(self.host.players),
                "slots": MAX_PLAYERS,
                "game_version": __version__,
                "started": False,
            }
        )

    def items(self) -> list[MenuItem]:
        host = self.host
        items = [
            MenuItem(
                lambda: f"Karte: {host.setup.map_name} · Schema: {host.scheme_name}",
                lambda _d: None,
                COLOR_MUTED,
                enabled=False,
            )
        ]
        for index, team in enumerate(host.setup.teams):
            items.append(
                MenuItem(
                    lambda t=team: team_line(t, host.owner_name(int(t["owner"]))),
                    lambda d, i=index: host.cycle_owner(i, d),
                    tuple(team["color"]),  # type: ignore[arg-type]
                    enabled=not team["is_ai"],
                    hint="Links/Rechts: Team einem anderen Rechner geben",
                )
            )
        for player in sorted(host.players.values(), key=lambda p: p.id):
            state = (
                "Gastgeber"
                if player.id == HOST_ID
                else ("bereit" if player.ready else "wählt noch")
            )
            items.append(
                MenuItem(
                    lambda p=player, s=state: f"  {p.name} – {s}",
                    lambda _d: None,
                    COLOR_MUTED,
                    enabled=False,
                )
            )
        items.append(
            MenuItem(
                lambda: "Spiel starten" if host.can_start() else host.start_problem(),
                lambda _d: self._start(),
                COLOR_PRIMARY if host.can_start() else COLOR_MUTED,
            )
        )
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    def _start(self) -> None:
        host = self.host
        if not host.can_start():
            self.notify(host.start_problem())
            return
        loaded = load_lan_map(host.setup)
        match = host.setup.create_match(loaded.terrain)
        session = host.start(match, terrain_crc(loaded))
        self.next_scene = NetMatchScene(host, session, loaded, self.announcer)


class ClientLobbyScene(ItemsScene):
    title = "LAN-Spiel · Mitspieler"
    footer = FIREWALL_HINT
    font_size = 26

    def __init__(self, client: ClientEndpoint) -> None:
        super().__init__()
        self.client = client
        self.subtitle = "Verbinde …"

    def back(self) -> None:
        self.client.close()
        self.next_scene = LanMenuScene()

    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        super().update(dt, mouse_pos)
        client = self.client
        for notice in client.poll():
            self.notify(notice)
        if client.lost:
            self.next_scene = LanMenuScene(client.lost)
            return
        if client.lobby is not None:
            self.subtitle = f"Karte: {client.lobby['map']} · Schema: {client.lobby['scheme']}"
        if client.start is not None:
            self._open()

    def _open(self) -> None:
        client = self.client
        assert client.start is not None
        game = RemoteGame.from_dict(client.start["game"])
        problem = map_problem(game.map_name)
        loaded = None if problem else load_lan_map(game)
        expected = client.start.get("terrain_crc")
        if loaded is not None and expected is not None and terrain_crc(loaded) != int(expected):
            problem = f"Die Karte „{game.map_name}“ ist auf diesem Rechner anders."
        if problem or loaded is None:
            client.close()
            self.next_scene = LanMenuScene(problem)
            return
        try:
            session = client.open_match(loaded.terrain)
        except (RemoteError, ProtocolError) as error:  # shown to the player
            client.close()
            self.next_scene = LanMenuScene(str(error))
            return
        self.next_scene = NetMatchScene(client, session, loaded)

    def _cycle_team(self, direction: int) -> None:
        client = self.client
        choices = [-1, *client.free_teams()]
        index = choices.index(client.team) if client.team in choices else 0
        client.choose(choices[(index + direction) % len(choices)], client.ready)

    def items(self) -> list[MenuItem]:
        client = self.client
        if client.lobby is None:
            return [
                MenuItem(
                    lambda: "Warte auf den Gastgeber …", lambda _d: None, COLOR_MUTED, enabled=False
                ),
                MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED),
            ]

        def my_team() -> str:
            mine = client.my_teams()
            if not mine:
                return "Dein Team: keins (zuschauen)"
            return "Dein Team: " + ", ".join(client.lobby["teams"][i]["name"] for i in mine)  # type: ignore[index]

        items = [
            MenuItem(my_team, self._cycle_team, COLOR_PRIMARY, hint="Links/Rechts: Team wählen"),
            MenuItem(
                lambda: f"Bereit: {'ja' if client.ready else 'nein'}",
                lambda _d: client.choose(client.team, not client.ready),
                COLOR_PRIMARY,
            ),
        ]
        for team in client.lobby["teams"]:
            items.append(
                MenuItem(
                    lambda t=team: team_line(t, client.player_name(int(t["owner"]))),
                    lambda _d: None,
                    tuple(team["color"]),  # type: ignore[arg-type]
                    enabled=False,
                )
            )
        for player in client.lobby["players"]:
            state = (
                "Gastgeber"
                if player["id"] == HOST_ID
                else ("bereit" if player["ready"] else "wählt noch")
            )
            items.append(
                MenuItem(
                    lambda p=player, s=state: f"  {p['name']} – {s}",
                    lambda _d: None,
                    COLOR_MUTED,
                    enabled=False,
                )
            )
        items.append(MenuItem(lambda: "Verlassen", lambda _d: self.back(), COLOR_MUTED))
        return items


# ---------------------------------------------------------------------- match
class NetMatchScene(MatchScene):
    """A match that runs in lockstep with the other computers (plan 2, B.6.3)."""

    def __init__(
        self,
        endpoint: HostEndpoint | ClientEndpoint,
        session: NetSession,
        loaded: LoadedMap,
        announcer: Announcer | None = None,
    ) -> None:
        game = session.game
        super().__init__([], game.map_name, game.game_scheme(), game.seed, (session.match, loaded))
        self.endpoint = endpoint
        self.session = session
        self.announcer = announcer
        self.record_results = False  # every computer would count the same match
        self.saved_to: Path | None = None
        self.notices: list[str] = []

    # ----------------------------------------------------------- roles
    def controllable(self, team_index: int) -> bool:
        session = self.session
        if self.endpoint.lost or self.endpoint.desync_turn is not None:
            return False
        owner = session.game.owner(team_index)
        return (
            session.driver(team_index) == session.me
            and not session.is_away(owner)
            and not session.following
        )

    @property
    def ai_active(self) -> bool:
        return self.session.ai_steers and not self.stopped

    @property
    def stopped(self) -> bool:
        return bool(self.endpoint.lost) or self.endpoint.desync_turn is not None

    def _maybe_handover(self, team_index: int) -> None:
        pass  # every player sits at their own computer

    def waiting_for(self) -> str:
        """Name of the player we wait for ("" = not waiting)."""
        session = self.session
        if session.over or self.stopped or session.can_step():
            return ""
        driver = session.driver()
        if isinstance(self.endpoint, HostEndpoint):
            return self.endpoint.owner_name(driver)
        return self.endpoint.player_name(driver)

    # ----------------------------------------------------------- loop
    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        for notice in self.endpoint.poll():
            self.effects.banner = (notice, 4.0)
        if self.announcer is not None and isinstance(self.endpoint, HostEndpoint):
            self.announcer.update(
                {
                    "name": f"Spiel von {self.endpoint.name}",
                    "port": GAME_PORT,
                    "players": len(self.endpoint.clients) + 1,
                    "slots": MAX_PLAYERS,
                    "game_version": __version__,
                    "started": True,
                }
            )
        if not self.stopped:
            self.endpoint.publish(self.session.flush())
            if self.session.behind > CATCH_UP_AFTER and not self.paused:
                for _ in range(min(self.session.behind, CATCH_UP_STEPS)):
                    self._step(SIM_DT)
        super().update(dt, mouse_pos)

    def _step(self, dt: float) -> None:
        session = self.session
        if self.stopped or not session.can_step():
            return
        session.before_step()
        drove = session.drives
        if session.ai_steers:
            self.ai.teams = {self.match.team_index}
        super()._step(dt)
        self.endpoint.publish(session.after_step(drove))

    def replay_last_round(self) -> Scene:
        self.effects.banner = ("Wiederholung gibt es im LAN-Spiel nicht.", 2.5)
        return self

    def _back_to_menu(self) -> None:
        self.endpoint.close()
        if self.announcer is not None:
            self.announcer.close()
        self.next_scene = LanMenuScene()

    can_replay = False

    @property
    def rematch_available(self) -> bool:  # type: ignore[override]
        return isinstance(self.endpoint, HostEndpoint)

    @property
    def rematch_note(self) -> str:
        if isinstance(self.endpoint, HostEndpoint):
            return "Neue Lobby mit denselben Teams, neue Karte"
        return "Eine Revanche startet der Gastgeber"

    def rematch(self) -> Scene | None:
        """Host only: a new lobby with the same teams and rules and a new seed (21.5)."""
        if not isinstance(self.endpoint, HostEndpoint):
            return None
        game = self.session.game
        teams = game.configs()
        setup = RemoteGame.new(
            int.from_bytes(os.urandom(3), "big") % 1_000_000,
            game.map_name,
            game.game_scheme(),
            teams,
            [HOST_ID] * len(teams),
            __version__,
        )
        name, scheme_name = self.endpoint.name, self.endpoint.scheme_name
        self.endpoint.close()
        if self.announcer is not None:
            self.announcer.close()
        lobby = open_host_lobby(name, setup, scheme_name)
        return LanMenuScene(lobby) if isinstance(lobby, str) else lobby

    def save_turn_file(self) -> Path:
        game = self.session.game
        path = game.save(game_path(game))
        remember_player(game, self.session.me)
        return path

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.stopped and event.type == pygame.KEYDOWN:
            if event.key == pygame.K_s and self.saved_to is None:
                self.saved_to = self.save_turn_file()
            elif event.key in (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_SPACE):
                self._back_to_menu()
            return
        super().handle_event(event)

    # ----------------------------------------------------------- drawing
    def draw(self, canvas: pygame.Surface) -> None:
        super().draw(canvas)
        width = canvas.get_width()
        waiting = self.waiting_for()
        if waiting and not self.paused:
            label = fonts.outlined(f"Warte auf {waiting} …", 26, COLOR_TEXT)
            canvas.blit(label, label.get_rect(midtop=(width // 2, 84)))
        elif self.session.behind > CATCH_UP_AFTER:
            label = fonts.outlined("Hole den Spielstand auf …", 26, COLOR_TEXT)
            canvas.blit(label, label.get_rect(midtop=(width // 2, 84)))
        if not self.stopped:
            return
        shade = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        shade.fill((8, 10, 16, 220))
        canvas.blit(shade, (0, 0))
        if self.endpoint.desync_turn is not None:
            title = f"Abweichung in Zug {self.endpoint.desync_turn}"
            detail = "Die Rechner sind nicht mehr synchron."
        else:
            title = "Verbindung verloren"
            detail = self.endpoint.lost
        save = (
            f"Gespeichert: {self.saved_to.name} (Werkstatt → Fernpartien)"
            if self.saved_to
            else "S: als Zugdatei speichern und als Fernpartie weiterspielen"
        )
        lines = [
            (title, 52, COLOR_ACCENT),
            (detail, 26, COLOR_TEXT),
            (save, 24, COLOR_PRIMARY if self.saved_to else COLOR_MUTED),
            ("Enter: zurück", 24, COLOR_MUTED),
        ]
        centre = (width // 2, canvas.get_height() // 2)
        for index, (text, size, color) in enumerate(lines):
            label = fonts.outlined(text, size, color)
            canvas.blit(label, label.get_rect(center=(centre[0], centre[1] - 60 + index * 46)))
