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
from src.render import fonts
from src.scenes.base import Scene
from src.settings import COLOR_BACKGROUND, COLOR_MUTED, COLOR_PRIMARY, COLOR_TEXT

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

    def items(self) -> list[MenuItem]:
        raise NotImplementedError

    def back(self) -> None:
        self.quit_requested = True

    def notify(self, text: str) -> None:
        self.message, self.message_time = text, 3.0

    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        self.message_time = max(0.0, self.message_time - dt)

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
        """Title and subtitle; returns the y where the list starts."""
        width = canvas.get_width()
        title = fonts.outlined(self.title, 72, COLOR_PRIMARY)
        canvas.blit(title, title.get_rect(midtop=(width // 2, 30)))
        if self.subtitle:
            subtitle = fonts.text(self.subtitle, 26, COLOR_MUTED)
            canvas.blit(subtitle, subtitle.get_rect(midtop=(width // 2, 96)))
        return TOP - 20 if not self.subtitle else TOP

    def draw_background(self, canvas: pygame.Surface) -> None:
        canvas.fill(COLOR_BACKGROUND)

    def draw(self, canvas: pygame.Surface) -> None:
        self.draw_background(canvas)
        width = canvas.get_width()
        top = self.draw_header(canvas)
        footer_top = canvas.get_height() - 30 - 24 * len(self.footer)
        items = self.items()
        visible = max(1, (footer_top - top - 30) // ITEM_HEIGHT)
        if self.selected < self.scroll:
            self.scroll = self.selected
        elif self.selected >= self.scroll + visible:
            self.scroll = self.selected - visible + 1
        self.scroll = max(0, min(self.scroll, max(0, len(items) - visible)))
        self.item_rects = []
        y = top
        for index in range(self.scroll, min(len(items), self.scroll + visible)):
            item = items[index]
            selected = index == self.selected and item.enabled
            color = item.color if item.enabled else COMING_SOON
            text = item.label()
            if selected and self.editing is not None:
                text = f"{text.split(':')[0]}: {self.editing}_"
            size = self.font_size + 4 if selected else self.font_size
            label = fonts.text(text, size, color)
            rect = label.get_rect(midtop=(width // 2, y))
            hit = rect.inflate(160, 10)
            hit.width = max(hit.width, 520)
            hit.centerx = width // 2
            if selected:
                pygame.draw.rect(canvas, (34, 42, 60), hit, border_radius=8)
                left = fonts.text("<", 34, COLOR_MUTED)
                right = fonts.text(">", 34, COLOR_MUTED)
                canvas.blit(left, left.get_rect(midleft=(hit.left + 12, hit.centery)))
                canvas.blit(right, right.get_rect(midright=(hit.right - 12, hit.centery)))
            canvas.blit(label, rect)
            self.item_rects.append((index, hit))
            y += ITEM_HEIGHT
        if self.scroll > 0:
            more = fonts.text("^  mehr  ^", 20, COLOR_MUTED)
            canvas.blit(more, more.get_rect(midbottom=(width // 2, top - 2)))
        if self.scroll + visible < len(items):
            more = fonts.text("v  mehr  v", 20, COLOR_MUTED)
            canvas.blit(more, more.get_rect(midtop=(width // 2, y)))
        hint = items[self.selected].hint if items and self.selected < len(items) else ""
        if self.message_time > 0:
            hint = self.message
        if hint:
            label = fonts.text(hint, 24, COLOR_PRIMARY)
            canvas.blit(label, label.get_rect(midbottom=(width // 2, footer_top - 6)))
        y = footer_top
        for index, line in enumerate(self.footer):
            label = fonts.text(line, 22, COLOR_TEXT if index == 0 else COLOR_MUTED)
            canvas.blit(label, label.get_rect(midtop=(width // 2, y)))
            y += 24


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
        width = canvas.get_width()
        title = fonts.outlined(self.title, 56, COLOR_PRIMARY)
        canvas.blit(title, title.get_rect(midtop=(width // 2, 16)))
        self.tab_rects = []
        labels = [fonts.text(name, 24, COLOR_TEXT) for name in self.tabs]
        total = sum(label.get_width() + 24 for label in labels)
        x = width // 2 - total // 2
        for index, label in enumerate(labels):
            rect = pygame.Rect(x, 80, label.get_width() + 18, 32)
            active = index == self.tab
            pygame.draw.rect(canvas, (56, 70, 100) if active else (30, 36, 50), rect, 0, 6)
            canvas.blit(label, label.get_rect(center=rect.center))
            self.tab_rects.append(rect)
            x += label.get_width() + 24
        return 130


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
