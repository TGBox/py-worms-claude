"""Screens in the style of the main menu (plan 3, B.2).

`draw_chrome` paints what every menu shares: the blurred battle behind, the dark side panel, the
title and the footer. `UiScene` adds a form of widgets, tabs, the gliding reticle cursor and the
usual keys (arrows, Enter, Esc, Tab).
"""

import dataclasses
from collections.abc import Callable

import pygame

from src import display
from src.controls import Action, get_controls
from src.options import get_options
from src.render import fonts
from src.render.title import side_shade
from src.scenes.base import Scene
from src.ui import backdrop
from src.ui.cursor import GlideCursor
from src.ui.theme import THEME, Theme
from src.ui.widgets import Form, Widget

DIALOG_WIDTH = 540
PANEL_SOLID = 640
PANEL_FADE = 340
TITLE_SIZE = 46
_shade: pygame.Surface | None = None


def panel_shade(size: tuple[int, int]) -> pygame.Surface:
    global _shade
    if _shade is None or _shade.get_height() != size[1]:
        _shade = side_shade(size, PANEL_SOLID, PANEL_FADE)
    return _shade


def draw_chrome(
    canvas: pygame.Surface, title: str, subtitle: str = "", theme: Theme = THEME
) -> int:
    """Background, side panel, title and subtitle; returns the y where the content starts."""
    backdrop.draw(canvas)
    canvas.blit(panel_shade(canvas.get_size()), (0, 0))
    label = fonts.styled(title, theme.title_face, TITLE_SIZE, theme.focus)
    canvas.blit(label, (theme.left - 34, 30))
    y = 30 + label.get_height()
    if subtitle:
        sub = fonts.styled(subtitle, theme.body_face, 19, theme.muted)
        canvas.blit(sub, (theme.left - 32, y - 4))
        y += sub.get_height()
    return max(theme.top - 20, y + 16)


def draw_footer(
    canvas: pygame.Surface,
    lines: tuple[str, ...],
    hint: str = "",
    message: str = "",
    theme: Theme = THEME,
) -> int:
    """Hint (or a short message) above the footer lines, bottom left; returns the top used."""
    height = canvas.get_height()
    y = height - 16 - 22 * len(lines)
    for index, line in enumerate(lines):
        label = fonts.styled(line, theme.body_face, 17, theme.text if index == 0 else theme.muted)
        canvas.blit(label, (theme.left - 32, y + index * 22))
    text, color = (message, theme.focus) if message else (hint, theme.accent)
    if text:
        label = fonts.styled(text, theme.item_face, 20, color)
        y -= label.get_height() + 6
        canvas.blit(label, (theme.left - 32, y))
    return y


def draw_more(
    canvas: pygame.Surface, x: int, y: int, up: bool, label: str = "mehr", theme: Theme = THEME
) -> None:
    """A small triangle (the typefaces have no arrow glyphs) and a word: more above/below."""
    tip, base = (y, y + 7) if up else (y + 7, y)
    pygame.draw.polygon(canvas, theme.muted, [(x, base), (x + 10, base), (x + 5, tip)])
    if label:
        text = fonts.styled(label, theme.body_face, 16, theme.muted)
        canvas.blit(text, text.get_rect(midleft=(x + 16, y + 3)))


def draw_tabs(
    canvas: pygame.Surface, names: tuple[str, ...], active: int, y: int, theme: Theme = THEME
) -> list[pygame.Rect]:
    rects = []
    x = theme.left - 34
    for index, name in enumerate(names):
        on = index == active
        label = fonts.styled(name, "menu-medium", 19, theme.focus if on else theme.muted)
        rect = pygame.Rect(x, y, label.get_width() + 24, 32)
        pygame.draw.rect(canvas, theme.field if on else theme.panel, rect, 0, 16)
        if on:
            pygame.draw.rect(canvas, theme.accent, rect, 2, 16)
        canvas.blit(label, label.get_rect(center=rect.center))
        rects.append(rect)
        x = rect.right + 8
    return rects


