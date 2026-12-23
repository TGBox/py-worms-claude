"""Quick bar (plan 3, B.3.4): six weapons above the weapon panel, switched with the mouse
wheel, X (previous weapon) or a click. Pinned weapons (team profile) come first, then the most
recently used ones.

Selecting goes through the normal `select_weapon_key` command, so replays, turn files and LAN
games are unaffected. Pinning is a local preference and never part of the match.
"""

import pygame

from src.core.match import Match
from src.core.teams import MAX_FAVORITES, save_team, team_path
from src.core.weapons import WeaponDef, all_weapons, get_weapon
from src.render import fonts
from src.render.weapon_icons import draw_icon
from src.settings import COLOR_ACCENT, COLOR_PRIMARY
from src.ui.theme import CHALK, HEADING, MUTED

SLOTS = MAX_FAVORITES
SLOT = 44
GAP = 6
STARTERS = ("bazooka", "grenade", "shotgun", "airstrike", "rope", "teleport")
MAX_RECENT = 12


class QuickBar:
    def __init__(self, match: Match) -> None:
        self.match = match
        self.recent: dict[int, list[str]] = {}
        self.previous: dict[int, str] = {}
        self._last: dict[int, str] = {}
        self.rects: list[tuple[str, pygame.Rect]] = []

    # ------------------------------------------------------------- content
    def pinned(self, team_index: int) -> list[str]:
        profile = self.match.teams[team_index].profile
        return list(profile.favorites) if profile is not None else self._own_pins(team_index)

    def _own_pins(self, team_index: int) -> list[str]:
        return self.__dict__.setdefault("_pins", {}).setdefault(team_index, [])

    def observe(self) -> None:
        """Remember weapon changes of the active team (call once per frame)."""
        match = self.match
        index = match.team_index
        key = match.active_team.weapon_key
        last = self._last.get(index)
        if key == last:
            return
        if last is not None:
            self.previous[index] = last
        recent = self.recent.setdefault(index, [])
        if key in recent:
            recent.remove(key)
        recent.insert(0, key)
        del recent[MAX_RECENT:]
        self._last[index] = key

    def _usable_later(self, weapon: WeaponDef) -> bool:
        return self.match.ammo(weapon) != 0

    def slots(self, team_index: int | None = None) -> list[WeaponDef]:
        index = self.match.team_index if team_index is None else team_index
        known = {w.key for w in all_weapons()}
        order = self.pinned(index) + self.recent.get(index, []) + list(STARTERS)
        result: list[WeaponDef] = []
        for key in order:
            if key not in known or any(w.key == key for w in result):
                continue
            weapon = get_weapon(key)
            if self._usable_later(weapon):
                result.append(weapon)
            if len(result) == SLOTS:
                break
        return result

    # ------------------------------------------------------------- control
    def cycle(self, step: int) -> str | None:
        """Next available weapon in the bar after the selected one (step -1: before)."""
        slots = self.slots()
        if not slots:
            return None
        keys = [w.key for w in slots]
        current = self.match.active_team.weapon_key
        start = keys.index(current) if current in keys else (-1 if step > 0 else 0)
        for offset in range(1, len(slots) + 1):
            weapon = slots[(start + step * offset) % len(slots)]
            if self.match.is_available(weapon):
                return weapon.key
        return None

    def previous_key(self) -> str | None:
        key = self.previous.get(self.match.team_index)
        if key is None:
            return None
        weapon = get_weapon(key)
        return key if self.match.is_available(weapon) else None

    def toggle_pin(self, key: str) -> bool:
        """Pin or unpin a weapon of the active team; True if it is pinned now."""
        index = self.match.team_index
        profile = self.match.teams[index].profile
        pins = profile.favorites if profile is not None else self._own_pins(index)
        if key in pins:
            pins.remove(key)
            pinned = False
        else:
            pins.insert(0, key)
            del pins[SLOTS:]
            pinned = True
        if profile is not None and team_path(profile).is_file():
            save_team(profile)  # only the player's own teams are written, never bundled ones
        return pinned

    def slot_at(self, pos: tuple[int, int]) -> str | None:
        for key, rect in self.rects:
            if rect.collidepoint(pos):
                return key
        return None

    # ---------------------------------------------------------------- draw
    def draw(
        self,
        canvas: pygame.Surface,
        bottom: int,
        mouse_pos: tuple[int, int] = (-1, -1),
        left: int = 10,
    ) -> int:
        """Draw the bar with its lower edge at `bottom`; returns its top."""
        match = self.match
        slots = self.slots()
        pins = set(self.pinned(match.team_index))
        top = bottom - SLOT
        self.rects = []
        label = fonts.styled("Mausrad · X", "body", 15, MUTED)
        canvas.blit(label, (left + SLOTS * (SLOT + GAP) + 4, top + SLOT // 2 - 9))
        for number, weapon in enumerate(slots):
            rect = pygame.Rect(left + number * (SLOT + GAP), top, SLOT, SLOT)
            available = match.is_available(weapon)
            panel = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.rect(
                panel, (30, 38, 58, 220) if available else (20, 24, 34, 200), panel.get_rect(), 0, 8
            )
            canvas.blit(panel, rect.topleft)
            draw_icon(canvas, weapon.icon or weapon.key, rect.center, 34)
            if not available:
                shade = pygame.Surface(rect.size, pygame.SRCALPHA)
                shade.fill((10, 12, 18, 140))
                canvas.blit(shade, rect.topleft)
            ammo = match.ammo(weapon)
            if ammo >= 0:
                badge = fonts.outlined(f"{ammo}", 15, CHALK if available else MUTED)
                canvas.blit(badge, badge.get_rect(bottomright=(rect.right - 2, rect.bottom)))
            if weapon.key in pins:
                pygame.draw.circle(canvas, HEADING, (rect.left + 6, rect.top + 6), 3)
            if weapon.key == match.active_team.weapon_key:
                pygame.draw.rect(canvas, COLOR_ACCENT, rect.inflate(4, 4), 2, 9)
            elif rect.collidepoint(mouse_pos):
                pygame.draw.rect(canvas, COLOR_PRIMARY, rect, 2, 8)
            self.rects.append((weapon.key, rect))
        return top
