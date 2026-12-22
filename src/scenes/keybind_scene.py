"""Key bindings in the options (plan 10.5): pick an action, press the new key."""

import pygame

from src.controls import (
    DEFAULT_BINDINGS,
    Action,
    Controls,
    get_controls,
    reset_controls,
    save_controls,
)
from src.scenes.ui import ListMenuScene, MenuItem
from src.settings import COLOR_MUTED, COLOR_PRIMARY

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


class KeyBindScene(ListMenuScene):
    title = "Tastenbelegung"
    footer = ("Enter: neue Taste für die Aktion drücken  ·  ESC: zurück",)
    font_size = 28

    def __init__(self) -> None:
        super().__init__()
        self.waiting: Action | None = None

    def back(self) -> None:
        from src.scenes.options_scene import OptionsScene

        self.next_scene = OptionsScene("Steuerung")

    def items(self) -> list[MenuItem]:
        controls = get_controls()
        items = []
        for action, label in LABELS.items():

            def text(action: Action = action, label: str = label) -> str:
                if self.waiting is action:
                    return f"{label}: ... Taste drücken"
                names = controls.bindings.get(action, ())
                return f"{label}: {' / '.join(key_name(n) for n in names) or '-'}"

            items.append(MenuItem(text, lambda d, action=action: self._wait(action, d)))
        items.append(
            MenuItem(lambda: "Standard wiederherstellen", lambda _d: self._reset(), COLOR_PRIMARY)
        )
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    def _wait(self, action: Action, direction: int) -> None:
        if direction > 0:
            self.waiting = action

    def _reset(self) -> None:
        save_controls(Controls(dict(DEFAULT_BINDINGS)))
        reset_controls()
        self.notify("Standardbelegung wiederhergestellt")

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.waiting is not None and event.type == pygame.KEYDOWN:
            action, self.waiting = self.waiting, None
            if event.key == pygame.K_ESCAPE:
                return
            name = pygame.key.name(event.key) if hasattr(pygame.key, "name") else str(event.key)
            controls = get_controls()
            bindings = dict(controls.bindings)
            bindings[action] = (name,)
            save_controls(Controls(bindings))
            reset_controls()
            self.notify(f"{LABELS[action]}: {key_name(name)}")
            return
        super().handle_event(event)
