"""Screen-space overlay: timer, teams, weapons, wind and messages (German UI)."""

import math

import pygame

from src.core.constants import TOOL_ANGLES
from src.core.match import Match, Phase
from src.core.weapons import AimMode
from src.render import fonts
from src.render.cosmetics import draw_flag
from src.render.quickbar import QuickBar
from src.render.weapon_icons import draw_icon
from src.settings import COLOR_ACCENT, COLOR_MUTED, COLOR_PRIMARY, COLOR_TEXT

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

    def resize(self, view_size: tuple[int, int]) -> None:
        self.view_size = view_size
        self.width, self.height = (
            round(view_size[0] / self.scale),
            round(view_size[1] / self.scale),
        )
        self._layer = None

    def draw(self, canvas: pygame.Surface, ai_thinking: bool) -> None:
        if canvas.get_size() != self.view_size:
            self.resize(canvas.get_size())
        if self.scale == 1.0:
            self._draw_all(canvas, ai_thinking)
            return
        if self._layer is None:
            self._layer = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        self._layer.fill((0, 0, 0, 0))
        self._draw_all(self._layer, ai_thinking)
        canvas.blit(pygame.transform.smoothscale(self._layer, self.view_size), (0, 0))

    def _draw_all(self, canvas: pygame.Surface, ai_thinking: bool) -> None:
        self._draw_turn_info(canvas, ai_thinking)
        self._draw_teams(canvas)
        self._draw_weapons(canvas)
        self._draw_wind(canvas)
        if self.match.phase == Phase.GAME_OVER:
            self._draw_game_over(canvas)

    def _draw_turn_info(self, canvas: pygame.Surface, ai_thinking: bool) -> None:
        match = self.match
        if match.phase == Phase.GAME_OVER:
            return
        team = match.active_team
        rect = pygame.Rect(self.width // 2 - 170, 10, 340, 64)
        _panel(canvas, rect)
        title = fonts.text(f"{team.name}: {match.active_worm.name}", 28, team.color)
        canvas.blit(title, title.get_rect(midtop=(rect.centerx, rect.top + 8)))
        if match.phase == Phase.AIMING:
            seconds = max(0, math.ceil(match.turn_timer))
            color = COLOR_ACCENT if seconds <= 5 else COLOR_TEXT
            status = f"{seconds} s"
            if ai_thinking:
                status += "  ·  KI denkt nach ..."
        elif match.phase == Phase.RETREAT:
            color, status = COLOR_PRIMARY, f"Rückzug! {max(0, math.ceil(match.phase_timer))} s"
        else:
            color, status = COLOR_MUTED, "Warte ..."
        line = fonts.text(status, 24, color)
        canvas.blit(line, line.get_rect(midtop=(rect.centerx, rect.top + 36)))

    def _draw_teams(self, canvas: pygame.Surface) -> None:
        teams = self.match.teams
        bar_width = 220
        rect = pygame.Rect(self.width // 2 - bar_width // 2 - 90, 0, bar_width + 180, 0)
        rect.height = 12 + 22 * len(teams)
        rect.bottom = self.height - 10
        _panel(canvas, rect)
        full = max(1, max(len(t.worms) for t in teams) * self.match.scheme.worms.hp)
        for i, team in enumerate(teams):
            y = rect.top + 8 + i * 22
            name = fonts.text(team.name[:14], 20, team.color if team.alive else COLOR_MUTED)
            if team.profile is not None:
                draw_flag(
                    canvas, team.profile.flag, pygame.Rect(rect.left + 8, y + 2, 16, 12), team.color
                )
                canvas.blit(name, (rect.left + 28, y))
            else:
                canvas.blit(name, (rect.left + 10, y))
            width = int(bar_width * team.total_hp / full)
            pygame.draw.rect(canvas, (40, 44, 56), (rect.left + 140, y + 2, bar_width, 14), 0, 4)
            if width > 0:
                pygame.draw.rect(canvas, team.color, (rect.left + 140, y + 2, width, 14), 0, 4)
            hp = fonts.text(str(team.total_hp), 18, COLOR_TEXT)
            canvas.blit(hp, (rect.left + 146 + bar_width, y + 2))

    def _draw_weapons(self, canvas: pygame.Surface) -> None:
        """Compact panel: the selected weapon, its ammo and its settings."""
        match = self.match
        team = match.active_team
        weapon = match.weapon
        rect = pygame.Rect(10, 0, 340, 74)
        rect.bottom = self.height - 10
        _panel(canvas, rect)
        draw_icon(canvas, weapon.icon or weapon.key, (rect.left + 26, rect.top + 26), 40)
        canvas.blit(fonts.text(weapon.name, 26, COLOR_TEXT), (rect.left + 52, rect.top + 8))
        ammo = match.ammo(weapon)
        count = fonts.text("" if ammo < 0 else f"{ammo}x", 22, COLOR_MUTED)
        canvas.blit(count, count.get_rect(topright=(rect.right - 12, rect.top + 10)))
        details = self._weapon_details()
        if details:
            canvas.blit(fonts.text(details, 18, COLOR_PRIMARY), (rect.left + 52, rect.top + 33))
        menu = fonts.text("Tab / Rechtsklick: Waffen  ·  F1-F8: Kategorie", 17, COLOR_MUTED)
        canvas.blit(menu, (rect.left + 10, rect.top + 54))
        top = rect.top
        if self.show_quickbar and self.quickbar is not None:
            top = self.quickbar.draw(canvas, rect.top - 8, self.mouse_pos, rect.left)
        if match.phase == Phase.AIMING and not team.is_ai:
            label = fonts.outlined(self._hint(), 20, COLOR_TEXT)
            canvas.blit(label, (rect.left + 4, top - 24))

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

    def _draw_wind(self, canvas: pygame.Surface) -> None:
        wind = self.match.world.wind
        rect = pygame.Rect(self.width - 210, self.height - 58, 200, 48)
        _panel(canvas, rect)
        label = fonts.text("Wind", 20, COLOR_MUTED)
        canvas.blit(label, (rect.left + 10, rect.top + 6))
        center = rect.centerx + 20
        bar_y = rect.top + 30
        pygame.draw.line(canvas, (60, 66, 80), (center - 70, bar_y), (center + 70, bar_y), 8)
        end = center + int(70 * wind)
        if abs(wind) > 0.01:
            color = COLOR_PRIMARY if abs(wind) < 0.6 else COLOR_ACCENT
            pygame.draw.line(canvas, color, (center, bar_y), (end, bar_y), 8)
            tip = 1 if wind > 0 else -1
            pygame.draw.polygon(
                canvas, color, [(end + tip * 8, bar_y), (end, bar_y - 7), (end, bar_y + 7)]
            )
        pygame.draw.line(canvas, COLOR_TEXT, (center, bar_y - 8), (center, bar_y + 8), 2)

    def _draw_game_over(self, canvas: pygame.Surface) -> None:
        shade = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        shade.fill((8, 10, 16, 150))
        canvas.blit(shade, (0, 0))
        winner = self.match.winner
        if winner is None:
            title = fonts.outlined("Unentschieden!", 72, COLOR_TEXT)
        else:
            title = fonts.outlined(f"{winner.name} gewinnt!", 72, winner.color)
        canvas.blit(title, title.get_rect(center=(self.width // 2, self.height // 2 - 30)))
        hint = fonts.text("Enter: Zurück zum Menü  ·  ESC: Beenden", 28, COLOR_TEXT)
        canvas.blit(hint, hint.get_rect(center=(self.width // 2, self.height // 2 + 30)))
