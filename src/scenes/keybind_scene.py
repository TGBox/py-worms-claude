"""Key bindings in the options (plan 10.5): pick an action, press the new key."""

from collections.abc import Callable
from dataclasses import dataclass

import pygame

from src.controls import (
    DEFAULT_BINDINGS,
    Action,
    Controls,
    get_controls,
    reset_controls,
    save_controls,
)
from src.render import fonts
from src.ui.scene import UiScene
from src.ui.theme import Theme
from src.ui.widgets import Button, Heading, Widget

LABELS = {
    Action.MOVE_LEFT: "Laufen links",
    Action.MOVE_RIGHT: "Laufen rechts",
    Action.AIM_UP: "Zielen hoch",
    Action.AIM_DOWN: "Zielen runter",
    Action.JUMP: "Sprung",
    Action.HIGH_JUMP: "Hochsprung",
    Action.FIRE: "Schießen/Laden",
    Action.WEAPON_MENU: "Waffenmenü",
    Action.SELECT_WORM: "Wurm wählen",
    Action.REPLAY: "Letzte Runde wiederholen",
    Action.EXPORT_GIF: "Letzte Runde als GIF",
    Action.ZOOM_IN: "Heranzoomen",
    Action.ZOOM_OUT: "Herauszoomen",
    Action.OVERVIEW: "Übersicht ein/aus",
    Action.MENU_ALL: "Waffenmenü: alle Waffen zeigen",
    Action.LAST_WEAPON: "Vorige Waffe",
    Action.PIN_WEAPON: "Waffenmenü: Waffe anheften",
    Action.HELP: "Tastenhilfe ein/aus",
    Action.PAUSE: "Pause",
    Action.SAVE_MATCH: "Partie speichern",
    Action.FULLSCREEN: "Vollbild",
    Action.ROTATE_LEFT: "Drehen links",
    Action.ROTATE_RIGHT: "Drehen rechts",
    Action.BOUNCE_HIGH: "Abprallen hoch",
    Action.BOUNCE_LOW: "Abprallen niedrig",
}


def key_name(name: str) -> str:
    return name.upper() if len(name) <= 3 else name.capitalize()


GROUPS = (
    ("Bewegen", (Action.MOVE_LEFT, Action.MOVE_RIGHT, Action.JUMP, Action.HIGH_JUMP)),
    (
        "Zielen und Waffen",
        (
            Action.AIM_UP,
            Action.AIM_DOWN,
            Action.FIRE,
            Action.WEAPON_MENU,
            Action.LAST_WEAPON,
            Action.MENU_ALL,
            Action.PIN_WEAPON,
            Action.ROTATE_LEFT,
            Action.ROTATE_RIGHT,
            Action.BOUNCE_HIGH,
            Action.BOUNCE_LOW,
        ),
    ),
    ("Kamera", (Action.ZOOM_IN, Action.ZOOM_OUT, Action.OVERVIEW)),
    (
        "Spiel",
        (
            Action.SELECT_WORM,
            Action.PAUSE,
            Action.HELP,
            Action.REPLAY,
            Action.EXPORT_GIF,
            Action.SAVE_MATCH,
            Action.FULLSCREEN,
        ),
    ),
)


def conflicts(bindings: dict[Action, tuple[str, ...]]) -> dict[Action, list[Action]]:
    """Actions sharing a key with another action of the table (both are marked)."""
    owners: dict[str, list[Action]] = {}
    for action in LABELS:
        for name in bindings.get(action, ()):
            owners.setdefault(name, []).append(action)
    found: dict[Action, list[Action]] = {}
    for actions in owners.values():
        if len(actions) > 1:
            for action in actions:
                found.setdefault(action, []).extend(a for a in actions if a is not action)
    return found


@dataclass(eq=False)
class KeyRow(Widget):
    """An action and its keys; red when a key is used twice."""

    action: Action = Action.JUMP
    keys: str = ""
    clash: str = ""  # names of the other actions with the same key
    waiting: bool = False
    choose: Callable[[], None] = lambda: None

    def on_key(self, action: str) -> bool:
        if action == "confirm":
            self.choose()
            return True
        return False

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("confirm") if button == 1 else False

    def value(self) -> str:
        return "… Taste drücken" if self.waiting else self.keys

    def text_color(self, theme: Theme, focused: bool) -> tuple[int, int, int]:
        if self.clash:
            return theme.danger
        return super().text_color(theme, focused)

    def draw_value(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        text = self.value()
        color = theme.accent if self.waiting else self.text_color(theme, focused)
        label = fonts.styled(text, theme.body_face, 21, color)
        box = label.get_rect(midright=(self.rect.right - 20, self.rect.centery)).inflate(16, 6)
        pygame.draw.rect(canvas, theme.danger if self.clash else theme.field_edge, box, 2, 6)
        canvas.blit(label, label.get_rect(center=box.center))


class KeyBindScene(UiScene):
    """All actions as a table with their keys; keys used twice are marked (plan 3, 20.6)."""

    title = "Tastenbelegung"
    subtitle = "Enter, dann die neue Taste drücken  ·  ESC bricht ab"
    footer = ("Pfeile: Aktion wählen  ·  Enter: neue Taste  ·  ESC: zurück",)

    def __init__(self) -> None:
        super().__init__()
        self.waiting: Action | None = None

    def back(self) -> None:
        from src.scenes.options_scene import OptionsScene

        self.next_scene = OptionsScene("Steuerung")

    def build(self) -> list[Widget]:
        bindings = get_controls().bindings
        clashes = conflicts(bindings)
        widgets: list[Widget] = []
        for heading, actions in GROUPS:
            widgets.append(Heading(heading))
            for action in actions:
                names = bindings.get(action, ())
                clash = ", ".join(LABELS[a] for a in clashes.get(action, []))
                widgets.append(
                    KeyRow(
                        LABELS[action],
                        f"Gleiche Taste wie: {clash}" if clash else "Enter: neue Taste drücken",
                        action.value,
                        height=36,
                        action=action,
                        keys=" / ".join(key_name(n) for n in names) or "–",
                        clash=clash,
                        waiting=self.waiting is action,
                        choose=lambda action=action: self._wait(action),
                    )
                )
        widgets += [
            Button(
                "Standard wiederherstellen", "", "reset", span=320, primary=True, action=self._reset
            ),
            Button("Zurück", "", "back", span=200, action=self.back),
        ]
        return widgets

    def _wait(self, action: Action) -> None:
        self.waiting = action
        self.rebuild()

    def _reset(self) -> None:
        save_controls(Controls(dict(DEFAULT_BINDINGS)))
        reset_controls()
        self.notify("Standardbelegung wiederhergestellt")
        self.rebuild()

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.waiting is not None and event.type == pygame.KEYDOWN:
            action, self.waiting = self.waiting, None
            if event.key != pygame.K_ESCAPE:
                name = pygame.key.name(event.key) if hasattr(pygame.key, "name") else str(event.key)
                bindings = dict(get_controls().bindings)
                bindings[action] = (name,)
                save_controls(Controls(bindings))
                reset_controls()
                clash = conflicts(bindings).get(action)
                note = f" (auch: {', '.join(LABELS[a] for a in clash)})" if clash else ""
                self.notify(f"{LABELS[action]}: {key_name(name)}{note}")
            self.rebuild()
            return
        super().handle_event(event)
