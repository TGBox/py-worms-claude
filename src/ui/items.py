"""List screens in the toolkit (plan 3, 20.4): `MenuItem`s become widget rows.

Many screens describe themselves as a list of `MenuItem`s ("Name: Wert", change with
left/right, optional text input). `ItemsScene` keeps that simple description but shows it like
every other screen: name left, value right, the gliding reticle, geometric focus and the
dialogs of `UiScene`. The list is rebuilt every frame, so live lists (LAN games) stay current.
"""

from dataclasses import dataclass

import pygame

from src.render import fonts
from src.scenes.ui import MenuItem
from src.settings import COLOR_TEXT
from src.ui.scene import UiScene
from src.ui.theme import Theme
from src.ui.widgets import TextInput, Widget


@dataclass(eq=False)
class ItemRow(TextInput):
    """One `MenuItem`: left/right change it, Enter confirms or starts typing."""

    item: MenuItem | None = None

    @property
    def changeable(self) -> bool:  # type: ignore[override]
        return self.item is not None and self.item.text is None and ": " in self.item.label()

    def parts(self) -> tuple[str, str]:
        assert self.item is not None
        text = self.item.label().strip()
        name, sep, value = text.partition(": ")
        return (name, value) if sep else (text, "")

    def on_key(self, action: str) -> bool:
        item = self.item
        if item is None or not item.enabled:
            return False
        if item.text is not None:
            if action == "confirm":
                self.editing = item.current_text() if item.current_text else ""
                return True
            return False
        item.change(-1 if action == "left" else 1)
        return True

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return self.on_key("confirm" if button == 1 else "left")

    def type(self, event: pygame.event.Event) -> None:
        if self.editing is None or self.item is None:
            return
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            value, self.editing = self.editing.strip(), None
            if self.item.text is not None:
                self.item.text(value)
            return
        super().type(event)

    def value(self) -> str:
        if self.editing is not None:
            return f"{self.editing}_"
        return self.parts()[1]

    def text_color(self, theme: Theme, focused: bool) -> tuple[int, int, int]:
        item = self.item
        if item is None or not item.enabled:
            return theme.disabled if item is None or item.color == COLOR_TEXT else theme.muted
        if item.color != COLOR_TEXT:  # team colours, primary actions, muted "Zurück"
            return theme.focus if focused and item.color == theme.accent else item.color
        return theme.focus if focused else theme.text

    def draw(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        rect = self.rect
        if focused and self.enabled:
            pygame.draw.rect(canvas, theme.field, rect, 0, theme.radius)
        name = self.parts()[0]
        indent = 24 if self.item is not None and self.item.label().startswith("  ") else 0
        color = self.text_color(theme, focused)
        label = fonts.styled(name, theme.item_face, 24, color)
        room = rect.width - 80 - indent
        if self.value():
            room -= fonts.styled(self.value(), theme.body_face, 22, color).get_width() + 40
        if label.get_width() > room:  # long entries: smaller, never cut off
            label = fonts.styled(name, theme.body_face, 20, color)
        canvas.blit(label, label.get_rect(midleft=(rect.left + 40 + indent, rect.centery)))
        self.draw_value(canvas, theme, focused)


class ItemsScene(UiScene):
    """A `UiScene` described by `items()` like the old list menus."""

    def items(self) -> list[MenuItem]:
        raise NotImplementedError

    def build(self) -> list[Widget]:
        rows: list[Widget] = []
        for index, item in enumerate(self.items()):
            rows.append(
                ItemRow(
                    "",
                    item.hint,
                    f"item{index}",
                    enabled=item.enabled,
                    focusable=item.enabled or bool(item.hint),
                    item=item,
                )
            )
        return rows

    @property
    def selected(self) -> int:
        self.ensure_built()
        return self.form.focus

    @selected.setter
    def selected(self, index: int) -> None:
        self.ensure_built()
        self.form.focus = index

    def after_change(self) -> None:
        self.rebuild()

    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        super().update(dt, mouse_pos)
        if self.form.editing is None and self.dialog is None:
            self.rebuild()  # live lists (found games, players) and changed labels
