"""Game modes (Phase 10.3): König des Hügels, Kopfgeld, Schatzsuche.

A mode watches the match like a mission does and ends it when a team reaches the goal.
The classic win (last team standing) still applies in every mode.
"""

import math
from typing import Any

from src.core.constants import WORM_RADIUS
from src.core.entities import CrateContent, MapObject, ObjectKind, Worm
from src.core.events import CrateCollected, GameOver, TurnStarted, WormDied, WormDrowned
from src.core.match import Match, Phase

MODES = {
    "normal": "Normal",
    "koenig": "König des Hügels",
    "kopfgeld": "Kopfgeld",
    "schatz": "Schatzsuche",
}
HILL_RADIUS = 60.0
BOUNTY_POINTS = 3


class ModeRunner:
    def __init__(self, match: Match) -> None:
        self.match = match
        self.kind = match.scheme.rules.mode
        self.target = match.scheme.rules.mode_points
        self.points = [0] * len(match.teams)
        self.hill: tuple[float, float] | None = None
        self.bounty: Worm | None = None
        self.treasure: MapObject | None = None
        self.winner: int | None = None
        bus = match.world.bus
        bus.subscribe(TurnStarted, self._on_turn)
        bus.subscribe(WormDied, self._on_death)
        bus.subscribe(WormDrowned, self._on_death)
        bus.subscribe(CrateCollected, self._on_crate)
        self._last_worm: Worm | None = match.active_worm
        if self.kind == "koenig":
            self.hill = self._highest_spot()
        elif self.kind == "kopfgeld":
            self._new_bounty()
        elif self.kind == "schatz":
            self.treasure = self._bury_treasure()

    # ------------------------------------------------------------- setup
    def _highest_spot(self) -> tuple[float, float]:
        terrain = self.match.world.terrain
        water = self.match.world.water_level
        best: tuple[float, float] | None = None
        for x in range(terrain.width // 4, terrain.width * 3 // 4, 8):
            top = terrain.surface_y(x, 0)
            if top is not None and top < water - 40 and (best is None or top < best[1]):
                best = (float(x), float(top - WORM_RADIUS - 1))
        return best or (terrain.width / 2, water - 100)

    def _new_bounty(self) -> None:
        rng = self.match.rng.stream("party")
        alive = [w for w in self.match.world.worms if w.alive]
        self.bounty = rng.choice(alive) if alive else None

    def _bury_treasure(self) -> MapObject:
        """A crate in a small pocket just under the surface, away from the start points."""
        match = self.match
        terrain, world = match.world.terrain, match.world
        rng = match.rng.stream("party")
        for _ in range(400):
            x = rng.uniform(80, terrain.width - 80)
            top = terrain.surface_y(x, 0)
            if top is None or top > world.water_level - 80:
                continue
            if any(abs(w.x - x) < 250 for w in world.worms):
                continue
            y = top + 26.0
            if not world.scheme.terrain.indestructible:
                terrain.carve_circle(x, y, 11)
            crate = MapObject(ObjectKind.CRATE, x=x, y=y, radius=8.0)
            crate.content = CrateContent("schatz")
            crate.asleep = True
            return world.add_object(crate)
        crate = MapObject(ObjectKind.CRATE, x=terrain.width / 2, y=100.0, radius=8.0)
        crate.content = CrateContent("schatz")
        return world.add_object(crate)

    # ------------------------------------------------------------- events
    def _on_turn(self, event: TurnStarted) -> None:
        worm = self._last_worm
        if self.kind == "koenig" and worm is not None and worm.alive and self.hill is not None:
            hx, hy = self.hill
            if math.hypot(worm.x - hx, worm.y - hy) <= HILL_RADIUS:
                self._score(worm.team_index, 1)  # ended the turn on the hill
        self._last_worm = event.worm

    def _on_death(self, event: Any) -> None:
        if self.kind != "kopfgeld":
            return
        attacker = event.attacker
        if attacker is None or attacker.team_index == event.worm.team_index:
            return
        if event.worm is self.bounty:
            self._score(attacker.team_index, BOUNTY_POINTS)
            self._new_bounty()
        else:
            self._score(attacker.team_index, 1)

    def _on_crate(self, event: CrateCollected) -> None:
        if self.kind == "schatz" and self.treasure is not None and not self.treasure.alive:
            self._score(event.worm.team_index, self.target)

    def _score(self, team: int, amount: int) -> None:
        if self.winner is not None:
            return
        self.points[team] += amount
        if self.points[team] >= self.target:
            self.winner = team
            match = self.match
            match.winner = match.teams[team]
            match.phase = Phase.GAME_OVER
            match.world.bus.emit(GameOver(team))

    def update(self) -> None:
        if self.kind == "kopfgeld" and (self.bounty is None or not self.bounty.alive):
            self._new_bounty()

    def status(self) -> list[str]:
        """HUD lines: points per team and the mode's goal."""
        match = self.match
        lines = [MODES[self.kind] + f" · Ziel: {self.target} Punkte"]
        lines += [f"{t.name}: {self.points[i]}" for i, t in enumerate(match.teams)]
        if self.kind == "kopfgeld" and self.bounty is not None:
            lines.append(f"Kopfgeld auf {self.bounty.name} (+{BOUNTY_POINTS})")
        return lines
