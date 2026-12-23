"""Result screen after a match (plan 3, 21.3): a card per team, the worm of the match,
new achievements, and the way on: rematch, replay, GIF, menu."""

import dataclasses
from typing import TYPE_CHECKING

import pygame

from src.core.match import Team
from src.core.progress import ACHIEVEMENTS
from src.core.weapons import get_weapon
from src.ui.portrait import draw_worm
from src.ui.scene import UiScene
from src.ui.widgets import Button, Card, Heading, Note, Value, Widget

if TYPE_CHECKING:
    from src.scenes.match_scene import MatchScene

CARD_WIDTH = 300


def weapon_name(key: str) -> str:
    try:
        return get_weapon(key).name if key else "–"
    except KeyError:  # weapon of a mod that is no longer active
        return key.split(".")[-1]


def team_lines(match_scene: "MatchScene", index: int) -> list[str]:
    """The lines of a team's result card (also checked by the tests)."""
    stats = match_scene.match.stats
    team = stats.team(index)
    lines = [
        f"Schaden verteilt {team.damage_dealt}  ·  erhalten {team.damage_taken}",
        f"Kills {team.kills}  ·  Ertrunkene {team.drowned}",
        f"Beste Waffe: {weapon_name(stats.best_weapon(index))}",
    ]
    if team.friendly_fire:
        lines.append(f"Eigentore: {team.friendly_fire} Schaden an eigenen Würmern")
    return lines


class ResultScene(UiScene):
    footer = ("Pfeile: wählen  ·  Enter: auslösen  ·  ESC: Menü",)

    def __init__(self, match_scene: "MatchScene") -> None:
        super().__init__()
        self.match_scene = match_scene
        match = match_scene.match
        winner = match.winner
        self.title = "Unentschieden!" if winner is None else f"{winner.name} gewinnt!"
        self.subtitle = f"Ergebnis  ·  {match.turn_number} Züge  ·  {match_scene.map_name}"
        self.theme = dataclasses.replace(self.theme, column=1000)
        self.form.theme = self.theme

    def back(self) -> None:
        self._menu()

    def build(self) -> list[Widget]:
        scene = self.match_scene
        match = scene.match
        order = sorted(
            range(len(match.teams)),
            key=lambda i: (match.teams[i] is not match.winner, -match.teams[i].total_hp, i),
        )
        widgets: list[Widget] = []
        for index in order:
            team = match.teams[index]
            title = f"{team.name}  ·  Sieger" if team is match.winner else team.name
            widgets.append(
                Card(
                    title,
                    "",
                    f"team{index}",
                    span=CARD_WIDTH + 10,
                    height=128,
                    focusable=False,
                    color=team.color,
                    lines=lambda index=index: team_lines(scene, index),
                    picture=lambda canvas, rect, team=team: self._portrait(canvas, rect, team),
                )
            )
        best = match.stats.worm_of_the_match()
        if best is not None:
            team_index, name, damage = best
            widgets.append(
                Value(
                    "Wurm der Partie",
                    text=f"{name} ({match.teams[team_index].name}) · {damage} Schaden",
                    height=40,
                )
            )
        chain = match.stats.longest_chain
        if chain >= 2:
            widgets.append(Value("Längste Kette", text=f"{chain} Explosionen", height=34))
        if scene.new_achievements:
            widgets.append(Heading("Neue Erfolge"))
            for key in scene.new_achievements:
                title, text = ACHIEVEMENTS.get(key, (key, ""))
                widgets.append(Value(title, text=text, height=32))
        widgets.append(Heading("Wie weiter?"))
        rematch = scene.rematch_available
        widgets.append(
            Button(
                "Revanche",
                scene.rematch_note,
                "rematch",
                span=220,
                primary=rematch,
                enabled=rematch,
                action=self._rematch,
            )
        )
        if scene.can_replay:
            widgets.append(
                Button(
                    "Wiederholung",
                    "Die letzte Runde noch einmal ansehen",
                    "replay",
                    span=220,
                    action=self._replay,
                )
            )
            widgets.append(
                Button(
                    "GIF", "Die letzte Runde als GIF speichern", "gif", span=150, action=self._gif
                )
            )
        widgets.append(Button("Menü", "", "menu", span=170, action=self._menu))
        if not rematch and scene.rematch_note:
            widgets.append(Note(scene.rematch_note))
        return widgets

    def ensure_built(self) -> None:
        first = not self._built
        super().ensure_built()
        if first and not self.form.focus_key("rematch"):
            self.form.focus_key("menu")

    @staticmethod
    def _portrait(canvas: pygame.Surface, rect: pygame.Rect, team: Team) -> None:
        draw_worm(canvas, rect, team.profile)

    # ---------------------------------------------------------------- actions
    def _rematch(self) -> None:
        scene = self.match_scene.rematch()
        if scene is not None:
            self.next_scene = scene

    def _replay(self) -> None:
        replay = self.match_scene.replay_last_round()
        if replay is not self.match_scene:
            self.match_scene.next_scene = None
            self.next_scene = replay

    def _gif(self) -> None:
        path = self.match_scene.export_gif()
        self.notify(f"GIF gespeichert: {path.name}" if path is not None else "GIF geht hier nicht")

    def _menu(self) -> None:
        self.match_scene._back_to_menu()
        self.next_scene = self.match_scene.next_scene
        self.match_scene.next_scene = None

    def draw_extra(self, canvas: pygame.Surface) -> None:
        winner = self.match_scene.match.winner
        if winner is not None:  # a stripe in the winner's colour under the title
            pygame.draw.rect(canvas, winner.color, (self.theme.left - 34, 26, 120, 4), 0, 2)
