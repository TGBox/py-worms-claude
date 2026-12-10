"""Weapon menu: a grid with one row per category (F1-F8 like the classic), usable with the
keyboard (arrows, Enter, F-keys) and the mouse (hover, click). Long categories wrap onto
further lines of at most MAX_COLUMNS cells."""

import pygame

from src.core.match import Match
from src.core.weapons import Category, WeaponDef, all_weapons
from src.render import fonts
from src.render.weapon_icons import draw_icon
from src.settings import COLOR_ACCENT, COLOR_MUTED, COLOR_PRIMARY, COLOR_TEXT

CELL = 46
HEADER = 54  # F-key column
TITLE = 34
PANEL = (14, 17, 26, 225)
CATEGORIES = tuple(Category)
MAX_COLUMNS = 10


def category_weapons(category: Category) -> list[WeaponDef]:
    return [w for w in all_weapons() if w.category == category]


def menu_lines() -> list[tuple[int, list[WeaponDef]]]:
    """(category index, weapons) per drawn line; empty categories keep one empty line."""
    lines: list[tuple[int, list[WeaponDef]]] = []
    for index, category in enumerate(CATEGORIES):
        weapons = category_weapons(category)
        for start in range(0, max(1, len(weapons)), MAX_COLUMNS):
            lines.append((index, weapons[start : start + MAX_COLUMNS]))
    return lines


class WeaponMenu:
    def __init__(self, match: Match, view_size: tuple[int, int]) -> None:
        self.match = match
        self.width, self.height = view_size
        self.open = False
        self.row = 0
        self.col = 0
        self.hover: WeaponDef | None = None

    # ------------------------------------------------------------- layout
    @property
    def columns(self) -> int:
        return max(1, max(len(weapons) for _, weapons in menu_lines()))

    @property
    def rect(self) -> pygame.Rect:
        width = HEADER + self.columns * CELL + 12
        height = TITLE + len(menu_lines()) * CELL + 10
        return pygame.Rect(self.width - width - 10, 84, width, height)

    def cell_rect(self, row: int, col: int) -> pygame.Rect:
        rect = self.rect
        return pygame.Rect(
            rect.left + HEADER + col * CELL, rect.top + TITLE + row * CELL, CELL - 4, CELL - 4
        )

    def weapon_at_cell(self, row: int, col: int) -> WeaponDef | None:
        lines = menu_lines()
        if not 0 <= row < len(lines):
            return None
        weapons = lines[row][1]
        return weapons[col] if 0 <= col < len(weapons) else None

    def weapon_at(self, pos: tuple[int, int]) -> WeaponDef | None:
        for row, (_, weapons) in enumerate(menu_lines()):
            for col in range(len(weapons)):
                if self.cell_rect(row, col).collidepoint(pos):
                    return self.weapon_at_cell(row, col)
        return None

    # ------------------------------------------------------------- control
    def toggle(self) -> None:
        self.open = not self.open
        if self.open:
            self._cursor_to(self.match.active_team.weapon_key)

    def _cursor_to(self, key: str) -> None:
        for row, (_, weapons) in enumerate(menu_lines()):
            for col, weapon in enumerate(weapons):
                if weapon.key == key:
                    self.row, self.col = row, col
                    return

    def move(self, dx: int, dy: int) -> None:
        """Arrow keys: rows wrap around, empty categories are skipped."""
        lines = menu_lines()
        if dy:
            for _ in range(len(lines)):
                self.row = (self.row + dy) % len(lines)
                if lines[self.row][1]:
                    break
        count = len(lines[self.row][1])
        if dx:
            self.col = (self.col + dx) % max(1, count)
        self.col = min(self.col, max(0, count - 1))

    def cursor_weapon(self) -> WeaponDef | None:
        return self.weapon_at_cell(self.row, self.col)

    def category_key(self, index: int) -> str | None:
        """F-key: the next available weapon of that category after the selected one."""
        if not 0 <= index < len(CATEGORIES):
            return None
        weapons = category_weapons(CATEGORIES[index])
        current = self.match.active_team.weapon_key
        keys = [w.key for w in weapons]
        start = keys.index(current) + 1 if current in keys else 0
        for offset in range(len(weapons)):
            weapon = weapons[(start + offset) % len(weapons)]
            if self.match.is_available(weapon):
                return weapon.key
        return None

    # ---------------------------------------------------------------- draw
    def draw(self, canvas: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        if not self.open:
            return
        match = self.match
        rect = self.rect
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, PANEL, panel.get_rect(), border_radius=10)
        canvas.blit(panel, rect.topleft)
        self.hover = self.weapon_at(mouse_pos)
        shown = self.hover or self.cursor_weapon()
        if shown is not None:
            title = fonts.text(
                f"{shown.name}  ·  {self._info(shown) or 'unbegrenzt'}", 24, COLOR_TEXT
            )
            canvas.blit(title, (rect.left + 12, rect.top + 9))
        selected = match.active_team.weapon_key
        previous = -1
        for row, (index, weapons) in enumerate(menu_lines()):
            y = rect.top + TITLE + row * CELL
            if index != previous:  # label only on a category's first line
                color = COLOR_TEXT if weapons else COLOR_MUTED
                canvas.blit(fonts.text(f"F{index + 1}", 20, color), (rect.left + 10, y + 6))
                name = fonts.text(CATEGORIES[index].value[:5], 14, COLOR_MUTED)
                canvas.blit(name, (rect.left + 10, y + 24))
            previous = index
            for col, weapon in enumerate(weapons):
                cell = self.cell_rect(row, col)
                available = match.is_available(weapon)
                base = (44, 52, 72) if available else (40, 44, 56)
                pygame.draw.rect(canvas, base, cell, 0, 6)
                draw_icon(canvas, weapon.icon or weapon.key, (cell.centerx, cell.centery - 3), 38)
                if not available:
                    shade = pygame.Surface(cell.size, pygame.SRCALPHA)
                    shade.fill((10, 12, 18, 120))
                    canvas.blit(shade, cell.topleft)
                info = self._info(weapon)
                if info:
                    text = fonts.outlined(info, 16, COLOR_TEXT if available else COLOR_MUTED)
                    canvas.blit(text, text.get_rect(bottomright=(cell.right - 2, cell.bottom)))
                if weapon.key == selected:
                    pygame.draw.rect(canvas, COLOR_ACCENT, cell.inflate(4, 4), 2, 7)
                if (row, col) == (self.row, self.col) or weapon is self.hover:
                    pygame.draw.rect(canvas, COLOR_PRIMARY, cell.inflate(2, 2), 2, 6)

    def _info(self, weapon: WeaponDef) -> str:
        match = self.match
        ammo = match.ammo(weapon)
        delay = match.scheme.weapon(weapon.key).delay
        if ammo != 0 and match.round_number <= delay:
            return f"ab R{delay + 1}"
        return "" if ammo < 0 else f"{ammo}x"
