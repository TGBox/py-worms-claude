"""Remote matches by turn files (plan 5b): menu, new game and the match scene around it."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pygame

from src.core.constants import SIM_DT
from src.core.match import Phase
from src.core.record import state_crc
from src.core.remote import (
    SUFFIX,
    RemoteError,
    RemoteGame,
    Session,
    TurnEntry,
    game_path,
    list_games,
    my_player,
    open_game,
    play_turn,
    record_turn,
    remember_player,
    remote_dir,
)
from src.maps import load_map
from src.render import fonts
from src.scenes.match_scene import MatchScene
from src.scenes.ui import MenuItem
from src.settings import COLOR_ACCENT, COLOR_MUTED, COLOR_PRIMARY, COLOR_TEXT
from src.ui.items import ItemsScene

GAME_VERSION = "0.8"


def open_folder(path: Path) -> None:
    """Show the folder with the turn file (best effort, never fails)."""
    try:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except OSError:
        pass


def import_file(source: Path) -> Path:
    """Copy a received turn file into the remote folder (newer files replace older ones)."""
    game = RemoteGame.load(source)
    target = game_path(game)
    if source.resolve() != target.resolve():
        shutil.copyfile(source, target)
    return target


class RemoteMenuScene(ItemsScene):
    title = "Fernpartien"
    subtitle = "Zug spielen, Datei verschicken, auf den Gegner warten"
    footer = (
        "Eine Zugdatei (.wurmzug) ins Fenster ziehen oder ihren Pfad eingeben, um sie zu öffnen",
        f"Ordner: {remote_dir()}",
    )
    font_size = 28

    def __init__(self) -> None:
        super().__init__()
        self.games = list_games()

    def back(self) -> None:
        from src.scenes.menu import MainMenuScene

        self.next_scene = MainMenuScene()

    def items(self) -> list[MenuItem]:
        items = [
            MenuItem(
                lambda: "Neue Fernpartie",
                lambda _d: self._new(),
                COLOR_PRIMARY,
                hint="Teams, Karte und Schema aus „Battle einrichten“",
            ),
            MenuItem(lambda: "Zugdatei laden (Pfad)", lambda _d: None, text=self._load_path),
            MenuItem(lambda: "Ordner öffnen", lambda _d: open_folder(remote_dir())),
        ]
        for path, game in self.games:

            def label(game: RemoteGame = game) -> str:
                names = " gegen ".join(str(t["name"]) for t in game.teams)
                state = self._state(game)
                return f"{names}: {state}"

            items.append(MenuItem(label, lambda _d, p=path: self._open(p)))
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    @staticmethod
    def _state(game: RemoteGame) -> str:
        turns = len(game.turns)
        last_team = game.turns[-1].team if game.turns else -1
        me = my_player(game)
        if not game.turns:
            return "neu"
        if game.owner(last_team) == me:
            return f"Warte auf Gegner (Zug {turns})"
        return f"Du bist dran (Zug {turns + 1})"

    def _new(self) -> None:
        from src.scenes.menu import BattleSetupScene

        setup = BattleSetupScene()
        state = setup.state
        configs = [setup.config(i) for i in range(state.team_count)]
        owners = [0] + [1] * (state.team_count - 1)
        seed = (
            state.seed
            if state.seed is not None
            else int.from_bytes(os.urandom(3), "big") % 1_000_000
        )
        game = RemoteGame.new(seed, setup.map_name(), setup.scheme(), configs, owners, GAME_VERSION)
        remember_player(game, 0)
        self._play(game, 0)

    def _load_path(self, text: str) -> None:
        if text:
            self._open(Path(text.strip('"')))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == getattr(pygame, "DROPFILE", -1):
            self._open(Path(event.file))
            return
        super().handle_event(event)

    def _open(self, path: Path) -> None:
        try:
            path = import_file(path)
            game = RemoteGame.load(path)
        except (RemoteError, OSError) as error:
            self.notify(str(error))
            return
        me = my_player(game)
        if game.turns and game.owner(game.turns[-1].team) == me and len(game.teams) == 2:
            self.notify("Du hast deinen Zug schon gemacht – warte auf die Antwort.")
            return
        remember_player(game, me)
        self._play(game, me)

    def _play(self, game: RemoteGame, me: int) -> None:
        try:
            self.next_scene = RemoteMatchScene(game, me)
        except RemoteError as error:
            self.notify(str(error))


class RemoteMatchScene(MatchScene):
    """Replays the opponent's last turn(s) visually, then lets the local player move."""

    def __init__(self, game: RemoteGame, me: int) -> None:
        scheme = game.game_scheme()
        loaded = load_map(game.map_name, game.seed, scheme.terrain.water_level, scheme.terrain)
        self.pending: list[TurnEntry] = []
        replay_from = self._replay_from(game, me)
        shown = game.turns[replay_from:]
        game_part = RemoteGame.from_dict(game.to_dict())
        game_part.turns = game.turns[:replay_from]
        session = open_game(game_part, me, loaded.terrain)
        session.game = game
        super().__init__([], game.map_name, scheme, game.seed, (session.match, loaded))
        self.session: Session = session
        self.pending = list(shown)
        self.script_start = self.match.tick
        self.saved_to: Path | None = None
        self.record_results = False  # statistics would count each half-match twice

    @staticmethod
    def _replay_from(game: RemoteGame, me: int) -> int:
        """Index of the first turn to show visually: the opponent's turns since my last one."""
        index = len(game.turns)
        while index > 0 and game.owner(game.turns[index - 1].team) != me:
            index -= 1
        return index

    # ----------------------------------------------------------- control
    def controllable(self, team_index: int) -> bool:
        return not self.pending and self.session.game.owner(team_index) == self.session.me

    @property
    def ai_active(self) -> bool:
        return not self.pending and self.session.my_turn and self.saved_to is None

    def _maybe_handover(self, team_index: int) -> None:
        pass  # the other player is far away

    def after_step(self) -> None:
        session = self.session
        if self.pending:
            entry = self.pending[0]
            # Commands of the replayed turn are applied in `_apply_script` before the step.
            if session.turn_over:
                self._finish_replayed(entry)
            return
        if (
            self.saved_to is not None
            or self.match.phase == Phase.GAME_OVER
            and not session.turn_over
        ):
            return
        if session.turn_over:
            record_turn(session)
            if not session.my_turn:
                self.saved_to = session.game.save(game_path(session.game))

    def _finish_replayed(self, entry: TurnEntry) -> None:
        if state_crc(self.match) != entry.checksum_after:
            self.effects.banner = (f"Abweichung in Zug {entry.number}!", 6.0)
            self.pending = []
            self.saved_to = Path("abweichung")
            return
        self.pending.pop(0)
        self.session.mark_turn_start()

    def _step(self, dt: float) -> None:
        if self.pending:
            self._apply_script()
        super()._step(dt)

    def _apply_script(self) -> None:
        entry = self.pending[0]
        offset = self.match.tick - self.session.turn_start_tick
        for command in entry.commands:
            if command.tick == offset:
                self.match.apply(command)

    def skip_replay(self) -> None:
        """Any key during the replay: jump to the end of the opponent's turns."""
        while self.pending:
            entry = self.pending[0]
            remaining = [
                c
                for c in entry.commands
                if c.tick >= self.match.tick - self.session.turn_start_tick
            ]
            shifted = [
                type(c)(c.tick - (self.match.tick - self.session.turn_start_tick), c.name, c.args)
                for c in remaining
            ]
            play_turn(self.match, shifted, self.match.tick)
            self._finish_replayed(entry)
        self.match.world.bus.drain()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and self.pending:
            self.skip_replay()
            return
        if event.type == pygame.KEYDOWN and self.saved_to is not None:
            if event.key in (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_SPACE):
                if self.saved_to.exists():
                    open_folder(self.saved_to.parent)
                self.next_scene = RemoteMenuScene()
            return
        super().handle_event(event)

    def draw(self, canvas: pygame.Surface) -> None:
        super().draw(canvas)
        width = canvas.get_width()
        if self.pending:
            label = fonts.outlined(
                "Zug des Gegners wird abgespielt  ·  beliebige Taste: überspringen", 26, COLOR_TEXT
            )
            canvas.blit(label, label.get_rect(midtop=(width // 2, 84)))
        elif self.saved_to is not None:
            shade = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
            shade.fill((8, 10, 16, 220))
            canvas.blit(shade, (0, 0))
            centre = (width // 2, canvas.get_height() // 2)
            if self.saved_to.exists():
                lines = [
                    ("Zug gespeichert!", 56, COLOR_PRIMARY),
                    (self.saved_to.name, 28, COLOR_TEXT),
                    (
                        "Schicke diese Datei an deinen Gegner (Mail, Messenger, Cloud-Ordner).",
                        24,
                        COLOR_MUTED,
                    ),
                    ("Enter: Ordner öffnen und zurück", 24, COLOR_MUTED),
                ]
            else:
                lines = [
                    ("Die Partie läuft hier anders als beim Absender.", 40, COLOR_ACCENT),
                    ("Bitte beide dieselbe Spielversion verwenden.", 26, COLOR_TEXT),
                    ("Enter: zurück", 24, COLOR_MUTED),
                ]
            for index, (text, size, color) in enumerate(lines):
                label = fonts.outlined(text, size, color)
                canvas.blit(label, label.get_rect(center=(centre[0], centre[1] - 60 + index * 44)))


SUFFIXES = (SUFFIX,)
SIM_STEP = SIM_DT
