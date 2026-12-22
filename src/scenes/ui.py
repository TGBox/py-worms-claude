"""Small widget toolkit for menus and editors (ADR-0004: own widgets instead of pygame_gui).

A screen is a list of `MenuItem`s. Every item is changed with left/right (or the mouse),
text items are edited after Enter, long lists scroll, and screens may have tabs (Tab key,
mouse). Editors for dataclass options are generated from the field metadata (`field_items`).
"""

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pygame

from src.controls import Action, get_controls
from src.options import get_options
from src.render import fonts
from src.scenes.base import Scene
from src.settings import COLOR_TEXT
from src.ui.cursor import GlideCursor
from src.ui.scene import draw_chrome, draw_footer, draw_more, draw_tabs
from src.ui.theme import CHALK, STONE, THEME

COMING_SOON = (110, 116, 130)
ITEM_HEIGHT = 40
TOP = 160
MAX_TEXT = 24


@dataclass
class MenuItem:
    label: Callable[[], str]
    change: Callable[[int], None]
    color: tuple[int, int, int] = COLOR_TEXT
    enabled: bool = True
    text: Callable[[str], None] | None = None  # editable text: called with the new value
    current_text: Callable[[], str] | None = None  # value shown when editing starts
    hint: str = ""  # shown at the bottom when selected


