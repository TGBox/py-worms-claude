"""Weapon menu (plan 3, B.3.3): categories with full names on the left, large cells, an info
panel with a sentence and the key numbers of the weapon under the cursor.

By default only weapons that can be used now, or later in this match ("ab Runde N"), are shown;
a key (`0`, bindable) shows all. The panel glides in from the right. Keyboard (arrows, Enter,
F-keys) and mouse (hover, click, wheel) both work.
"""

import pygame

from src.core.match import Match
from src.core.weapons import AimMode, Category, WeaponDef, all_weapons
from src.render import fonts
from src.render.weapon_icons import draw_icon
from src.settings import COLOR_ACCENT, COLOR_PRIMARY
from src.ui.theme import CHALK, HEADING, MUTED, STONE

CELL = 46
LABEL = 132  # category column
TITLE = 36
INFO = 92  # info panel below the grid
BOTTOM = 650  # the menu ends above the wind display
MARGIN = 12
MAX_COLUMNS = 8
TOP = 84
CATEGORIES = tuple(Category)
PANEL = (14, 19, 33, 236)
CELL_COLOR = (36, 44, 64)
CELL_DIM = (28, 32, 44)
SLIDE_TIME = 0.15
AIM_HINTS = {
    AimMode.CHARGED: "Zielen, Leertaste oder linke Maustaste halten und loslassen",
    AimMode.ANGLE: "Zielen, dann Leertaste oder Linksklick",
    AimMode.TARGET_POINT: "Linksklick auf das Ziel",
    AimMode.NONE: "Leertaste oder Linksklick zum Benutzen",
}


def category_weapons(category: Category) -> list[WeaponDef]:
    return [w for w in all_weapons() if w.category == category]


