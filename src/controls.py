"""Action mapping: game code asks for actions, keys are configurable in settings.json."""

from enum import Enum
from typing import Any

import pygame

from src.core.persistence import data_dir, load_json, save_json


class Action(Enum):
    MOVE_LEFT = "move_left"
    MOVE_RIGHT = "move_right"
    AIM_UP = "aim_up"
    AIM_DOWN = "aim_down"
    JUMP = "jump"
    HIGH_JUMP = "high_jump"
    FIRE = "fire"
    WEAPON_MENU = "weapon_menu"
    CATEGORY_1 = "category_1"
    CATEGORY_2 = "category_2"
    CATEGORY_3 = "category_3"
    CATEGORY_4 = "category_4"
    CATEGORY_5 = "category_5"
    CATEGORY_6 = "category_6"
    CATEGORY_7 = "category_7"
    CATEGORY_8 = "category_8"
    FUSE_1 = "fuse_1"
    FUSE_2 = "fuse_2"
    FUSE_3 = "fuse_3"
    FUSE_4 = "fuse_4"
    FUSE_5 = "fuse_5"
    BOUNCE_HIGH = "bounce_high"
    BOUNCE_LOW = "bounce_low"
    ROTATE_LEFT = "rotate_left"
    ROTATE_RIGHT = "rotate_right"
    PAUSE = "pause"
    BACK = "back"
    CONFIRM = "confirm"
    MENU_UP = "menu_up"
    MENU_DOWN = "menu_down"
    MENU_LEFT = "menu_left"
    MENU_RIGHT = "menu_right"
    FULLSCREEN = "fullscreen"
    SAVE_MATCH = "save_match"
    SELECT_WORM = "select_worm"
    REPLAY = "replay"
    EXPORT_GIF = "export_gif"
    ZOOM_IN = "zoom_in"
    ZOOM_OUT = "zoom_out"
    OVERVIEW = "overview"
    MENU_ALL = "menu_all"
    LAST_WEAPON = "last_weapon"
    PIN_WEAPON = "pin_weapon"
    HELP = "help"


# Key names as understood by pygame.key.key_code().
DEFAULT_BINDINGS: dict[Action, tuple[str, ...]] = {
    Action.MOVE_LEFT: ("left", "a"),
    Action.MOVE_RIGHT: ("right", "d"),
    Action.AIM_UP: ("up", "w"),
    Action.AIM_DOWN: ("down", "s"),
    Action.JUMP: ("return", "enter"),
    Action.HIGH_JUMP: ("backspace",),
    Action.FIRE: ("space",),
    Action.WEAPON_MENU: ("tab",),
    Action.CATEGORY_1: ("f1",),
    Action.CATEGORY_2: ("f2",),
    Action.CATEGORY_3: ("f3",),
    Action.CATEGORY_4: ("f4",),
    Action.CATEGORY_5: ("f5",),
    Action.CATEGORY_6: ("f6",),
    Action.CATEGORY_7: ("f7",),
    Action.CATEGORY_8: ("f8",),
    Action.FUSE_1: ("1",),
    Action.FUSE_2: ("2",),
    Action.FUSE_3: ("3",),
    Action.FUSE_4: ("4",),
    Action.FUSE_5: ("5",),
    Action.BOUNCE_HIGH: ("+", "=", "[+]"),
    Action.BOUNCE_LOW: ("-", "[-]"),
    Action.ROTATE_LEFT: ("q",),
    Action.ROTATE_RIGHT: ("e",),
    Action.PAUSE: ("p",),
    Action.BACK: ("escape",),
    Action.CONFIRM: ("return", "enter", "space"),
    Action.MENU_UP: ("up", "w"),
    Action.MENU_DOWN: ("down", "s"),
    Action.MENU_LEFT: ("left", "a"),
    Action.MENU_RIGHT: ("right", "d"),
    Action.FULLSCREEN: ("f11",),
    Action.SAVE_MATCH: ("f9",),
    Action.SELECT_WORM: ("c",),
    Action.REPLAY: ("r",),
    Action.EXPORT_GIF: ("g",),
    Action.ZOOM_IN: ("page up",),
    Action.ZOOM_OUT: ("page down",),
    Action.OVERVIEW: ("z",),
    Action.MENU_ALL: ("0",),
    Action.LAST_WEAPON: ("x",),
    Action.PIN_WEAPON: ("f",),
    Action.HELP: ("h",),
}

CATEGORY_ACTIONS = (
    Action.CATEGORY_1,
    Action.CATEGORY_2,
    Action.CATEGORY_3,
    Action.CATEGORY_4,
    Action.CATEGORY_5,
    Action.CATEGORY_6,
    Action.CATEGORY_7,
    Action.CATEGORY_8,
)
FUSE_ACTIONS = (Action.FUSE_1, Action.FUSE_2, Action.FUSE_3, Action.FUSE_4, Action.FUSE_5)


def _key_code(name: str) -> int | None:
    try:
        return pygame.key.key_code(name)
    except ValueError:
        return None


class Controls:
    def __init__(self, bindings: dict[Action, tuple[str, ...]] | None = None) -> None:
        self.bindings = dict(DEFAULT_BINDINGS)
        self.bindings.update(bindings or {})
        self._keys: dict[Action, set[int]] = {}
        for action, names in self.bindings.items():
            codes = {_key_code(name) for name in names}
            self._keys[action] = {code for code in codes if code is not None}

    def matches(self, action: Action, key: int) -> bool:
        return key in self._keys.get(action, ())

    def actions_for(self, key: int) -> set[Action]:
        return {action for action, keys in self._keys.items() if key in keys}

    def held(self, action: Action, pressed: Any) -> bool:
        """`pressed` is the result of pygame.key.get_pressed(); gamepad keys count as well."""
        from src.gamepad import virtual_pressed

        return any(pressed[key] or key in virtual_pressed for key in self._keys.get(action, ()))

    def to_dict(self) -> dict[str, list[str]]:
        return {action.value: list(names) for action, names in self.bindings.items()}


_controls: Controls | None = None


def settings_path() -> Any:
    return data_dir() / "settings.json"


def get_controls() -> Controls:
    """Controls loaded once from settings.json (defaults when missing or invalid)."""
    global _controls
    if _controls is None:
        bindings: dict[Action, tuple[str, ...]] = {}
        path = settings_path()
        if path.is_file():
            try:
                stored = load_json(path).get("controls", {})
                for action in Action:
                    names = stored.get(action.value)
                    if isinstance(names, list) and names:
                        bindings[action] = tuple(str(n) for n in names)
            except (OSError, ValueError, TypeError):
                bindings = {}
        _controls = Controls(bindings)
    return _controls


def reset_controls() -> None:
    """Forget the loaded bindings (after changing them, or in tests)."""
    global _controls
    _controls = None


def save_controls(controls: Controls) -> None:
    path = settings_path()
    data: dict[str, Any] = {"version": 1}
    if path.is_file():
        try:
            data = load_json(path)
        except (OSError, ValueError, TypeError):
            pass
    data["controls"] = controls.to_dict()
    save_json(path, data)
