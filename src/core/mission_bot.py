"""Headless player for missions (Phase 9 acceptance: every mission is solvable).

The bot plays team 0 through the normal match commands: it walks and jumps to markers and
crates (or teleports), performs the jumps and weapon choices tutorial steps ask for, and
otherwise lets the expert AI shoot, with mission targets as extra goals.
"""

import math

from src.core.ai import AIController
from src.core.constants import AIM_SPEED
from src.core.entities import ObjectKind, WormState
from src.core.match import Phase
from src.core.missions import PLAYER, MissionRunner
from src.core.weapons import AimMode, get_weapon


class MissionBot:
    def __init__(self, runner: MissionRunner) -> None:
        self.runner = runner
        self.match = runner.match
        self.match.teams[PLAYER].difficulty = "experte"
        self.ai = AIController(self.match, noise=0.0)
        self.ai.teams = {PLAYER}
        self.turn = -1
        self.mode = "ai"
        self.target: tuple[float, float] | None = None
        self.stuck = 0.0
        self.last_x = 0.0
        self.jumped = 0
        self.done_action = False

    # ------------------------------------------------------------- choose
    def _task(self) -> tuple[str, dict]:
        runner = self.runner
        if runner.step < len(runner.steps):
            return "schritt", dict(runner.steps[runner.step].get("bis", {}))
        for o in runner.required():
            if o.typ == "ueberleben_runden" and "marker" in o.params:
                if not runner._in_marker(str(o.params["marker"])):  # get to the safe spot
                    return "position", {"marker": o.params["marker"]}
                continue
            if not o.done and o.typ not in ("wurm_ueberlebt", "in_runden", "ueberleben_runden"):
                return o.typ, o.params
        return "kampf", {}

    def _goal_point(self, kind: str, spec: dict) -> tuple[float, float] | None:
        runner = self.runner
        if "marker" in spec:
            m = runner.marker(str(spec["marker"]))
            return m.x, m.y
        if kind in ("kiste", "kiste_einsammeln"):
            worm = self.match.active_worm
            crates = [o for o in self.match.world.objects if o.alive and o.kind == ObjectKind.CRATE]
            if crates:
                crate = min(crates, key=lambda c: abs(c.x - worm.x) + abs(c.y - worm.y))
                return crate.x, crate.y
        return None

    def _start_turn(self) -> None:
        match = self.match
        self.turn = match.turn_number
        self.stuck, self.last_x, self.jumped, self.done_action = 0.0, match.active_worm.x, 0, False
        kind, spec = self._task()
        if kind == "schritt":
            kind = str(spec.get("typ", "immer"))
        match.ai_goals = {}
        self.target = None
        if kind in ("position", "position_erreichen", "kiste", "kiste_einsammeln"):
            self.mode = "laufen"
            self.target = self._goal_point(kind, spec)
            teleport = get_weapon("teleport")
            if self.target is not None and match.is_available(teleport):
                match.select_weapon_key("teleport")
                match.fire_at(self.target[0], self.target[1] - 6)
                self.mode = "warten"
        elif kind == "sprung":
            self.mode = "sprung"
            self.jump_kind = str(spec.get("art", "forward"))
        elif kind == "waffe":
            match.select_weapon_key(str(spec["waffe"]))
            self.mode = "ai"
        elif kind == "schuss" and spec.get("waffe"):
            self.mode = "schuss"
            self.weapon = str(spec["waffe"])
        elif kind in ("ziel_zerstoeren", "objekt_weg", "explosion_bei"):
            point = self._goal_point(kind, spec)
            if point is not None:
                match.ai_goals = {PLAYER: [point]}
            self.mode = "ai"
        elif kind == "runde":
            self.mode = "aussetzen"
        else:
            self.mode = "ai"
        if self.mode == "ai":
            self.ai._turn = -1  # let the controller plan this turn from scratch

    # ------------------------------------------------------------- update
    def update(self, dt: float) -> None:
        match = self.match
        if match.phase == Phase.GAME_OVER or self.runner.state != "laeuft":
            return
        if match.team_index != PLAYER:
            return
        if match.phase == Phase.AIMING and self.turn != match.turn_number:
            self._start_turn()
        if self.mode == "ai" or match.phase == Phase.RETREAT:
            self.ai.update(dt)
            return
        if match.phase != Phase.AIMING:
            return
        worm = match.active_worm
        if self.mode == "laufen" and self.target is not None:
            dx = self.target[0] - worm.x
            if abs(dx) < 6:
                if self.target[1] < worm.y - 25 and worm.grounded:
                    match.jump("high")
                return
            if worm.grounded and abs(worm.x - self.last_x) < 0.4:
                self.stuck += dt
            else:
                self.stuck = 0.0
            self.last_x = worm.x
            direction = 1 if dx > 0 else -1
            if worm.facing != direction:
                match.face(direction)
            if self.stuck > 0.2 and worm.grounded:
                match.jump("high" if self.jumped % 2 else "forward")
                self.jumped += 1
                self.stuck = 0.0
            else:
                match.move(direction, dt)
        elif self.mode == "sprung":
            if worm.grounded and worm.state != WormState.BACKFLIP and not self.done_action:
                match.jump(self.jump_kind)
                self.done_action = True
            elif worm.grounded and self.done_action and self.jump_kind not in self.runner.jumps:
                self.done_action = False
        elif self.mode == "schuss":
            if not self.done_action:
                match.select_weapon_key(self.weapon)
                weapon = match.weapon
                if weapon.key != self.weapon:
                    self.mode = "ai"
                    return
                if weapon.aim == AimMode.CHARGED:
                    worm.aim = 0.7
                    match.start_charge()
                    self.charge = 0.0
                    self.done_action = True
                elif weapon.aim == AimMode.TARGET_POINT:
                    match.fire_at(worm.x + 200 * worm.facing, worm.y)
                    self.done_action = True
                else:
                    match.aim(AIM_SPEED * dt)
                    match.fire_direct()
                    self.done_action = True
            elif match.charging:
                self.charge += dt
                if self.charge > 0.45:
                    match.release_charge()
        elif self.mode == "aussetzen":
            match.skip_turn()
        elif self.mode == "warten" and math.isfinite(worm.x):
            self.mode = "ai"  # after the teleport: shoot as usual