class ListMenuScene(Scene):
    """Vertical list of items, navigable with keys and mouse; scrolls when it is long."""

    title = "py-worms-claude"
    subtitle = ""
    footer: tuple[str, ...] = ()
    font_size = 34

    def __init__(self) -> None:
        super().__init__()
        self.selected = 0
        self.scroll = 0
        self.item_rects: list[tuple[int, pygame.Rect]] = []
        self.editing: str | None = None  # text being typed into the selected item
        self.message = ""  # short feedback line (saved, errors)
        self.message_time = 0.0
        self.glide = GlideCursor(calm=get_options().effect_factor <= 0)

    def items(self) -> list[MenuItem]:
        raise NotImplementedError

    def back(self) -> None:
        self.quit_requested = True

    def notify(self, text: str) -> None:
        self.message, self.message_time = text, 3.0

    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        self.message_time = max(0.0, self.message_time - dt)
        self.glide.update(dt)

    def _move_selection(self, items: list[MenuItem], step: int) -> None:
        for _ in range(len(items)):
            self.selected = (self.selected + step) % len(items)
            if items[self.selected].enabled:
                return

    def handle_event(self, event: pygame.event.Event) -> None:
        items = self.items()
        if not items:
            return
        self.selected = min(self.selected, len(items) - 1)
        if self.editing is not None:
            self._edit_text(event, items[self.selected])
            return
        controls = get_controls()
        if event.type == pygame.KEYDOWN:
            if controls.matches(Action.BACK, event.key):
                self.back()
            elif controls.matches(Action.MENU_UP, event.key):
                self._move_selection(items, -1)
            elif controls.matches(Action.MENU_DOWN, event.key):
                self._move_selection(items, 1)
            elif controls.matches(Action.MENU_LEFT, event.key):
                self._activate(items[self.selected], -1)
            elif controls.matches(Action.CONFIRM, event.key):
                self._activate(items[self.selected], 1, confirm=True)
            elif controls.matches(Action.MENU_RIGHT, event.key):
                self._activate(items[self.selected], 1)
            else:
                self.extra_key(event.key)
        elif event.type == pygame.MOUSEMOTION:
            for index, rect in self.item_rects:
                if rect.collidepoint(event.pos) and index < len(items) and items[index].enabled:
                    self.selected = index
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
            if self.click(event.pos, event.button):
                return
            for index, rect in self.item_rects:
                if rect.collidepoint(event.pos) and index < len(items):
                    self.selected = index
                    self._activate(items[index], 1 if event.button == 1 else -1, confirm=True)
        elif event.type == pygame.MOUSEWHEEL:
            self._move_selection(items, -1 if event.y > 0 else 1)

    def extra_key(self, key: int) -> None:
        """Keys not handled by the list (subclasses: tabs, shortcuts)."""

    def click(self, pos: tuple[int, int], button: int) -> bool:
        """Mouse clicks outside the list (subclasses: tabs); True if handled."""
        return False

    def _activate(self, item: MenuItem, direction: int, confirm: bool = False) -> None:
        if not item.enabled:
            return
        if item.text is not None:
            if confirm and direction > 0:
                self.editing = item.current_text() if item.current_text else ""
            return
        item.change(direction)

    def _edit_text(self, event: pygame.event.Event, item: MenuItem) -> None:
        if event.type != pygame.KEYDOWN or self.editing is None:
            return
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            value, self.editing = self.editing.strip(), None
            if item.text is not None:
                item.text(value)
        elif event.key == pygame.K_ESCAPE:
            self.editing = None
        elif event.key == pygame.K_BACKSPACE:
            self.editing = self.editing[:-1]
        else:
            char = getattr(event, "unicode", "") or ""
            if char.isprintable() and char and len(self.editing) < MAX_TEXT:
                self.editing += char

    # ------------------------------------------------------------------ drawing
    def draw_header(self, canvas: pygame.Surface) -> int:
        """Background, side panel, title and subtitle; returns the y where the list starts."""
        return draw_chrome(canvas, self.title, self.subtitle)

    def draw_background(self, canvas: pygame.Surface) -> None:
        """Kept for subclasses that paint their own background before the header."""

    def item_color(self, item: MenuItem, selected: bool) -> tuple[int, int, int]:
        if not item.enabled:
            return COMING_SOON
        if item.color != COLOR_TEXT:  # team colours, primary actions, muted "Zurück"
            return item.color
        return CHALK if selected else STONE

    def draw(self, canvas: pygame.Surface) -> None:
        theme = THEME
        self.draw_background(canvas)
        top = self.draw_header(canvas)
        items = self.items()
        hint = items[self.selected].hint if items and self.selected < len(items) else ""
        message = self.message if self.message_time > 0 else ""
        bottom = draw_footer(canvas, self.footer, hint, message)
        visible = max(1, (bottom - top - 16) // ITEM_HEIGHT)
        if self.selected < self.scroll:
            self.scroll = self.selected
        elif self.selected >= self.scroll + visible:
            self.scroll = self.selected - visible + 1
        self.scroll = max(0, min(self.scroll, max(0, len(items) - visible)))
        self.item_rects = []
        size = max(20, round(self.font_size * 0.8))
        y = top
        target = None
        for index in range(self.scroll, min(len(items), self.scroll + visible)):
            item = items[index]
            selected = index == self.selected and item.enabled
            text = item.label()
            if selected and self.editing is not None:
                text = f"{text.split(':')[0]}: {self.editing}_"
            hit = pygame.Rect(theme.left - 40, y, theme.column + 40, ITEM_HEIGHT - 2)
            if selected:
                pygame.draw.rect(canvas, theme.field, hit, 0, theme.radius)
                target = (theme.left - 24, hit.centery)
            label = fonts.styled(text, theme.item_face, size, self.item_color(item, selected))
            if label.get_width() > theme.column - 16:  # long values: smaller, never cut off
                label = fonts.styled(
                    text, theme.body_face, size - 4, self.item_color(item, selected)
                )
            canvas.blit(label, label.get_rect(midleft=(theme.left, hit.centery)))
            self.item_rects.append((index, hit))
            y += ITEM_HEIGHT
        if self.scroll > 0:
            draw_more(canvas, theme.left, top - 14, up=True)
        if self.scroll + visible < len(items):
            draw_more(canvas, theme.left, y + 6, up=False)
        self.glide.aim(target)
        self.glide.draw(canvas)


class TabbedMenuScene(ListMenuScene):
    """A list menu with tabs above it (Tab / Shift+Tab or mouse)."""

    tabs: tuple[str, ...] = ()

    def __init__(self) -> None:
        super().__init__()
        self.tab = 0
        self.tab_rects: list[pygame.Rect] = []

    def switch_tab(self, step: int) -> None:
        self.editing = None
        self.tab = (self.tab + step) % len(self.tabs)
        self.selected = 0
        self.scroll = 0

    def extra_key(self, key: int) -> None:
        if key == pygame.K_TAB:
            mods = pygame.key.get_mods() if hasattr(pygame.key, "get_mods") else 0
            self.switch_tab(-1 if mods & getattr(pygame, "KMOD_SHIFT", 0) else 1)

    def click(self, pos: tuple[int, int], button: int) -> bool:
        for index, rect in enumerate(self.tab_rects):
            if rect.collidepoint(pos):
                self.tab = index
                self.selected = self.scroll = 0
                return True
        return False

    def draw_header(self, canvas: pygame.Surface) -> int:
        top = draw_chrome(canvas, self.title, self.subtitle)
        self.tab_rects = draw_tabs(canvas, self.tabs, self.tab, top - 4)
        return top + 46


# --------------------------------------------------------------------- generated
def format_value(value: Any, meta: dict[str, Any]) -> str:
    choices = meta.get("choices")
    if choices:
        return str(choices.get(value, value))
    if isinstance(value, bool):
        return "an" if value else "aus"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def step_value(value: Any, meta: dict[str, Any], direction: int) -> Any:
    """Next value of an option field in `direction` (wraps for choices and booleans)."""
    choices = meta.get("choices")
    if choices:
        keys = list(choices)
        index = keys.index(value) if value in keys else 0
        return keys[(index + direction) % len(keys)]
    if isinstance(value, bool):
        return not value
    step = meta.get("step", 1)
    low, high = meta.get("min"), meta.get("max")
    result = value + step * direction
    if low is not None:
        result = max(low, result)
    if high is not None:
        result = min(high, result)
    return type(value)(round(result, 4)) if isinstance(value, float) else type(value)(result)


def field_items(instance: Any, on_change: Callable[[], None] | None = None) -> list[MenuItem]:
    """Menu items for every option field of a dataclass instance (scheme groups, options)."""
    items: list[MenuItem] = []
    for f in dataclasses.fields(instance):
        meta = dict(f.metadata)
        label = meta.get("label", f.name)
        multi = meta.get("multi")
        if multi:
            for key, name in multi.items():

                def toggle(_d: int, f: Any = f, key: str = key) -> None:
                    values = list(getattr(instance, f.name))
                    if key in values:
                        values.remove(key)
                    else:
                        values.append(key)
                    setattr(instance, f.name, values)
                    if on_change:
                        on_change()

                items.append(
                    MenuItem(
                        lambda f=f, key=key, name=name: (
                            f"{name}: {'an' if key in getattr(instance, f.name) else 'aus'}"
                        ),
                        toggle,
                        hint=label,
                    )
                )
            continue

        def change(direction: int, f: Any = f, meta: dict[str, Any] = meta) -> None:
            setattr(instance, f.name, step_value(getattr(instance, f.name), meta, direction))
            if on_change:
                on_change()

        items.append(
            MenuItem(
                lambda f=f, meta=meta, label=label: (
                    f"{label}: {format_value(getattr(instance, f.name), meta)}"
                ),
                change,
            )
        )
    return items
