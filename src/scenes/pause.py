"""Pause menu of a match (plan 3, 21.2): a panel over the blurred battle.

Continue, the two options that matter mid-match (volume, effects), replay, GIF, saving the
match and leaving, which asks first. Built from the widget toolkit; the match scene feeds it
keys and mouse events and draws it.
"""

import dataclasses
from collections.abc import Callable

import pygame

from src.options import get_options, save_options
from src.render import fonts
from src.ui.fields import field_widget
from src.ui.theme import THEME
from src.ui.widgets import Button, Form, Heading, Note, Slider, Widget

PANEL_WIDTH = 520


def blurred(surface: pygame.Surface) -> pygame.Surface:
    """A soft, darkened copy (the world behind the pause panel)."""
    width, height = surface.get_size()
    small = pygame.transform.smoothscale(surface, (max(1, width // 8), max(1, height // 8)))
    soft = pygame.transform.smoothscale(small, (max(1, width // 3), max(1, height // 3)))
    soft = pygame.transform.smoothscale(soft, (width, height))
    shade = pygame.Surface((width, height), pygame.SRCALPHA)
    shade.fill((6, 8, 14, 110))
    soft.blit(shade, (0, 0))
    return soft


class PauseMenu:
    def __init__(
        self,
        actions: dict[str, Callable[[], None]],
        code: str = "",
        can_replay: bool = True,
    ) -> None:
        self.actions = actions
        self.code = code
        self.can_replay = can_replay
        self.confirming = False
        self.form = Form(THEME)
        self.background: pygame.Surface | None = None
        self.rebuild()

    # ---------------------------------------------------------------- content
    def rebuild(self) -> None:
        self.form.set(self._confirm() if self.confirming else self._widgets())

    def _widgets(self) -> list[Widget]:
        options = get_options()
        volume = field_widget(options, "volume", self._save)
        if isinstance(volume, Slider):
            volume.fmt = lambda value: f"{round(value * 100)} %"
            volume.width = 140
        widgets: list[Widget] = [
            Button("Weiter", "Esc oder P", "weiter", primary=True, action=self.actions["weiter"]),
            Heading("Schnell einstellen"),
            volume,
            field_widget(options, "effects", self._save, "Wackeln, Trefferstopp und Partikel"),
            Heading("Diese Partie"),
        ]
        if self.can_replay:
            widgets += [
                Button(
                    "Letzte Runde wiederholen",
                    "",
                    "wiederholung",
                    detail="R",
                    action=self.actions["wiederholung"],
                ),
                Button("Letzte Runde als GIF", "", "gif", detail="G", action=self.actions["gif"]),
            ]
        widgets += [
            Button(
                "Partie speichern",
                "Zum Nachspielen und für Fehlerberichte",
                "speichern",
                detail="F9",
                action=self.actions["speichern"],
            ),
            Button("Spiel verlassen", "Fragt vorher nach", "verlassen", action=self._ask),
        ]
        return widgets

    def _confirm(self) -> list[Widget]:
        return [
            Note("Die Partie geht verloren, wenn du sie nicht gespeichert hast."),
            Button("Nein, weiterspielen", "", "nein", span=230, primary=True, action=self._cancel),
            Button("Ja, verlassen", "", "ja", span=200, action=self.actions["verlassen"]),
        ]

    def _save(self) -> None:
        save_options(get_options())
        hook = self.actions.get("optionen")
        if hook is not None:
            hook()

    def _ask(self) -> None:
        self.confirming = True
        self.rebuild()

    def _cancel(self) -> None:
        self.confirming = False
        self.rebuild()
        self.form.focus_key("verlassen")

    # ---------------------------------------------------------------- input
    def key(self, name: str) -> None:
        """`name`: up, down, left, right, confirm, back."""
        if name == "back":
            if self.confirming:
                self._cancel()
            else:
                self.actions["weiter"]()
            return
        self.form.key(name)

    def mouse(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            self.form.hover(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
            self.form.click(event.pos, event.button)
        elif event.type == pygame.MOUSEBUTTONUP:
            self.form.release()
        elif event.type == pygame.MOUSEWHEEL:
            self.form.wheel(event.y)

    # ---------------------------------------------------------------- drawing
    def panel_rect(self, size: tuple[int, int]) -> pygame.Rect:
        rows = sum(w.height for w in self.form.widgets if not w.span)
        rows += max((w.height for w in self.form.widgets if w.span), default=0)
        height = 110 + rows
        return pygame.Rect(
            size[0] // 2 - PANEL_WIDTH // 2, size[1] // 2 - height // 2, PANEL_WIDTH, height
        )

    def draw(self, canvas: pygame.Surface) -> None:
        if self.background is None or self.background.get_size() != canvas.get_size():
            self.background = blurred(canvas)
        canvas.blit(self.background, (0, 0))
        panel = self.panel_rect(canvas.get_size())
        pygame.draw.rect(canvas, THEME.panel, panel, 0, 14)
        pygame.draw.rect(canvas, THEME.field_edge, panel, 2, 14)
        title = "Wirklich verlassen?" if self.confirming else "Pause"
        label = fonts.styled(title, THEME.title_face, 40, THEME.focus)
        canvas.blit(label, (panel.left + 26, panel.top + 16))
        theme = dataclasses.replace(THEME, left=panel.left + 52, column=panel.width - 76)
        self.form.theme = theme
        self.form.layout(
            pygame.Rect(panel.left + 12, panel.top + 76, panel.width - 24, panel.height - 92)
        )
        self.form.draw(canvas)
        focused = self.form.focused
        hint = focused.hint if focused is not None and focused.hint else ""
        if self.code and not self.confirming:
            code = self.code if len(self.code) <= 48 else f"{self.code[:28]}…{self.code[-14:]}"
            hint = hint or f"Karten-Code: {code}"
        if hint:
            text = fonts.styled(hint, THEME.body_face, 18, THEME.muted)
            canvas.blit(text, text.get_rect(midtop=(panel.centerx, panel.bottom + 12)))