class UiScene(Scene):
    """A screen built from widgets. Subclasses implement `build()` and `back()`."""

    title = ""
    subtitle = ""
    footer: tuple[str, ...] = ("Pfeile: wählen und ändern  ·  Enter: auslösen  ·  ESC: zurück",)
    tabs: tuple[str, ...] = ()

    def __init__(self) -> None:
        super().__init__()
        self.theme = THEME
        self.form = Form(self.theme)
        self.tab = 0
        self.tab_rects: list[pygame.Rect] = []
        self.cursor = GlideCursor(calm=get_options().effect_factor <= 0)
        self.message = ""
        self.message_time = 0.0
        self._built = False  # built on first use: subclasses set their state after super()
        self.dialog: Form | None = None  # a small window over the screen (details, questions)
        self.dialog_title = ""
        self._dialog_build: Callable[[], list[Widget]] | None = None

    # ---------------------------------------------------------------- content
    def build(self) -> list[Widget]:
        raise NotImplementedError

    def rebuild(self) -> None:
        self._built = True
        self.form.set(self.build())
        if self.dialog is not None and self._dialog_build is not None:
            self.dialog.set(self._dialog_build())

    def resize(self, size: tuple[int, int]) -> None:
        if self._built:
            self.rebuild()  # dialogs are centred on the new width, notes show the size

    # ---------------------------------------------------------------- dialog
    def open_dialog(self, title: str, build: Callable[[], list[Widget]]) -> None:
        """Show a small window with its own widgets; ESC or `close_dialog` closes it."""
        panel = self.dialog_rect()
        theme = dataclasses.replace(self.theme, left=panel.left + 52, column=panel.width - 76)
        self.dialog = Form(theme)
        self.dialog_title = title
        self._dialog_build = build
        self.dialog.set(build())

    def close_dialog(self) -> None:
        self.dialog = None
        self._dialog_build = None
        self.rebuild()

    def dialog_rect(self) -> pygame.Rect:
        height = 480
        if self.dialog is not None:  # as tall as its rows (side-by-side buttons share one)
            widgets = self.dialog.widgets
            rows = sum(w.height for w in widgets if not w.span)
            rows += max((w.height for w in widgets if w.span), default=0)
            height = min(520, 104 + rows)
        centre = display.width() // 2
        return pygame.Rect(centre - DIALOG_WIDTH // 2, 360 - height // 2, DIALOG_WIDTH, height)

    def ensure_built(self) -> None:
        if not self._built:
            self.rebuild()

    def back(self) -> None:
        self.quit_requested = True

    def notify(self, text: str) -> None:
        self.message, self.message_time = text, 3.0

    def switch_tab(self, index: int) -> None:
        if not self.tabs:
            return
        self.tab = index % len(self.tabs)
        self.form.focus = 0
        self.form.scroll = 0
        self.rebuild()

    # ---------------------------------------------------------------- input
    def handle_event(self, event: pygame.event.Event) -> None:
        self.ensure_built()
        form = self.dialog or self.form
        closing = event.type == pygame.KEYDOWN and get_controls().matches(Action.BACK, event.key)
        if self.dialog is not None and form.editing is None and closing:
            self.close_dialog()
            return
        if event.type == pygame.KEYDOWN and form.editing is not None:
            form.type(event)
            self.after_change()
            return
        if event.type == pygame.KEYDOWN:
            self._key(event.key)
        elif event.type == pygame.MOUSEMOTION:
            form.hover(event.pos)
            if form._dragging is not None:
                self.after_change()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
            for index, rect in enumerate(self.tab_rects if self.dialog is None else ()):
                if rect.collidepoint(event.pos):
                    self.switch_tab(index)
                    return
            if form.click(event.pos, event.button):
                self.after_change()
        elif event.type == pygame.MOUSEBUTTONUP:
            form.release()
        elif event.type == pygame.MOUSEWHEEL:
            form.wheel(event.y)

    def _key(self, key: int) -> None:
        controls = get_controls()
        form = self.dialog or self.form
        if key == pygame.K_TAB and self.tabs and self.dialog is None:
            shift = pygame.key.get_mods() & pygame.KMOD_SHIFT
            self.switch_tab(self.tab + (-1 if shift else 1))
            return
        if controls.matches(Action.BACK, key):
            self.back()
            return
        for action, name in (
            (Action.MENU_UP, "up"),
            (Action.MENU_DOWN, "down"),
            (Action.MENU_LEFT, "left"),
            (Action.MENU_RIGHT, "right"),
            (Action.CONFIRM, "confirm"),
        ):
            if controls.matches(action, key):
                if form.key(name):
                    self.after_change()
                return
        self.extra_key(key)

    def extra_key(self, key: int) -> None:
        """Keys without a meaning in the form (subclasses: shortcuts)."""

    def after_change(self) -> None:
        """A widget changed a value (subclasses: save, rebuild dependent rows)."""

    # ---------------------------------------------------------------- frame
    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        self.ensure_built()
        self.message_time = max(0.0, self.message_time - dt)
        self.cursor.update(dt)

    def draw(self, canvas: pygame.Surface) -> None:
        self.ensure_built()
        theme = self.theme
        top = draw_chrome(canvas, self.title, self.subtitle, theme)
        if self.tabs:
            self.tab_rects = draw_tabs(canvas, self.tabs, self.tab, top - 4, theme)
            top += 44
        focused = self.form.focused
        hint = focused.hint if focused is not None else ""
        message = self.message if self.message_time > 0 else ""
        bottom = draw_footer(canvas, self.footer, hint, message, theme)
        self.form.layout(pygame.Rect(theme.left - 40, top, theme.column + 40, bottom - top - 12))
        self.draw_under(canvas)
        self.form.draw(canvas)
        if self.form.scrolled_up:
            draw_more(canvas, theme.left, top - 14, up=True)
        if self.form.scrolled_down:
            draw_more(canvas, theme.left, bottom - 10, up=False)
        target = None
        if focused is not None and self.form.visible(focused) and not focused.marks_focus:
            target = (focused.rect.left + 16, focused.rect.centery)
        if self.dialog is None:
            self.cursor.aim(target)
            self.cursor.draw(canvas)
        self.draw_extra(canvas)
        if self.dialog is not None:
            self.draw_dialog(canvas)

    def draw_dialog(self, canvas: pygame.Surface) -> None:
        dialog = self.dialog
        assert dialog is not None
        theme = dialog.theme
        veil = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        veil.fill((6, 9, 18, 170))
        canvas.blit(veil, (0, 0))
        panel = self.dialog_rect()
        pygame.draw.rect(canvas, self.theme.panel, panel, 0, 14)
        pygame.draw.rect(canvas, self.theme.field_edge, panel, 2, 14)
        title = fonts.styled(self.dialog_title, theme.item_face, 30, theme.focus)
        canvas.blit(title, (panel.left + 24, panel.top + 18))
        area = pygame.Rect(panel.left + 12, panel.top + 70, panel.width - 24, panel.height - 86)
        dialog.layout(area)
        dialog.draw(canvas)
        focused = dialog.focused
        if focused is not None and focused.hint:
            hint = fonts.styled(focused.hint, theme.body_face, 17, theme.accent)
            canvas.blit(hint, (panel.left + 24, panel.bottom + 10))

    def draw_under(self, canvas: pygame.Surface) -> None:
        """Panels behind the widgets (after layout, so widget rects are known)."""

    def draw_extra(self, canvas: pygame.Surface) -> None:
        """Anything a screen shows next to the column (previews, pictures)."""
