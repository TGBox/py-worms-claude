"""Screen-space overlay: turn timer, teams, weapon, wind and messages (plan 3, B.7).

Layout (HUD coordinates = canvas / HUD scale, so every part grows but stays at its edge):
top centre the turn ring with team and worm, bottom left the weapon with the quick bar above,
bottom centre the teams sorted by health with a dot per worm, bottom right the wind.
`layout()` returns the rectangles in canvas pixels; a test checks that they never overlap.
"""

import math

import pygame

from src.core.constants import TOOL_ANGLES
from src.core.match import Match, Phase
from src.core.weapons import AimMode
from src.render import fonts
from src.render.cosmetics import draw_flag
from src.render.quickbar import GAP, SLOT, SLOTS, QuickBar
from src.render.weapon_icons import draw_icon
from src.settings import COLOR_ACCENT, COLOR_MUTED, COLOR_PRIMARY, COLOR_TEXT

TURN_SIZE = (310, 66)
WEAPON_SIZE = (340, 74)
WIND_SIZE = (210, 58)
DOT = 16  # px per worm dot in the team rows
TEAM_ROW = 22
MARGIN = 10
HELP_AREA = (10, 8, 400, 76)  # tastenhilfe of the match scene, in canvas pixels

PANEL = (14, 17, 26, 200)


def _panel(canvas: pygame.Surface, rect: pygame.Rect) -> None:
    surface = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(surface, PANEL, surface.get_rect(), border_radius=8)
    canvas.blit(surface, rect.topleft)


