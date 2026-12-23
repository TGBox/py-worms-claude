"""Widgets and a focus form (plan 3, B.2).

A screen is a column of rows: a name on the left, the value on the right. Arrow keys move the
focus to the nearest widget in that direction (geometrically, so grids work too), left/right
change the focused value, Enter confirms. The mouse hovers, clicks and drags sliders.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import pygame

from src.render import fonts
from src.ui.theme import THEME, Theme

MAX_TEXT = 24
NAV = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


@dataclass(eq=False)
class Widget:
    label: str = ""
    hint: str = ""
    key: str = ""  # stable id (focus survives rebuilding a screen)
    enabled: bool = True
    focusable: bool = True
    height: int = THEME.row
    span: int = 0  # 0 = the whole row; otherwise widgets flow side by side (cards, buttons)
    side: int = 0  # 1 = in the form's second column (see `Form.second`)
    rect: pygame.Rect = field(default_factory=lambda: pygame.Rect(0, 0, 0, 0))

    changeable = False  # shows ‹ › around the value when focused
    marks_focus = False  # draws its own focus (cards, tiles, cells): no reticle beside it

    # ---------------------------------------------------------------- input
    def on_key(self, action: str) -> bool:
        """`action`: left, right, confirm. True if the widget used it."""
        return False

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("confirm" if button == 1 else "left")

    def on_drag(self, pos: tuple[int, int]) -> None:
        pass

    # ---------------------------------------------------------------- drawing
    def value(self) -> str:
        return ""

    def text_color(self, theme: Theme, focused: bool) -> tuple[int, int, int]:
        if not self.enabled:
            return theme.disabled
        return theme.focus if focused else theme.text

    def draw(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        rect = self.rect
        if focused and self.enabled:
            pygame.draw.rect(canvas, theme.field, rect, 0, theme.radius)
        label = fonts.styled(self.label, theme.item_face, 24, self.text_color(theme, focused))
        left = rect.left + (16 if self.span else 40)
        if self.span and not self.value():  # small buttons: centred label
            canvas.blit(label, label.get_rect(center=rect.center))
        else:
            canvas.blit(label, label.get_rect(midleft=(left, rect.centery)))
        self.draw_value(canvas, theme, focused)

    def draw_value(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        text = self.value()
        if not text:
            return
        color = self.text_color(theme, focused)
        label = fonts.styled(text, theme.body_face, 22, color)
        right = self.rect.right - 16
        if focused and self.enabled and self.changeable:
            arrow = fonts.styled("›", theme.item_face, 26, theme.accent)
            canvas.blit(arrow, arrow.get_rect(midright=(right, self.rect.centery - 1)))
            right -= arrow.get_width() + 10
            canvas.blit(label, label.get_rect(midright=(right, self.rect.centery)))
            back = fonts.styled("‹", theme.item_face, 26, theme.accent)
            x = right - label.get_width() - 10
            canvas.blit(back, back.get_rect(midright=(x, self.rect.centery - 1)))
        else:
            canvas.blit(label, label.get_rect(midright=(right, self.rect.centery)))


@dataclass(eq=False)
class Heading(Widget):
    focusable: bool = False
    height: int = 34

    def draw(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        label = fonts.styled(self.label, "menu-medium", 17, theme.heading)
        canvas.blit(label, label.get_rect(bottomleft=(self.rect.left + 40, self.rect.bottom - 6)))


@dataclass(eq=False)
class Note(Widget):
    """A line of muted text (explanations, empty states)."""

    focusable: bool = False
    height: int = 28

    def draw(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        label = fonts.styled(self.label, theme.body_face, 18, theme.muted)
        canvas.blit(label, label.get_rect(midleft=(self.rect.left + 40, self.rect.centery)))


@dataclass(eq=False)
class Value(Widget):
    """A name and a value that cannot be changed (statistics, information)."""

    focusable: bool = False
    text: str = ""
    height: int = 34
    center: bool = False  # table headers

    def value(self) -> str:
        return self.text

    def draw(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        if not self.span:
            super().draw(canvas, theme, focused)
            return
        size = 17 if self.center else 20
        color = theme.muted if self.center else theme.text
        label = fonts.styled(self.label, theme.body_face, size, color)
        if self.center:
            canvas.blit(label, label.get_rect(center=self.rect.center))
        else:
            canvas.blit(label, label.get_rect(midleft=(self.rect.left + 40, self.rect.centery)))


@dataclass(eq=False)
class Swatch(Widget):
    """Choice of a colour, shown as a coloured field instead of a word."""

    colors: Sequence[tuple[int, int, int]] = ()
    get: Callable[[], tuple[int, int, int]] = lambda: (0, 0, 0)
    set: Callable[[tuple[int, int, int]], None] = lambda _v: None

    changeable = True

    def on_key(self, action: str) -> bool:
        if not self.enabled or not self.colors or action == "confirm":
            return action == "confirm"
        current = tuple(self.get())
        index = self.colors.index(current) if current in self.colors else 0
        step = -1 if action == "left" else 1
        self.set(self.colors[(index + step) % len(self.colors)])
        return True

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("right" if button == 1 else "left")

    def draw_value(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        field = pygame.Rect(0, 0, 64, 24)
        field.midright = (self.rect.right - (44 if focused else 16), self.rect.centery)
        pygame.draw.rect(canvas, self.get(), field, 0, 6)
        pygame.draw.rect(canvas, theme.field_edge, field, 2, 6)
        if focused:
            for text, x in (("‹", field.left - 10), ("›", self.rect.right - 16)):
                arrow = fonts.styled(text, theme.item_face, 26, theme.accent)
                canvas.blit(arrow, arrow.get_rect(midright=(x, self.rect.centery - 1)))


@dataclass(eq=False)
class Stepper(Widget):
    """A small cell in a table: left/right step its value (weapon table of the scheme editor)."""

    span: int = 90
    height: int = 32
    get: Callable[[], Any] = lambda: 0
    step: Callable[[int], None] = lambda _d: None
    fmt: Callable[[Any], str] = str
    marks_focus = True

    def on_key(self, action: str) -> bool:
        if not self.enabled or action == "confirm":
            return False
        self.step(-1 if action == "left" else 1)
        return True

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("right" if button == 1 else "left")

    def draw(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        rect = self.rect.inflate(-6, -4)
        if focused:
            pygame.draw.rect(canvas, theme.field, rect, 0, theme.radius)
            pygame.draw.rect(canvas, theme.accent, rect, 1, theme.radius)
        color = self.text_color(theme, focused)
        label = fonts.styled(self.fmt(self.get()), theme.body_face, 19, color)
        canvas.blit(label, label.get_rect(center=rect.center))


@dataclass(eq=False)
class Picture(Widget):
    """Space for a drawing (map preview, worm preview); `paint` draws into the rect."""

    focusable: bool = False
    height: int = 160
    paint: Callable[[pygame.Surface, pygame.Rect], None] = lambda _c, _r: None

    def draw(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        self.paint(canvas, self.rect)


@dataclass(eq=False)
class Button(Widget):
    action: Callable[[], None] = lambda: None
    primary: bool = False
    detail: str = ""  # shown on the right

    def on_key(self, action: str) -> bool:
        if action == "confirm" and self.enabled:
            self.action()
            return True
        return False

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("confirm") if button == 1 else False

    def value(self) -> str:
        return self.detail

    def text_color(self, theme: Theme, focused: bool) -> tuple[int, int, int]:
        if self.primary and self.enabled:
            return theme.focus if focused else theme.accent
        return super().text_color(theme, focused)


@dataclass(eq=False)
class Toggle(Widget):
    get: Callable[[], bool] = lambda: False
    set: Callable[[bool], None] = lambda _v: None

    def on_key(self, action: str) -> bool:
        if not self.enabled:
            return False
        self.set(not self.get())
        return True

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("confirm")

    def draw_value(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        on = self.get()
        track = pygame.Rect(0, 0, 46, 24)
        track.midright = (self.rect.right - 16, self.rect.centery)
        pygame.draw.rect(canvas, theme.accent if on else theme.field_edge, track, 0, 12)
        knob = (track.right - 12, track.centery) if on else (track.left + 12, track.centery)
        pygame.draw.circle(canvas, theme.focus, knob, 9)
        color = self.text_color(theme, focused)
        text = fonts.styled("an" if on else "aus", theme.body_face, 20, color)
        canvas.blit(text, text.get_rect(midright=(track.left - 10, track.centery)))


@dataclass(eq=False)
class Choice(Widget):
    options: Sequence[tuple[Any, str]] = ()
    get: Callable[[], Any] = lambda: None
    set: Callable[[Any], None] = lambda _v: None

    changeable = True

    def _index(self) -> int:
        values = [value for value, _ in self.options]
        current = self.get()
        return values.index(current) if current in values else 0

    def on_key(self, action: str) -> bool:
        if not self.enabled or not self.options:
            return False
        step = -1 if action == "left" else 1
        self.set(self.options[(self._index() + step) % len(self.options)][0])
        return True

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("right" if button == 1 else "left")

    def value(self) -> str:
        return self.options[self._index()][1] if self.options else ""


@dataclass(eq=False)
class Slider(Widget):
    get: Callable[[], float] = lambda: 0.0
    set: Callable[[float], None] = lambda _v: None
    low: float = 0.0
    high: float = 1.0
    step: float = 0.1
    fmt: Callable[[float], str] = lambda v: f"{v:g}"
    width: int = 180

    changeable = True

    def _track(self) -> pygame.Rect:
        """The bar; shorter when a long name needs the room."""
        name = fonts.styled(self.label, THEME.item_face, 24, THEME.text).get_width()
        room = self.rect.right - 76 - (self.rect.left + 40 + name + 24)
        track = pygame.Rect(0, 0, max(60, min(self.width, room)), 6)
        track.midright = (self.rect.right - 76, self.rect.centery)
        return track

    def _store(self, value: float) -> None:
        steps = round((value - self.low) / self.step)
        self.set(round(min(self.high, max(self.low, self.low + steps * self.step)), 4))

    def on_key(self, action: str) -> bool:
        if not self.enabled or action == "confirm":
            return False
        self._store(self.get() + (self.step if action == "right" else -self.step))
        return True

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        self.on_drag(pos)
        return True

    def on_drag(self, pos: tuple[int, int]) -> None:
        track = self._track()
        if track.width:
            t = (pos[0] - track.left) / track.width
            self._store(self.low + max(0.0, min(1.0, t)) * (self.high - self.low))

    def draw_value(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        track = self._track()
        span = (self.high - self.low) or 1.0
        t = (self.get() - self.low) / span
        pygame.draw.rect(canvas, theme.field_edge, track, 0, 3)
        filled = track.copy()
        filled.width = round(track.width * t)
        pygame.draw.rect(canvas, theme.accent, filled, 0, 3)
        knob = (track.left + filled.width, track.centery)
        pygame.draw.circle(canvas, theme.focus, knob, 9 if focused else 7)
        color = self.text_color(theme, focused)
        text = fonts.styled(self.fmt(self.get()), theme.body_face, 20, color)
        canvas.blit(text, text.get_rect(midright=(self.rect.right - 16, self.rect.centery)))


@dataclass(eq=False)
class TextInput(Widget):
    get: Callable[[], str] = lambda: ""
    set: Callable[[str], None] = lambda _v: None
    max_length: int = MAX_TEXT
    editing: str | None = None

    def on_key(self, action: str) -> bool:
        if action == "confirm" and self.enabled:
            self.editing = self.get()
            return True
        return False

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("confirm") if button == 1 else False

    def type(self, event: pygame.event.Event) -> None:
        if self.editing is None:
            return
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            value, self.editing = self.editing.strip(), None
            self.set(value)
        elif event.key == pygame.K_ESCAPE:
            self.editing = None
        elif event.key == pygame.K_BACKSPACE:
            self.editing = self.editing[:-1]
        else:
            char = getattr(event, "unicode", "") or ""
            if char and char.isprintable() and len(self.editing) < self.max_length:
                self.editing += char

    def value(self) -> str:
        return f"{self.editing}_" if self.editing is not None else (self.get() or "…")


@dataclass(eq=False)
class Card(Widget):
    """A tile in a row of tiles: a colour strip, a title and a few short lines (plan 3, B.6)."""

    span: int = 180
    height: int = 104
    color: tuple[int, int, int] = (120, 130, 150)
    lines: Callable[[], list[str]] = list
    action: Callable[[], None] = lambda: None
    adder: bool = False  # the dashed "+ Team" tile
    marks_focus = True
    picture: Callable[[pygame.Surface, pygame.Rect], None] | None = None  # small drawing

    def on_key(self, action: str) -> bool:
        if action == "confirm" and self.enabled:
            self.action()
            return True
        return False

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("confirm") if button == 1 else False

    def draw(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        rect = self.rect.inflate(-8, -8)
        if self.adder:
            edge = theme.accent if focused else theme.field_edge
            pygame.draw.rect(canvas, theme.field if focused else theme.panel, rect, 0, theme.radius)
            _dashed_rect(canvas, edge, rect)
            label = fonts.styled(
                self.label, theme.item_face, 24, theme.focus if focused else theme.muted
            )
            canvas.blit(label, label.get_rect(center=rect.center))
            return
        pygame.draw.rect(canvas, theme.field if focused else theme.panel, rect, 0, theme.radius)
        strip = pygame.Rect(rect.left, rect.top, 6, rect.height)
        pygame.draw.rect(canvas, self.color, strip, 0, theme.radius)
        if focused:
            pygame.draw.rect(canvas, theme.accent, rect, 2, theme.radius)
        x = rect.left + 16
        if self.picture is not None:
            area = pygame.Rect(rect.right - 44, rect.top + 8, 36, 36)
            self.picture(canvas, area)
        title = fonts.styled(
            self.label, theme.item_face, 22, theme.focus if focused else theme.text
        )
        if title.get_width() > rect.width - 64:
            title = fonts.styled(
                self.label, theme.body_face, 18, theme.focus if focused else theme.text
            )
        canvas.blit(title, (x, rect.top + 8))
        y = rect.top + 14 + title.get_height()
        for line in self.lines():
            text = fonts.styled(line, theme.body_face, 16, theme.muted)
            canvas.blit(text, (x, y))
            y += text.get_height() + 1


def _dashed_rect(canvas: pygame.Surface, color: tuple[int, int, int], rect: pygame.Rect) -> None:
    for x in range(rect.left + 6, rect.right - 6, 12):
        pygame.draw.line(canvas, color, (x, rect.top), (min(x + 6, rect.right), rect.top), 2)
        pygame.draw.line(
            canvas, color, (x, rect.bottom - 1), (min(x + 6, rect.right), rect.bottom - 1), 2
        )
    for y in range(rect.top + 6, rect.bottom - 6, 12):
        pygame.draw.line(canvas, color, (rect.left, y), (rect.left, min(y + 6, rect.bottom)), 2)
        pygame.draw.line(
            canvas, color, (rect.right - 1, y), (rect.right - 1, min(y + 6, rect.bottom)), 2
        )


# ---------------------------------------------------------------------- form
class Form:
    """A column of widgets with focus, layout, scrolling and input dispatch."""

    def __init__(self, theme: Theme = THEME) -> None:
        self.theme = theme
        self.widgets: list[Widget] = []
        self.focus = 0
        self.scroll = 0
        self.area = pygame.Rect(0, 0, 0, 0)
        self.second: tuple[int, int] | None = None  # x and width of a second column
        self._dragging: Widget | None = None

    # ---------------------------------------------------------------- content
    def set(self, widgets: list[Widget]) -> None:
        """Replace the widgets; the focus stays on the widget with the same key."""
        key = self.focused.key if self.focused is not None else ""
        typing = self.editing.editing if self.editing is not None else None
        self.widgets = widgets
        same = [i for i, w in enumerate(widgets) if key and w.key == key and w.focusable]
        self.focus = same[0] if same else self._first_focusable()
        widget = self.focused
        if typing is not None and isinstance(widget, TextInput):
            widget.editing = typing  # rebuilding a screen does not end typing

    def _first_focusable(self) -> int:
        return next((i for i, w in enumerate(self.widgets) if w.focusable and w.enabled), 0)

    @property
    def focused(self) -> Widget | None:
        if 0 <= self.focus < len(self.widgets) and self.widgets[self.focus].focusable:
            return self.widgets[self.focus]
        return None

    @property
    def editing(self) -> TextInput | None:
        widget = self.focused
        return widget if isinstance(widget, TextInput) and widget.editing is not None else None

    def focus_key(self, key: str) -> bool:
        for index, widget in enumerate(self.widgets):
            if widget.key == key and widget.focusable:
                self.focus = index
                return True
        return False

    # ---------------------------------------------------------------- layout
    def layout(self, area: pygame.Rect) -> None:
        """Place the widgets in `area`, scrolled so that the focused one is visible.

        Widgets with a `span` flow side by side until the column is full (cards, buttons).
        """
        self.area = area
        theme = self.theme
        columns = [(theme.left - 40, theme.left + theme.column)]
        if self.second is not None:
            columns.append((self.second[0], self.second[0] + self.second[1]))
        cursors = [[left, 0, 0] for left, _ in columns]  # x, y, height of the current row
        places: list[tuple[int, int, int]] = []  # x, y relative to the top, width
        for widget in self.widgets:
            side = min(widget.side, len(columns) - 1)
            left, right = columns[side]
            cursor = cursors[side]
            x, y, row = cursor
            if widget.span:
                if x + widget.span > right and x > left:
                    x, y, row = left, y + row, 0
                places.append((x, y, widget.span))
                x += widget.span
                row = max(row, widget.height)
            else:
                if x > left:
                    x, y, row = left, y + row, 0
                places.append((left, y, right - left))
                y += widget.height
            cursor[:] = [x, y, row]
        total = max(y + row for _x, y, row in cursors)
        offset = self.scroll
        if places and 0 <= self.focus < len(places):
            top = places[self.focus][1]
            bottom = top + self.widgets[self.focus].height
            if top < offset:
                offset = top
            elif bottom > offset + area.height:
                offset = bottom - area.height
        self.scroll = max(0, min(offset, max(0, total - area.height)))
        for widget, (wx, wy, width) in zip(self.widgets, places, strict=True):
            widget.rect = pygame.Rect(wx, area.top + wy - self.scroll, width, widget.height)

    def visible(self, widget: Widget) -> bool:
        return widget.rect.bottom > self.area.top and widget.rect.top < self.area.bottom

    @property
    def scrolled_up(self) -> bool:
        return self.scroll > 0

    @property
    def scrolled_down(self) -> bool:
        return bool(self.widgets) and max(w.rect.bottom for w in self.widgets) > self.area.bottom

    # ---------------------------------------------------------------- navigation
    def move(self, direction: str) -> bool:
        """Focus the nearest enabled widget in that direction; up/down wrap around."""
        dx, dy = NAV[direction]
        current = self.focused
        if current is None:
            self.focus = self._first_focusable()
            return True
        cx, cy = current.rect.center
        best, best_score = None, float("inf")
        for index, widget in enumerate(self.widgets):
            if widget is current or not widget.focusable or not widget.enabled:
                continue
            wx, wy = widget.rect.center
            along = (wx - cx) * dx + (wy - cy) * dy
            if along <= 0:
                continue
            across = abs((wx - cx) * dy) + abs((wy - cy) * dx)
            score = along + 2 * across
            if score < best_score:
                best, best_score = index, score
        if best is None and dy:
            order = [i for i, w in enumerate(self.widgets) if w.focusable and w.enabled]
            if order:
                best = order[0] if dy > 0 else order[-1]
        if best is None:
            return False
        self.focus = best
        return True

    # ---------------------------------------------------------------- input
    def key(self, action: str) -> bool:
        """`action`: up, down, left, right, confirm."""
        widget = self.focused
        if action in ("left", "right", "confirm") and widget is not None and widget.on_key(action):
            return True
        if action in NAV:
            return self.move(action)
        return False

    def type(self, event: pygame.event.Event) -> None:
        widget = self.editing
        if widget is not None:
            widget.type(event)

    def widget_at(self, pos: tuple[int, int]) -> int | None:
        for index, widget in enumerate(self.widgets):
            if widget.focusable and self.visible(widget) and widget.rect.collidepoint(pos):
                return index
        return None

    def hover(self, pos: tuple[int, int]) -> None:
        if self._dragging is not None:
            self._dragging.on_drag(pos)
            return
        index = self.widget_at(pos)
        if index is not None and self.widgets[index].enabled:
            self.focus = index

    def click(self, pos: tuple[int, int], button: int) -> bool:
        index = self.widget_at(pos)
        if index is None:
            return False
        widget = self.widgets[index]
        self.focus = index
        if not widget.enabled:
            return True
        if isinstance(widget, Slider) and button == 1:
            self._dragging = widget
        return widget.on_click(pos, button)

    def release(self) -> None:
        self._dragging = None

    def wheel(self, steps: int) -> None:
        self.move("up" if steps > 0 else "down")

    def draw(self, canvas: pygame.Surface) -> None:
        clip = canvas.get_clip()
        canvas.set_clip(pygame.Rect(0, self.area.top, canvas.get_width(), self.area.height))
        for index, widget in enumerate(self.widgets):
            if self.visible(widget):
                widget.draw(canvas, self.theme, index == self.focus and widget.focusable)
        canvas.set_clip(clip)
