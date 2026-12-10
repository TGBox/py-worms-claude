"""Gamepad support (Phase 10.5): buttons, D-pad and the left stick become the keys of the
current key bindings, so every scene works unchanged with a controller.

Button presses turn into KEYDOWN/KEYUP events; held directions are additionally reported as
"virtually pressed" keys, which `Controls.held` checks next to the real keyboard.
"""

import pygame

from src.controls import Action, get_controls

# Xbox-style layout as reported by SDL: A, B, X, Y, LB, RB, Back, Start.
BUTTONS: dict[int, Action] = {
    0: Action.JUMP,
    1: Action.HIGH_JUMP,
    2: Action.FIRE,
    3: Action.WEAPON_MENU,
    4: Action.ROTATE_LEFT,
    5: Action.ROTATE_RIGHT,
    6: Action.BACK,
    7: Action.PAUSE,
}
DEADZONE = 0.45
virtual_pressed: set[int] = set()  # keys held through the gamepad


def _key(action: Action) -> int | None:
    keys = sorted(get_controls()._keys.get(action, ()))
    return keys[0] if keys else None


class GamepadMapper:
    def __init__(self) -> None:
        self.sticks: list = []  # type: ignore[type-arg]
        self.axis_state: dict[str, int] = {"x": 0, "y": 0}
        self.hat_state = (0, 0)
        joystick = getattr(pygame, "joystick", None)
        if joystick is None:
            return
        try:
            joystick.init()
            self.sticks = [joystick.Joystick(i) for i in range(joystick.get_count())]
        except (pygame.error, AttributeError):
            self.sticks = []

    def _press(self, action: Action, down: bool) -> list[pygame.event.Event]:
        key = _key(action)
        if key is None:
            return []
        if down:
            virtual_pressed.add(key)
        else:
            virtual_pressed.discard(key)
        kind = pygame.KEYDOWN if down else pygame.KEYUP
        return [pygame.event.Event(kind, key=key, mod=0, unicode="")]

    def _direction(self, axis: str, value: int) -> list[pygame.event.Event]:
        old = self.axis_state[axis]
        if value == old:
            return []
        self.axis_state[axis] = value
        negative, positive = (
            (Action.MOVE_LEFT, Action.MOVE_RIGHT)
            if axis == "x"
            else (Action.AIM_UP, Action.AIM_DOWN)
        )
        events = []
        if old:
            events += self._press(negative if old < 0 else positive, False)
        if value:
            events += self._press(negative if value < 0 else positive, True)
        return events

    def translate(self, event: pygame.event.Event) -> list[pygame.event.Event]:
        """Keyboard events for one gamepad event (empty for everything else)."""
        kind = event.type
        if kind == getattr(pygame, "JOYBUTTONDOWN", -1) and event.button in BUTTONS:
            return self._press(BUTTONS[event.button], True)
        if kind == getattr(pygame, "JOYBUTTONUP", -1) and event.button in BUTTONS:
            return self._press(BUTTONS[event.button], False)
        if kind == getattr(pygame, "JOYAXISMOTION", -1) and event.axis in (0, 1):
            value = 0 if abs(event.value) < DEADZONE else (1 if event.value > 0 else -1)
            return self._direction("x" if event.axis == 0 else "y", value)
        if kind == getattr(pygame, "JOYHATMOTION", -1):
            hx, hy = event.value
            return self._direction("x", hx) + self._direction("y", -hy)
        if kind == getattr(pygame, "JOYDEVICEADDED", -1):
            joystick = getattr(pygame, "joystick", None)
            if joystick is not None:
                self.sticks.append(joystick.Joystick(event.device_index))
        return []