class Hud:
    def __init__(self, match: Match, view_size: tuple[int, int], scale: float = 1.0) -> None:
        """`scale` > 1 (options: HUD size) lays the HUD out on a smaller virtual screen and
        enlarges it, so every element grows while staying at its edge."""
        self.mouse_aim = False  # hints mention the mouse (plan 3, 17.1)
        self.quickbar: QuickBar | None = None  # plan 3, 17.5
        self.show_quickbar = False
        self.mouse_pos = (-1, -1)  # in HUD coordinates (canvas / scale)
        self.match = match
        self.scale = scale
        self.view_size = view_size
        self.width, self.height = (round(view_size[0] / scale), round(view_size[1] / scale))
        self._layer: pygame.Surface | None = None
        self._turn = -1
        self._turn_full = 1.0  # seconds the current turn started with (for the ring)
        self.compact = False  # narrow screen and big HUD: shorter names, smaller dots
        self.columns = (150, DOT)

    def resize(self, view_size: tuple[int, int]) -> None:
        self.view_size = view_size
        self.width, self.height = (
            round(view_size[0] / self.scale),
            round(view_size[1] / self.scale),
        )
        self._layer = None

    # ---------------------------------------------------------------- layout
    def _rects(self) -> dict[str, pygame.Rect]:
        """Rectangles in HUD coordinates."""
        teams = self.match.teams
        worms = max(len(t.worms) for t in teams)
        turn = pygame.Rect(self.width // 2 - TURN_SIZE[0] // 2, MARGIN, *TURN_SIZE)
        turn.left = max(turn.left, math.ceil((HELP_AREA[0] + HELP_AREA[2] + MARGIN) / self.scale))
        rects = {
            "turn": turn,
            "weapon": pygame.Rect(MARGIN, self.height - MARGIN - WEAPON_SIZE[1], *WEAPON_SIZE),
            "wind": pygame.Rect(
                self.width - MARGIN - WIND_SIZE[0], self.height - MARGIN - WIND_SIZE[1], *WIND_SIZE
            ),
        }
        bar = SLOTS * (SLOT + GAP) + 90  # quick bar with its label, and the hint line above
        rects["quickbar"] = pygame.Rect(MARGIN, rects["weapon"].top - 8 - SLOT - 26, bar, SLOT + 26)
        height = 12 + TEAM_ROW * len(teams)
        low = max(rects["weapon"].right, rects["quickbar"].right) + MARGIN
        high = rects["wind"].left - MARGIN
        self.compact = 150 + worms * DOT + 56 > high - low
        name, dot = (110, 12) if self.compact else (150, DOT)
        self.columns = (name, dot)
        team_rect = pygame.Rect(0, self.height - MARGIN - height, name + worms * dot + 56, height)
        team_rect.centerx = self.width // 2
        team_rect.left = max(team_rect.left, low)
        team_rect.right = min(team_rect.right, high)
        if team_rect.left < low:  # no room in the bottom row: right, above wind and quick bar
            team_rect.right = rects["wind"].right
            team_rect.bottom = min(rects["wind"].top, rects["quickbar"].top) - MARGIN
        rects["teams"] = team_rect
        return rects

    def layout(self) -> dict[str, pygame.Rect]:
        """The HUD parts in canvas pixels (tests: nothing overlaps at 100, 125 and 150 %)."""
        result = {}
        for name, rect in self._rects().items():
            result[name] = pygame.Rect(
                round(rect.x * self.scale),
                round(rect.y * self.scale),
                round(rect.width * self.scale),
                round(rect.height * self.scale),
            )
        result["help"] = pygame.Rect(*HELP_AREA)
        return result

    # ---------------------------------------------------------------- drawing
    def draw(self, canvas: pygame.Surface, ai_thinking: bool) -> None:
        if canvas.get_size() != self.view_size:
            self.resize(canvas.get_size())
        if self.match.turn_number != self._turn:
            self._turn = self.match.turn_number
            self._turn_full = max(1.0, self.match.turn_timer)
        if self.scale == 1.0:
            self._draw_all(canvas, ai_thinking)
            return
        if self._layer is None:
            self._layer = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        self._layer.fill((0, 0, 0, 0))
        self._draw_all(self._layer, ai_thinking)
        canvas.blit(pygame.transform.smoothscale(self._layer, self.view_size), (0, 0))

    def _draw_all(self, canvas: pygame.Surface, ai_thinking: bool) -> None:
        rects = self._rects()
        if self.match.phase == Phase.GAME_OVER:
            self._draw_game_over(canvas)
            return
        self._draw_turn(canvas, rects["turn"], ai_thinking)
        self._draw_teams(canvas, rects["teams"])
        self._draw_weapon(canvas, rects["weapon"])
        self._draw_wind(canvas, rects["wind"])

    def _draw_turn(self, canvas: pygame.Surface, rect: pygame.Rect, ai_thinking: bool) -> None:
        match = self.match
        team = match.active_team
        _panel(canvas, rect)
        centre = (rect.left + 36, rect.centery)
        if match.phase == Phase.AIMING:
            left, full = max(0.0, match.turn_timer), self._turn_full
            seconds = math.ceil(left)
            color = COLOR_ACCENT if seconds <= 5 else team.color
        elif match.phase == Phase.RETREAT:
            left, full = max(0.0, match.phase_timer), max(1.0, match.scheme.turn.retreat_time)
            seconds, color = math.ceil(left), COLOR_PRIMARY
        else:
            left, full, seconds, color = 0.0, 1.0, 0, COLOR_MUTED
        pygame.draw.circle(canvas, (40, 46, 62), centre, 25, 5)
        if left > 0:
            share = min(1.0, left / full)
            box = pygame.Rect(0, 0, 50, 50)
            box.center = centre
            start = math.pi / 2
            pygame.draw.arc(canvas, color, box, start, start + share * math.tau, 5)
        number = fonts.styled(str(seconds) if left > 0 else "–", "menu", 24, COLOR_TEXT)
        canvas.blit(number, number.get_rect(center=centre))
        x = rect.left + 74
        name = fonts.styled(team.name, "menu", 22, team.color)
        if name.get_width() > rect.right - x - 10:
            name = fonts.styled(team.name, "body", 18, team.color)
        canvas.blit(name, (x, rect.top + 8))
        if match.phase == Phase.AIMING:
            status = match.active_worm.name + ("  ·  KI denkt nach …" if ai_thinking else "")
        elif match.phase == Phase.RETREAT:
            status = "Rückzug!"
        else:
            status = "Warte …"
        line = fonts.styled(
            status, "body", 18, COLOR_TEXT if match.phase == Phase.AIMING else color
        )
        canvas.blit(line, (x, rect.top + 36))

    def _draw_teams(self, canvas: pygame.Surface, rect: pygame.Rect) -> None:
        teams = sorted(self.match.teams, key=lambda t: (-t.total_hp, t.name))
        _panel(canvas, rect)
        full = max(1, self.match.scheme.worms.hp)
        for i, team in enumerate(teams):
            y = rect.top + 6 + i * TEAM_ROW
            alive = team.alive
            color = team.color if alive else COLOR_MUTED
            x = rect.left + 10
            if team.profile is not None:
                draw_flag(canvas, team.profile.flag, pygame.Rect(x, y + 4, 16, 12), team.color)
                x += 20
            name = fonts.styled(team.name[: 10 if self.compact else 14], "body", 17, color)
            canvas.blit(name, (x, y + 1))
            name_width, dot = self.columns
            dots = rect.left + name_width
            for n, worm in enumerate(team.worms):
                cx, cy = dots + n * dot + dot // 2, y + TEAM_ROW // 2
                pygame.draw.circle(canvas, (40, 46, 62), (cx, cy), 7)
                if worm.alive and worm.hp > 0:
                    share = max(0.0, min(1.0, worm.hp / full))
                    fill = pygame.Rect(cx - 7, cy - 7, 14, 14)
                    cut = round(14 * (1 - share))
                    clip = canvas.get_clip()
                    canvas.set_clip(pygame.Rect(fill.left, fill.top + cut, 14, 14 - cut))
                    pygame.draw.circle(canvas, team.color, (cx, cy), 7)
                    canvas.set_clip(clip)
                pygame.draw.circle(canvas, (12, 14, 20), (cx, cy), 7, 1)
            hp = fonts.styled(str(team.total_hp), "body", 17, COLOR_TEXT if alive else COLOR_MUTED)
            canvas.blit(hp, hp.get_rect(topright=(rect.right - 10, y + 1)))

    def _draw_weapon(self, canvas: pygame.Surface, rect: pygame.Rect) -> None:
        """The selected weapon, its ammo and settings; the quick bar above it."""
        match = self.match
        team = match.active_team
        weapon = match.weapon
        _panel(canvas, rect)
        draw_icon(canvas, weapon.icon or weapon.key, (rect.left + 30, rect.top + 30), 44)
        canvas.blit(
            fonts.styled(weapon.name, "menu", 22, COLOR_TEXT), (rect.left + 60, rect.top + 6)
        )
        ammo = match.ammo(weapon)
        if ammo >= 0:
            badge = fonts.styled(f"{ammo}×", "menu", 20, COLOR_TEXT if ammo else COLOR_ACCENT)
            box = badge.get_rect(topright=(rect.right - 12, rect.top + 8)).inflate(12, 4)
            pygame.draw.rect(canvas, (40, 46, 62), box, 0, 8)
            canvas.blit(badge, badge.get_rect(center=box.center))
        details = self._weapon_details()
        if details:
            canvas.blit(
                fonts.styled(details, "body", 16, COLOR_PRIMARY), (rect.left + 60, rect.top + 33)
            )
        menu = fonts.styled(
            "Tab / Rechtsklick: Waffen  ·  F1-F8: Kategorie", "body", 15, COLOR_MUTED
        )
        canvas.blit(menu, (rect.left + 12, rect.top + 54))
        top = rect.top
        if self.show_quickbar and self.quickbar is not None:
            top = self.quickbar.draw(canvas, rect.top - 8, self.mouse_pos, rect.left)
        if match.phase == Phase.AIMING and not team.is_ai:
            label = fonts.outlined(self._hint(), 20, COLOR_TEXT)
            canvas.blit(label, (rect.left + 4, top - 24))

    def _draw_wind(self, canvas: pygame.Surface, rect: pygame.Rect) -> None:
        """Arrow with strength strokes and a few particles drifting with the wind."""
        wind = self.match.world.wind
        _panel(canvas, rect)
        canvas.blit(fonts.styled("Wind", "body", 16, COLOR_MUTED), (rect.left + 10, rect.top + 5))
        strength = min(5, round(abs(wind) * 5))
        for n in range(5):
            on = n < strength
            x = rect.right - 14 - (4 - n) * 9
            height = 6 + n * 2
            color = (COLOR_ACCENT if abs(wind) >= 0.6 else COLOR_PRIMARY) if on else (50, 56, 72)
            pygame.draw.rect(canvas, color, (x, rect.top + 20 - height, 5, height), 0, 2)
        mid, bar_y = rect.centerx, rect.top + 38
        pygame.draw.line(canvas, (50, 56, 72), (rect.left + 20, bar_y), (rect.right - 20, bar_y), 6)
        if abs(wind) > 0.01:
            color = COLOR_PRIMARY if abs(wind) < 0.6 else COLOR_ACCENT
            end = mid + int((rect.width // 2 - 26) * wind)
            pygame.draw.line(canvas, color, (mid, bar_y), (end, bar_y), 6)
            tip = 1 if wind > 0 else -1
            pygame.draw.polygon(
                canvas, color, [(end + tip * 9, bar_y), (end, bar_y - 7), (end, bar_y + 7)]
            )
            # drifting specks: positions follow the match clock, so they are the same in replays
            clock = self.match.tick / 60
            for n in range(6):
                phase = (clock * wind * 0.9 + n / 6) % 1.0
                x = rect.left + 14 + phase * (rect.width - 28)
                y = rect.top + 26 + (n * 7) % 22
                pygame.draw.circle(canvas, (200, 214, 235), (round(x), y), 1)
        pygame.draw.line(canvas, COLOR_TEXT, (mid, bar_y - 8), (mid, bar_y + 8), 2)

    def _weapon_details(self) -> str:
        match = self.match
        weapon = match.weapon
        parts = []
        if weapon.param("adjustable"):
            bounce = "niedrig" if match.bounce_low else "hoch"
            parts.append(f"Zünder {match.fuse} s (1-5) · Abprall {bounce} (+/-)")
        if weapon.behavior == "girder":
            parts.append(f"Drehung {match.tool_rotation * 180 // TOOL_ANGLES}°  (Q/E, Mausrad)")
        if weapon.needs_target:
            parts.append("Ziel gesetzt" if match.target else "Ziel: Linksklick")
        if weapon.shots_per_turn > 1:
            left = match.shots_left or weapon.shots_per_turn
            parts.append(f"{left} von {weapon.shots_per_turn} Schüssen")
        return "  ·  ".join(parts)

    def _hint(self) -> str:
        match = self.match
        weapon = match.weapon
        if weapon.needs_target and match.target is None:
            return "Linksklick: Ziel markieren"
        if self.mouse_aim:
            return {
                AimMode.CHARGED: "Leertaste oder linke Maustaste halten zum Laden",
                AimMode.ANGLE: "Leertaste oder Linksklick: Schießen",
                AimMode.TARGET_POINT: "Linksklick: Ziel wählen",
                AimMode.NONE: "Leertaste oder Linksklick: Benutzen",
            }[weapon.aim]
        return {
            AimMode.CHARGED: "Leertaste halten zum Laden",
            AimMode.ANGLE: "Leertaste: Schießen",
            AimMode.TARGET_POINT: "Linksklick: Ziel wählen",
            AimMode.NONE: "Leertaste: Benutzen",
        }[weapon.aim]

    def draw_summary(self, canvas: pygame.Surface, lines: list[str], left: float) -> None:
        """What happened in the last turn (damage, deaths, chains, crates)."""
        width = 300
        rect = pygame.Rect(self.width // 2 - width // 2, 86, width, 34 + 24 * len(lines))
        _panel(canvas, rect)
        title = fonts.text("Zug-Bilanz", 22, COLOR_MUTED)
        canvas.blit(title, title.get_rect(midtop=(rect.centerx, rect.top + 8)))
        for i, line in enumerate(lines):
            label = fonts.text(line, 22, COLOR_TEXT)
            canvas.blit(label, label.get_rect(midtop=(rect.centerx, rect.top + 32 + 24 * i)))

    def draw_message(self, canvas: pygame.Surface, text: str, alpha: float) -> None:
        """Big centred announcement (chains, crates)."""
        label = fonts.outlined(text, 44, COLOR_ACCENT)
        label.set_alpha(int(255 * max(0.0, min(1.0, alpha))))
        canvas.blit(label, label.get_rect(center=(self.width // 2, 120)))

    def _draw_game_over(self, canvas: pygame.Surface) -> None:
        """The winner's banner across the screen; the worms dance behind it (plan 3, B.7)."""
        winner = self.match.winner
        color = winner.color if winner is not None else COLOR_TEXT
        band = pygame.Rect(0, self.height // 2 - 70, self.width, 120)
        shade = pygame.Surface(band.size, pygame.SRCALPHA)
        shade.fill((8, 10, 16, 200))
        canvas.blit(shade, band.topleft)
        for y in (band.top, band.bottom - 4):
            pygame.draw.rect(canvas, color, (0, y, self.width, 4))
        text = "Unentschieden!" if winner is None else f"{winner.name} gewinnt!"
        title = fonts.styled(text, "logo", 56, color)
        canvas.blit(title, title.get_rect(center=(self.width // 2, band.centery - 12)))
        hint = fonts.styled(
            "Enter: Ergebnis  ·  R: Wiederholung  ·  G: GIF", "body", 20, COLOR_TEXT
        )
        canvas.blit(hint, hint.get_rect(center=(self.width // 2, band.bottom - 22)))