class WeaponMenu:
    def __init__(self, match: Match, view_size: tuple[int, int]) -> None:
        self.match = match
        self.width, self.height = view_size
        self.open = False
        self.show_all = False
        self.row = 0
        self.col = 0
        self.hover: WeaponDef | None = None
        self.slide = 0.0  # 0 = hidden on the right, 1 = fully in
        self.scroll = 0  # first visible line
        self.on_pin: object = None  # callable(key) set by the scene (quick bar, 17.5)

    # ------------------------------------------------------------- content
    def shown(self, weapon: WeaponDef) -> bool:
        """Usable now or later in this match; everything with `show_all`."""
        if self.show_all:
            return True
        match = self.match
        return match.is_available(weapon) or match.ammo(weapon) != 0

    def lines(self) -> list[tuple[int, list[WeaponDef]]]:
        """(category index, weapons) per drawn line; categories without weapons are left out."""
        result: list[tuple[int, list[WeaponDef]]] = []
        for index, category in enumerate(CATEGORIES):
            weapons = [w for w in category_weapons(category) if self.shown(w)]
            for start in range(0, len(weapons), MAX_COLUMNS):
                result.append((index, weapons[start : start + MAX_COLUMNS]))
        return result

    # ------------------------------------------------------------- layout
    @property
    def columns(self) -> int:
        return max([1, *(len(weapons) for _, weapons in self.lines())])

    def visible_lines(self) -> int:
        bottom = min(BOTTOM, self.height - 70)  # leave the HUD free
        return max(3, (bottom - TOP - TITLE - INFO - 2 * MARGIN) // CELL)

    @property
    def rect(self) -> pygame.Rect:
        width = LABEL + MAX_COLUMNS * CELL + 2 * MARGIN
        lines = min(len(self.lines()), self.visible_lines())
        height = TITLE + max(1, lines) * CELL + INFO + 2 * MARGIN
        offset = round((1 - self._eased()) * (width + 20))
        return pygame.Rect(self.width - width - 10 + offset, TOP, width, height)

    def _eased(self) -> float:
        t = self.slide
        return 1 - (1 - t) ** 3

    def cell_rect(self, row: int, col: int) -> pygame.Rect:
        """Cell of a line (row = index in `lines()`), scrolled."""
        rect = self.rect
        y = rect.top + MARGIN + TITLE + (row - self.scroll) * CELL
        return pygame.Rect(rect.left + MARGIN + LABEL + col * CELL, y, CELL - 6, CELL - 6)

    def rect_of(self, key: str) -> pygame.Rect | None:
        for row, (_, weapons) in enumerate(self.lines()):
            for col, weapon in enumerate(weapons):
                if weapon.key == key:
                    return self.cell_rect(row, col)
        return None

    def weapon_at_cell(self, row: int, col: int) -> WeaponDef | None:
        lines = self.lines()
        if not 0 <= row < len(lines):
            return None
        weapons = lines[row][1]
        return weapons[col] if 0 <= col < len(weapons) else None

    def _visible_rows(self) -> range:
        return range(self.scroll, min(len(self.lines()), self.scroll + self.visible_lines()))

    def weapon_at(self, pos: tuple[int, int]) -> WeaponDef | None:
        lines = self.lines()
        for row in self._visible_rows():
            for col in range(len(lines[row][1])):
                if self.cell_rect(row, col).collidepoint(pos):
                    return self.weapon_at_cell(row, col)
        return None

    # ------------------------------------------------------------- control
    def toggle(self) -> None:
        self.open = not self.open
        if self.open:
            self._cursor_to(self.match.active_team.weapon_key)

    def toggle_all(self) -> None:
        current = self.cursor_weapon()
        self.show_all = not self.show_all
        if current is not None:
            self._cursor_to(current.key)
        self._clamp_cursor()

    def _cursor_to(self, key: str) -> None:
        for row, (_, weapons) in enumerate(self.lines()):
            for col, weapon in enumerate(weapons):
                if weapon.key == key:
                    self.row, self.col = row, col
                    self._follow()
                    return
        self.row = self.col = 0
        self._follow()

    def _clamp_cursor(self) -> None:
        lines = self.lines()
        self.row = max(0, min(self.row, len(lines) - 1))
        count = len(lines[self.row][1]) if lines else 0
        self.col = max(0, min(self.col, count - 1))
        self._follow()

    def _follow(self) -> None:
        """Scroll so that the cursor line is visible."""
        visible = self.visible_lines()
        if self.row < self.scroll:
            self.scroll = self.row
        elif self.row >= self.scroll + visible:
            self.scroll = self.row - visible + 1
        self.scroll = max(0, min(self.scroll, max(0, len(self.lines()) - visible)))

    def move(self, dx: int, dy: int) -> None:
        """Arrow keys: lines wrap around, the column stays as close as possible."""
        lines = self.lines()
        if not lines:
            return
        if dy:
            self.row = (self.row + dy) % len(lines)
        count = len(lines[self.row][1])
        if dx:
            self.col = (self.col + dx) % max(1, count)
        self.col = min(self.col, max(0, count - 1))
        self._follow()

    def wheel(self, steps: int) -> None:
        self.scroll = max(
            0, min(self.scroll - steps, max(0, len(self.lines()) - self.visible_lines()))
        )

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

    def update(self, dt: float, calm: bool = False) -> None:
        target = 1.0 if self.open else 0.0
        if calm:
            self.slide = target
        elif self.slide < target:
            self.slide = min(target, self.slide + dt / SLIDE_TIME)
        else:
            self.slide = max(target, self.slide - dt / SLIDE_TIME)

    # ---------------------------------------------------------------- draw
    def draw(self, canvas: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        if not self.open and self.slide <= 0:
            return
        if self.open and self.slide <= 0:
            self.slide = 0.01  # opened without update (tests): start gliding
        match = self.match
        rect = self.rect
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, PANEL, panel.get_rect(), border_radius=12)
        canvas.blit(panel, rect.topleft)
        title = fonts.styled("Waffen", "menu", 22, CHALK)
        canvas.blit(title, (rect.left + MARGIN, rect.top + MARGIN - 4))
        toggle = "0: nur verfügbare" if self.show_all else "0: alle Waffen zeigen"
        hint = fonts.styled(toggle, "body", 16, MUTED)
        canvas.blit(hint, hint.get_rect(topright=(rect.right - MARGIN, rect.top + MARGIN + 6)))
        self.hover = self.weapon_at(mouse_pos)
        selected = match.active_team.weapon_key
        lines = self.lines()
        previous = -1
        for row in self._visible_rows():
            index, weapons = lines[row]
            y = self.cell_rect(row, 0).top
            if index != previous:  # label only on a category's first visible line
                key = fonts.styled(f"F{index + 1}", "menu", 16, HEADING)
                canvas.blit(key, (rect.left + MARGIN, y + 1))
                name = fonts.styled(CATEGORIES[index].value, "body", 16, STONE)
                canvas.blit(name, (rect.left + MARGIN, y + 19))
            previous = index
            for col, weapon in enumerate(weapons):
                self._draw_cell(canvas, self.cell_rect(row, col), weapon, selected, row, col)
        if not lines:
            empty = fonts.styled("Keine Waffen – 0 zeigt alle", "body", 18, MUTED)
            canvas.blit(empty, (rect.left + MARGIN, rect.top + MARGIN + TITLE))
        if self.scroll > 0 or self.scroll + self.visible_lines() < len(lines):
            more = fonts.styled("Mausrad: weitere Waffen", "body", 15, MUTED)
            canvas.blit(more, (rect.left + MARGIN, rect.bottom - INFO - MARGIN - 4))
        shown = self.hover or self.cursor_weapon()
        if shown is not None:
            self._draw_info(canvas, rect, shown)

    def _draw_cell(
        self,
        canvas: pygame.Surface,
        cell: pygame.Rect,
        weapon: WeaponDef,
        selected: str,
        row: int,
        col: int,
    ) -> None:
        available = self.match.is_available(weapon)
        pygame.draw.rect(canvas, CELL_COLOR if available else CELL_DIM, cell, 0, 8)
        draw_icon(canvas, weapon.icon or weapon.key, (cell.centerx, cell.centery - 2), 36)
        if not available:
            shade = pygame.Surface(cell.size, pygame.SRCALPHA)
            shade.fill((10, 12, 18, 140))
            canvas.blit(shade, cell.topleft)
        badge = self._badge(weapon)
        if badge:
            text = fonts.outlined(badge, 16, CHALK if available else MUTED)
            canvas.blit(text, text.get_rect(bottomright=(cell.right - 2, cell.bottom)))
        if weapon.key == selected:
            pygame.draw.rect(canvas, COLOR_ACCENT, cell.inflate(6, 6), 2, 9)
        if (row, col) == (self.row, self.col) or weapon is self.hover:
            pygame.draw.rect(canvas, COLOR_PRIMARY, cell.inflate(2, 2), 2, 8)

    def _draw_info(self, canvas: pygame.Surface, rect: pygame.Rect, weapon: WeaponDef) -> None:
        top = rect.bottom - INFO - MARGIN + 6
        pygame.draw.line(
            canvas, (48, 58, 84), (rect.left + MARGIN, top - 6), (rect.right - MARGIN, top - 6)
        )
        draw_icon(canvas, weapon.icon or weapon.key, (rect.left + MARGIN + 32, top + 36), 64)
        x = rect.left + MARGIN + 76
        width = rect.right - MARGIN - x
        name = fonts.styled(weapon.name, "menu", 20, CHALK)
        canvas.blit(name, (x, top - 4))
        y = top - 4 + name.get_height() - 2
        for line in wrap(weapon.text, "body", 16, width)[:2]:
            label = fonts.styled(line, "body", 16, STONE)
            canvas.blit(label, (x, y))
            y += label.get_height() - 3
        facts = fonts.styled(self.facts(weapon), "body", 15, MUTED)
        canvas.blit(facts, (x, y + 1))
        how = fonts.styled(AIM_HINTS[weapon.aim], "body", 15, HEADING)
        canvas.blit(how, (x, y + 19))

    # ------------------------------------------------------------- texts
    def _badge(self, weapon: WeaponDef) -> str:
        match = self.match
        ammo = match.ammo(weapon)
        delay = match.scheme.weapon(weapon.key).delay
        if ammo != 0 and match.round_number <= delay:
            return f"R{delay + 1}"
        return "" if ammo < 0 else f"{ammo}x"

    def facts(self, weapon: WeaponDef) -> str:
        """Key numbers and the state: "Schaden 50 · Radius 40 · Munition ∞ · verfügbar"."""
        match = self.match
        parts = []
        damage, radius = weapon.param("damage"), weapon.param("radius")
        if damage:
            parts.append(f"Schaden {damage}")
        if radius:
            parts.append(f"Radius {radius}")
        if weapon.shots_per_turn > 1:
            parts.append(f"{weapon.shots_per_turn} Schüsse")
        ammo = match.ammo(weapon)
        parts.append("Munition ∞" if ammo < 0 else f"Munition {ammo}")
        delay = match.scheme.weapon(weapon.key).delay
        if match.is_available(weapon):
            parts.append("verfügbar")
        elif ammo != 0 and match.round_number <= delay:
            parts.append(f"ab Runde {delay + 1}")
        elif ammo == 0:
            parts.append("keine Munition")
        else:
            parts.append("gerade gesperrt")
        return "  ·  ".join(parts)


def wrap(text: str, face: str, size: int, width: int) -> list[str]:
    """Split a sentence into lines that fit `width` pixels."""
    font = fonts.face(face, size)
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if font.size(candidate)[0] <= width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines
