"""In-game scene: input handling, AI, fixed-step simulation, camera and drawing."""

import copy
import math
import random
import time
from collections.abc import Callable
from pathlib import Path

import pygame

from src import display
from src.audio.player import SoundPlayer
from src.audio.synth import CHARGE_STEPS
from src.controls import CATEGORY_ACTIONS, FUSE_ACTIONS, Action, get_controls
from src.core import mods
from src.core.ai import AIController
from src.core.constants import AIM_MAX, AIM_MIN, AIM_SPEED, SIM_DT
from src.core.events import (
    ChainReaction,
    Explosion,
    GameOver,
    TurnStarted,
    WormDied,
    WormDrowned,
)
from src.core.match import Match, Phase, TeamConfig
from src.core.modes import ModeRunner
from src.core.persistence import user_dir
from src.core.record import MatchRecord
from src.core.scheme import GameScheme
from src.core.weapons import AimMode, get_weapon
from src.core.weapons.behaviors import FireContext, girder_fits, girder_segment
from src.jump_input import JumpBuffer
from src.maps import RANDOM_MAP, LoadedMap, load_map
from src.options import get_options
from src.render import fonts
from src.render.accessibility import team_color
from src.render.camera import ZOOM_STEP, Camera
from src.render.effects import Effects
from src.render.hud import Hud
from src.render.quickbar import QuickBar
from src.render.speech import SpeechBubbles
from src.render.terrain_view import TerrainView
from src.render.themes import theme
from src.render.weapon_menu import WeaponMenu
from src.render.world_renderer import WorldRenderer
from src.scenes.base import Scene
from src.scenes.pause import PauseMenu
from src.settings import COLOR_ACCENT, COLOR_MUTED, COLOR_TEXT

SUMMARY_TIME = 2.5
SLOWMO_TIME = 1.2  # real seconds of kill-cam slow motion
SLOWMO_FACTOR = 0.35
HELP = (
    "Pfeile/WASD: Laufen und Zielen  ·  Maus: Zielen",
    "Leertaste/Linksklick halten: Laden  ·  Tab: Waffen",
    "Enter: Sprung  ·  Rücktaste: Hochsprung  ·  2×: Salto",
    "Mausrad/X: Waffe wechseln  ·  Esc: Pause  ·  H: Hilfe aus",
)
DRAG_THRESHOLD = 6  # px of right-button movement that turn a click into a camera drag
FREE_CAMERA_TIME = 2.5
KILL_CAM_ZOOM = 2.0
LOOK_AHEAD = 0.15  # share of the view the camera leads in aiming direction
AIM_GRID = 0.01  # rad (~0.6°): mouse angles snap to this grid, so equal deltas pack well
AIM_EVERY = 2  # ticks between two mouse aim commands (plan 3, A.4.3: small turn files)
EDGE_MARGIN = 12  # px at the screen edge that scroll the camera (plan 3, B.3.1)
EDGE_SPEED = 700.0  # canvas px per second
AIM_MODES = (AimMode.CHARGED, AimMode.ANGLE)
MAX_STEPS_PER_FRAME = 5
PAUSE_MOUSE = (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL)


class MatchScene(Scene):
    dark_transition = True  # the screen goes dark briefly before a match (plan 3, 16.6)

    def __init__(
        self,
        configs: list[TeamConfig],
        map_name: str,
        scheme: GameScheme,
        seed: int,
        prepared: "tuple[Match, LoadedMap] | None" = None,
    ) -> None:
        """`prepared`: an existing match and its map (remote games, missions, replays)."""
        super().__init__()
        self.configs = list(configs)  # for the rematch (plan 3, 21.4)
        self.requested_map = map_name
        self.rematch_scheme = copy.deepcopy(scheme)
        water_level = scheme.terrain.water_level
        if prepared is not None:
            match, loaded = prepared
        else:
            loaded = load_map(map_name, seed, water_level, scheme.terrain)
            if loaded.data is not None:  # editor map: its theme and water level win
                scheme = copy.deepcopy(scheme)
                scheme.terrain.theme = loaded.data.theme
                scheme.terrain.water_level = loaded.data.water_level
            try:
                match = Match.create(configs, loaded.terrain, seed, scheme, layout=loaded.data)
            except RuntimeError:  # map too small for all worms: use a generated island instead
                loaded = load_map(RANDOM_MAP, seed, water_level, scheme.terrain)
                match = Match.create(configs, loaded.terrain, seed, scheme)
        self.match = match
        self.seed = seed
        self.map_name = loaded.name
        self.view_size = display.size()
        terrain = match.world.terrain
        self.camera = Camera(*self.view_size, terrain.width, terrain.height)
        self.camera.center_on(match.active_worm.x, match.active_worm.y)
        self.renderer = WorldRenderer(
            match,
            TerrainView(terrain, loaded.texture, seed, theme(scheme.terrain.theme)),
            self.view_size,
        )
        self.options = get_options()
        self.user_zoom = self.camera.clamp_zoom(self.options.zoom)  # plan 3, 16.3
        self.overview = False
        self.camera.set_zoom(self.user_zoom)
        self.camera.zoom_to(self.user_zoom)
        self.camera.center_on(match.active_worm.x, match.active_worm.y)
        self._layer: pygame.Surface | None = None  # world layer when zoomed
        self.hud = Hud(match, self.view_size, self.options.hud_scale / 100)
        self.hud.mouse_aim = self.options.mouse_aim
        self.menu = WeaponMenu(match, self.view_size)
        self.quickbar = QuickBar(match)  # plan 3, 17.5
        self.hud.quickbar = self.quickbar
        self.help_choice: bool | None = None  # None: shown in the first two turns (B.7)
        self.effects = Effects(seed, self.options.effect_factor)
        self.summary: tuple[list[str], float] | None = None  # lines, remaining seconds
        missing = mods.missing_weapons(match.scheme.weapons)
        if missing:  # the scheme names weapons of mods that are not active (plan 2, 14)
            names = ", ".join(key.split(".", 2)[-1] for key in missing[:4])
            self.summary = ([f"Mod-Waffen fehlen und werden übersprungen: {names}"], 6.0)
        self.speech = SpeechBubbles(match, seed)
        self.effects.gravestone_style = self._gravestone
        self.record_results = True  # False for replays, missions with their own scoring
        self.exit_scene: Callable[[], Scene] | None = None  # where Esc / game over leads
        self.sound = SoundPlayer(self.options.volume)
        self.renderer.team_patterns = self.options.team_patterns
        self.renderer.aim_line = self.options.aim_line
        for index, team in enumerate(match.teams):  # colour-blind palettes (presentation only)
            team.color = team_color(self.options.palette, index, team.color)
        self.mode = ModeRunner(match) if match.scheme.rules.mode != "normal" else None
        self.slowmo = 0.0  # seconds of kill-cam slow motion left (Phase 10.2)
        self.round_snapshot: Match = copy.deepcopy(match)  # start of the current round (replay)
        self.new_achievements: list[str] = []
        self._finished = False
        self.handover = 0.0  # seconds left on the hotseat "Bereit?" screen
        self._last_human = None if match.active_team.is_ai else match.active_team
        self.ai = AIController(match)
        self.controls = get_controls()
        self.jump_buffer = JumpBuffer()
        self.paused = False
        self.pause: PauseMenu | None = None  # the panel while paused (plan 3, 21.2)
        self.mouse_pos = (0, 0)
        self.input_mode = "keys"  # "mouse" after the mouse moved: the last used input wins
        self.mouse_seen = False  # a real mouse movement happened (headless runs have none)
        self.mouse_charging = False
        self.charge_step = -1  # last charge beep (plan 3, 17.2)
        self.dragging = False
        self.drag_distance = 0.0
        self.free_camera = 0.0
        self.last_dt = 0.0
        self._accumulator = 0.0

    @property
    def show_help(self) -> bool:
        """The key help top left: in the first two turns, afterwards only after H."""
        if self.help_choice is not None:
            return self.help_choice
        return self.match.turn_number <= 2

    @property
    def human_turn(self) -> bool:
        match = self.match
        if match.phase == Phase.GAME_OVER or match.active_team.is_ai:
            return False
        return self.controllable(match.team_index)

    def controllable(self, team_index: int) -> bool:
        """May the local player steer this (human) team? Remote games restrict this."""
        return True

    @property
    def ai_active(self) -> bool:
        return True

    def after_step(self) -> None:
        """Hook after every simulation step (remote games, missions)."""

    # -------------------------------------------------------------- events
    def handle_event(self, event: pygame.event.Event) -> None:
        match = self.match
        controls = self.controls
        if event.type == pygame.KEYDOWN:
            key = event.key
            if self.summary is not None:
                self.summary = None  # any key hides the turn summary (and still acts)
            if self.handover > 0 and not controls.matches(Action.BACK, key):
                self.handover = 0.0  # "Bereit?" confirmed
                return
            if controls.matches(Action.SAVE_MATCH, key):
                self.save_record()
                return
            replayable = self.paused or match.phase == Phase.GAME_OVER
            if replayable and controls.matches(Action.REPLAY, key):
                self.replay_last_round()
                return
            if replayable and controls.matches(Action.EXPORT_GIF, key):
                self.export_gif()
                return
            if self.menu.open and self._menu_key(key):
                return
            if match.phase == Phase.GAME_OVER:
                if controls.matches(Action.CONFIRM, key) and self.results_screen:
                    self._show_results()
                elif controls.matches(Action.BACK, key) or controls.matches(Action.CONFIRM, key):
                    self._back_to_menu()
            elif controls.matches(Action.BACK, key) or controls.matches(Action.PAUSE, key):
                if self.paused and self.pause is not None:
                    self.pause.key("back")  # resumes, or closes the "really leave?" question
                else:
                    self.set_paused(True)
            elif self.paused:
                self._pause_key(key)
            elif self._zoom_key(key):
                pass
            elif controls.matches(Action.HELP, key):
                self.help_choice = not self.show_help
            elif not self.human_turn:
                return
            elif controls.matches(Action.WEAPON_MENU, key):
                self.menu.toggle()
            elif controls.matches(Action.SELECT_WORM, key):
                match.select_worm()
            elif controls.matches(Action.LAST_WEAPON, key):
                previous = self.quickbar.previous_key()
                if previous is not None:
                    match.select_weapon_key(previous)
            elif controls.matches(Action.JUMP, key) or controls.matches(Action.HIGH_JUMP, key):
                kind = "forward" if controls.matches(Action.JUMP, key) else "high"
                if self.jump_buffer.press(kind) == "backflip":
                    match.jump("backflip")
            elif controls.matches(Action.FIRE, key):
                if match.controlled_actor is not None:
                    match.trigger()  # set off the sheep / drop the balloon bomb
                elif match.weapon.aim == AimMode.CHARGED:
                    match.start_charge()
                elif match.weapon.aim in (AimMode.ANGLE, AimMode.NONE):
                    match.fire_direct()
            else:
                self._setting_key(key)
        elif event.type == pygame.KEYUP and controls.matches(Action.FIRE, event.key):
            if self.human_turn and not self.paused:
                match.release_charge()
        elif self.paused and self.pause is not None and event.type in PAUSE_MOUSE:
            self.pause.mouse(event)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._mouse_down(event)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.mouse_charging:
            self.mouse_charging = False
            if self.human_turn and not self.paused:
                match.release_charge()
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 3:
            self.dragging = False
            if self.drag_distance < DRAG_THRESHOLD and self.human_turn and not self.paused:
                self.menu.toggle()  # a right click (not a drag) opens the weapon menu
        elif event.type == pygame.MOUSEMOTION and not self.dragging:
            self.mouse_seen = True
            if event.rel != (0, 0):
                self.input_mode = "mouse"
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self.drag_distance += abs(event.rel[0]) + abs(event.rel[1])
            if self.drag_distance >= DRAG_THRESHOLD:
                self.camera.pan(-event.rel[0], -event.rel[1])
                self.free_camera = FREE_CAMERA_TIME
        elif (
            event.type == pygame.MOUSEWHEEL
            and self.menu.open
            and self.menu.rect.collidepoint(self.mouse_pos)
        ):
            self.menu.wheel(event.y)
        elif event.type == pygame.MOUSEWHEEL and self._ctrl_held():
            self.zoom_by(ZOOM_STEP**event.y, self.mouse_pos)
        elif event.type == pygame.MOUSEWHEEL and self.human_turn and not self.menu.open:
            if self.match.weapon.behavior == "girder":
                self.match.rotate_tool(1 if event.y > 0 else -1)
            else:  # the wheel walks through the quick bar (plan 3, C.3.1)
                key = self.quickbar.cycle(-1 if event.y > 0 else 1)
                if key is not None:
                    self.match.select_weapon_key(key)

    # ------------------------------------------------------------ zoom (plan 3, 16.3)
    @staticmethod
    def _ctrl_held() -> bool:
        return bool(pygame.key.get_mods() & pygame.KMOD_CTRL)

    def zoom_by(self, factor: float, anchor: tuple[float, float] | None = None) -> None:
        self.overview = False
        self.user_zoom = self.camera.clamp_zoom(self.user_zoom * factor)
        self.camera.zoom_to(self.user_zoom, anchor)
        self.free_camera = max(self.free_camera, 0.6)  # do not snap back at once

    def toggle_overview(self) -> None:
        self.overview = not self.overview
        if self.overview:
            self.camera.zoom_to(self.camera.min_zoom)
        else:
            self.camera.zoom_to(self.user_zoom)

    def _zoom_key(self, key: int) -> bool:
        controls = self.controls
        if controls.matches(Action.ZOOM_IN, key):
            self.zoom_by(ZOOM_STEP)
        elif controls.matches(Action.ZOOM_OUT, key):
            self.zoom_by(1 / ZOOM_STEP)
        elif controls.matches(Action.OVERVIEW, key):
            self.toggle_overview()
        else:
            return False
        return True

    def _wanted_zoom(self) -> float:
        if self.overview:
            return self.camera.min_zoom
        if self.slowmo > 0 and self.options.effect_factor > 0:
            return max(self.user_zoom, KILL_CAM_ZOOM)  # kill-cam: closer for a moment
        return self.user_zoom

    # ------------------------------------------------------------ pause menu
    can_replay = True  # replays and GIFs of the last round (not in LAN games)

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        self.pause = None
        if paused:
            self.pause = PauseMenu(
                {
                    "weiter": lambda: self.set_paused(False),
                    "wiederholung": self.replay_last_round,
                    "gif": self.export_gif,
                    "speichern": self._save_from_pause,
                    "verlassen": self._back_to_menu,
                    "optionen": self._options_changed,
                },
                self.map_code(),
                self.can_replay,
            )

    def _save_from_pause(self) -> None:
        path = self.save_record()
        self.summary = ([f"Gespeichert: {path.name}"], 3.0)

    def _options_changed(self) -> None:
        self.effects.level = self.options.effect_factor

    def _pause_key(self, key: int) -> None:
        controls = self.controls
        assert self.pause is not None
        for action, name in (
            (Action.MENU_UP, "up"),
            (Action.MENU_DOWN, "down"),
            (Action.MENU_LEFT, "left"),
            (Action.MENU_RIGHT, "right"),
            (Action.CONFIRM, "confirm"),
        ):
            if controls.matches(action, key):
                self.pause.key(name)
                return

    def _menu_key(self, key: int) -> bool:
        """Keys while the weapon menu is open; returns True when the key was used."""
        controls, menu = self.controls, self.menu
        if controls.matches(Action.BACK, key) or controls.matches(Action.WEAPON_MENU, key):
            menu.open = False
        elif controls.matches(Action.MENU_UP, key):
            menu.move(0, -1)
        elif controls.matches(Action.MENU_DOWN, key):
            menu.move(0, 1)
        elif controls.matches(Action.MENU_LEFT, key):
            menu.move(-1, 0)
        elif controls.matches(Action.MENU_RIGHT, key):
            menu.move(1, 0)
        elif controls.matches(Action.MENU_ALL, key):
            menu.toggle_all()
        elif controls.matches(Action.PIN_WEAPON, key):
            weapon = menu.cursor_weapon()
            if weapon is not None:
                self._pin(weapon.key)
        elif controls.matches(Action.CONFIRM, key):
            weapon = menu.cursor_weapon()
            if weapon is not None and self.match.is_available(weapon):
                self.match.select_weapon_key(weapon.key)
                menu.open = False
        elif not any(controls.matches(a, key) for a in CATEGORY_ACTIONS):
            return False
        else:
            self._setting_key(key)
        return True

    def _setting_key(self, key: int) -> None:
        """F-keys (weapon categories), fuse 1-5, bounce +/- and girder rotation."""
        match, controls = self.match, self.controls
        for index, action in enumerate(CATEGORY_ACTIONS):
            if controls.matches(action, key):
                weapon_key = self.menu.category_key(index)
                if weapon_key is not None:
                    match.select_weapon_key(weapon_key)
                    self.menu.open = False
                return
        for index, action in enumerate(FUSE_ACTIONS):
            if controls.matches(action, key):
                match.set_fuse(index + 1)
                return
        if controls.matches(Action.BOUNCE_HIGH, key):
            match.set_bounce(False)
        elif controls.matches(Action.BOUNCE_LOW, key):
            match.set_bounce(True)
        elif controls.matches(Action.ROTATE_LEFT, key):
            match.rotate_tool(-1)
        elif controls.matches(Action.ROTATE_RIGHT, key):
            match.rotate_tool(1)

    def _hud_pos(self, pos: tuple[int, int]) -> tuple[int, int]:
        scale = self.hud.scale
        return (round(pos[0] / scale), round(pos[1] / scale))

    def _pin(self, key: str) -> None:
        pinned = self.quickbar.toggle_pin(key)
        name = next((w.name for w in self.quickbar.slots() if w.key == key), key)
        self.effects.banner = (f"{name} angeheftet" if pinned else f"{name} gelöst", 1.5)

    def _mouse_down(self, event: pygame.event.Event) -> None:
        match = self.match
        if event.button == 2 and self.menu.open and self.human_turn:
            weapon = self.menu.weapon_at(event.pos)
            if weapon is not None:
                self._pin(weapon.key)
            return
        if event.button == 1 and self.human_turn and not self.paused and not self.menu.open:
            slot = self.quickbar.slot_at(self._hud_pos(event.pos))
            if slot is not None:
                if match.is_available(get_weapon(slot)):
                    match.select_weapon_key(slot)
                return
        if event.button == 3:
            self.dragging = True
            self.drag_distance = 0.0
            return
        if event.button != 1 or not self.human_turn or self.paused:
            return
        if self.menu.open:
            weapon = self.menu.weapon_at(event.pos)
            if weapon is not None and match.is_available(weapon):
                match.select_weapon_key(weapon.key)
            if weapon is not None or not self.menu.rect.collidepoint(event.pos):
                self.menu.open = False
            return
        world_x, world_y = self.camera.to_world(*event.pos)
        if match.weapon.needs_target:
            match.set_target(world_x, world_y)
        elif match.weapon.aim == AimMode.TARGET_POINT:
            match.fire_at(world_x, world_y)
        elif not self.options.mouse_aim:
            return
        elif match.controlled_actor is not None:
            match.trigger()  # set off the sheep / drop the balloon bomb
        elif match.weapon.aim == AimMode.CHARGED:
            self.mouse_pos = event.pos
            self.input_mode = "mouse"
            self.aim_at_mouse(force=True)
            match.start_charge()
            self.mouse_charging = match.charging
        elif match.weapon.aim in (AimMode.ANGLE, AimMode.NONE):
            self.mouse_pos = event.pos
            if match.weapon.aim == AimMode.ANGLE:
                self.input_mode = "mouse"
                self.aim_at_mouse(force=True)
            match.fire_direct()

    # ------------------------------------------------------------ mouse aim (plan 3, 17.1)
    @property
    def mouse_aiming(self) -> bool:
        match = self.match
        return (
            self.options.mouse_aim
            and self.mouse_seen
            and self.input_mode == "mouse"
            and self.human_turn
            and not self.menu.open
            and not self.paused
            and match.weapon.aim in AIM_MODES
            and match.controlled_actor is None
        )

    def aim_at_mouse(self, force: bool = False) -> None:
        """Turn the mouse position into the normal `face`/`aim` commands (recorded, so replays,
        turn files and LAN games stay identical). Small changes send nothing (A.4.3)."""
        match = self.match
        worm = match.active_worm
        if not worm.alive or not match.can_act:
            return
        mx, my = self.camera.to_world(*self.mouse_pos)
        dx, dy = mx - worm.x, my - worm.y
        if abs(dx) < 3 and abs(dy) < 3:
            return
        facing = 1 if dx >= 0 else -1
        if facing != worm.facing and not match.charging:
            match.face(facing)
        ahead = dx * worm.facing
        if ahead <= 0:  # behind the worm while charging: straight up or down
            angle = AIM_MAX if dy < 0 else AIM_MIN
        else:
            angle = math.atan2(-dy, ahead)
        angle = max(AIM_MIN, min(AIM_MAX, round(angle / AIM_GRID) * AIM_GRID))
        delta = round(angle - worm.aim, 3)
        if abs(delta) >= AIM_GRID - 1e-9 and (force or match.tick % AIM_EVERY == 0):
            match.aim(delta)

    def resize(self, size: tuple[int, int]) -> None:
        """New resolution or aspect ratio: camera, HUD and menus follow (plan 3, phase 21)."""
        self.view_size = size
        self.camera.resize(*size)
        self.renderer.view_width, self.renderer.view_height = size
        self.hud.resize(size)
        self.menu.width, self.menu.height = size
        self._layer = None

    def _edge_scroll(self, dt: float) -> None:
        if not (self.options.edge_scroll and self.mouse_seen and pygame.mouse.get_focused()):
            return
        x, y = self.mouse_pos
        width, height = self.view_size
        dx = -1 if x < EDGE_MARGIN else (1 if x >= width - EDGE_MARGIN else 0)
        dy = -1 if y < EDGE_MARGIN else (1 if y >= height - EDGE_MARGIN else 0)
        if dx or dy:
            self.camera.pan(dx * EDGE_SPEED * dt, dy * EDGE_SPEED * dt)
            self.free_camera = max(self.free_camera, 1.0)

    def _gravestone(self, worm: object) -> tuple[str, tuple[int, int, int]]:
        team = self.match.teams[getattr(worm, "team_index", 0)]
        style = team.profile.gravestone if team.profile is not None else "stein"
        return style, team.color

    def _game_over(self) -> None:
        """Once per match: team statistics and achievements (plan 5.3, 5.6)."""
        if self._finished or not self.record_results:
            return
        self._finished = True
        from src.core.progress import ACHIEVEMENTS, finish_match

        self.new_achievements = finish_match(self.match)
        if self.new_achievements:
            titles = ", ".join(ACHIEVEMENTS[k][0] for k in self.new_achievements)
            self.effects.banner = (f"Erfolg: {titles}", 5.0)

    def _maybe_handover(self, team_index: int) -> None:
        """Hotseat: show "Bereit?" when the turn passes from one human team to another."""
        match = self.match
        humans = [t for t in match.teams if not t.is_ai and t.alive]
        wait = match.scheme.turn.handover_time
        team = match.teams[team_index]
        changed = self._last_human is not None and self._last_human is not team
        if not team.is_ai and len(humans) >= 2 and wait > 0 and changed:
            self.handover = wait
        if not team.is_ai:
            self._last_human = team

    def _draw_handover(self, canvas: pygame.Surface) -> None:
        shade = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        shade.fill((8, 10, 16, 235))
        canvas.blit(shade, (0, 0))
        team = self.match.active_team
        centre = (canvas.get_width() // 2, canvas.get_height() // 2)
        title = fonts.outlined(f"{team.name} ist dran", 64, team.color)
        canvas.blit(title, title.get_rect(center=(centre[0], centre[1] - 40)))
        worm = fonts.text(f"Wurm: {self.match.active_worm.name}", 32, COLOR_TEXT)
        canvas.blit(worm, worm.get_rect(center=(centre[0], centre[1] + 10)))
        hint = f"Bereit? Beliebige Taste  ·  startet in {math.ceil(self.handover)} s"
        line = fonts.text(hint, 26, COLOR_MUTED)
        canvas.blit(line, line.get_rect(center=(centre[0], centre[1] + 56)))

    def map_code(self) -> str:
        from src.core.mapcode import MapCodeError, bundled_schemes, encode

        try:
            return encode(
                self.map_name, self.seed, self.match.scheme, bundled_schemes(), RANDOM_MAP
            )
        except MapCodeError:
            return ""

    def save_record(self) -> Path:
        """F9: save setup + input log so this exact match can be replayed (bug reports)."""
        stamp = time.strftime("%Y-%m-%d_%H-%M-%S")
        path = user_dir("records") / f"partie_{stamp}.json"
        MatchRecord.from_match(self.match, self.map_name).save(path)
        self.effects.banner = (f"Partie gespeichert: {path.name}", 2.5)
        return path

    results_screen = True  # Enter after the match: result cards (missions have their own)

    def _show_results(self) -> None:
        from src.scenes.result_scene import ResultScene

        self.next_scene = ResultScene(self)

    @property
    def rematch_available(self) -> bool:
        return bool(self.configs)

    @property
    def rematch_note(self) -> str:
        if not self.rematch_available:
            return ""
        if self.requested_map == RANDOM_MAP:
            return "Gleiche Teams und Regeln auf einer neuen Zufallskarte"
        return "Gleiche Teams, Regeln und Karte"

    def rematch(self) -> "Scene | None":
        """Same teams and rules, same map; a random map gets a new seed (plan 3, 21.4)."""
        if not self.rematch_available:
            return None
        seed = self.seed
        if self.requested_map == RANDOM_MAP:
            seed = random.Random().randrange(1_000_000)
            while seed == self.seed:
                seed = random.Random().randrange(1_000_000)
        scene = MatchScene(self.configs, self.requested_map, self.rematch_scheme, seed)
        scene.exit_scene = self.exit_scene
        return scene

    def _back_to_menu(self) -> None:
        if self.exit_scene is not None:  # editor test play, missions: back where we came from
            self.next_scene = self.exit_scene()
            return
        from src.scenes.menu import MainMenuScene  # avoid an import cycle

        self.next_scene = MainMenuScene()

    # -------------------------------------------------------------- update
    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        self.mouse_pos = mouse_pos
        if self.human_turn:
            self.quickbar.observe()
        self.hud.show_quickbar = self.human_turn and not self.paused
        self.hud.mouse_pos = self._hud_pos(mouse_pos)
        self.menu.update(dt, calm=self.options.effect_factor <= 0)
        if not self.paused:
            self._edge_scroll(dt)
            self._charge_sound()
        self.last_dt = 0.0 if self.paused else dt
        if self.paused:
            return
        if self.handover > 0:  # hotseat hand-over: the next player confirms first
            self.handover = max(0.0, self.handover - dt)
            return
        if self.summary is not None:
            lines, left = self.summary
            self.summary = (lines, left - dt) if left > dt else None
        if self.effects.hit_stop > 0:  # freeze a moment after big hits (presentation only)
            self.effects.hit_stop -= dt
            self.effects.update(
                dt, self.match.world.terrain, self.match.world.water_level, self.match.world.wind
            )
            return
        if self.slowmo > 0:  # kill-cam: the world runs slower for a moment
            self.slowmo = max(0.0, self.slowmo - dt)
            dt *= SLOWMO_FACTOR
        # Fixed simulation step: identical results for any frame rate (replays, determinism).
        self._accumulator = min(self._accumulator + dt, SIM_DT * MAX_STEPS_PER_FRAME)
        while self._accumulator >= SIM_DT:
            self._accumulator -= SIM_DT
            self._step(SIM_DT)

        world = self.match.world
        if not self.human_turn:
            self.menu.open = False
        for event in world.bus.drain():
            self.effects.spawn(event)
            self.renderer.animator.on_event(event)
            self.speech.on_event(event)
            self.sound.on_event(event)
            self._big_moment(event)
            if isinstance(event, TurnStarted):
                self.round_snapshot = copy.deepcopy(self.match)
            if isinstance(event, GameOver):
                self._game_over()
            if isinstance(event, TurnStarted):
                if self.options.summary:
                    lines = self.match.stats.previous_turn
                    self.summary = (lines[:6], SUMMARY_TIME) if lines else None
                self._maybe_handover(event.team_index)
        self.effects.update(dt, world.terrain, world.water_level, world.wind)
        self.speech.update(dt)
        self._update_camera(dt)

    def _big_moment(self, event: object) -> None:
        """Kill-cam: slow motion and a camera jump on kills, big hits and chain reactions."""
        if self.options.effect_factor <= 0:
            return
        point = None
        if (
            isinstance(event, WormDied | WormDrowned)
            or isinstance(event, ChainReaction)
            and event.count >= 3
            or isinstance(event, Explosion)
            and event.damage >= 60
        ):
            point = (event.x, event.y)
        if point is not None:
            self.slowmo = SLOWMO_TIME
            self.camera.center_on(*point)
            self.free_camera = SLOWMO_TIME

    def replay_last_round(self) -> Scene:
        """R in the pause / game-over screen: watch the current round again."""
        from src.scenes.replay_scene import ReplayScene

        scene = ReplayScene(self, self.round_snapshot, list(self.match.log), self.match.tick)
        self.next_scene = scene
        return scene

    def export_gif(self) -> Path | None:
        """G in the pause / game-over screen: the current round as an animated GIF."""
        from src.render.gif_export import GifError, export_round

        try:
            path = export_round(self.round_snapshot, list(self.match.log), self.match.tick)
        except GifError as error:
            self.effects.banner = (str(error), 4.0)
            return None
        self.effects.banner = (f"GIF gespeichert: {path.name}", 4.0)
        return path

    def _charge_sound(self) -> None:
        """A beep that rises with every eighth of the charge (plan 3, 17.2)."""
        match = self.match
        if not match.charging:
            self.charge_step = -1
            return
        step = min(CHARGE_STEPS - 1, int(match.power * CHARGE_STEPS))
        if step > self.charge_step:
            self.charge_step = step
            self.sound.play(f"charge_{step}", 0.5)

    def _step(self, dt: float) -> None:
        match = self.match
        if not (self.human_turn and match.can_move):
            self.jump_buffer.clear()
        kind = self.jump_buffer.update(dt)
        if kind is not None:
            match.jump(kind)
        if self.human_turn and match.can_move and not self.menu.open:
            pressed = pygame.key.get_pressed()
            held = self.controls.held
            if held(Action.MOVE_LEFT, pressed):
                match.move(-1, dt)
            elif held(Action.MOVE_RIGHT, pressed):
                match.move(1, dt)
            if held(Action.AIM_UP, pressed):
                self.input_mode = "keys"
                match.aim(AIM_SPEED * dt)
            elif held(Action.AIM_DOWN, pressed):
                self.input_mode = "keys"
                match.aim(-AIM_SPEED * dt)
            elif self.mouse_aiming:
                self.aim_at_mouse()
        if self.ai_active:
            self.ai.update(dt)
        match.update(dt)
        if self.mode is not None:
            self.mode.update()
        self.after_step()

    def _update_camera(self, dt: float) -> None:
        match = self.match
        wanted = self._wanted_zoom()
        if abs(self.camera.target_zoom - wanted) > 1e-6:
            self.camera.zoom_to(wanted)
        self.camera.step_zoom(dt)
        if self.free_camera > 0:
            self.free_camera -= dt
            if not match.world.projectiles and not match.world.actors:
                return
        bodies = [a for a in match.world.actors if a.kind != "gravity"]
        if match.world.projectiles or bodies:
            target = match.world.projectiles[0] if match.world.projectiles else bodies[0]
            self.camera.follow(target.x, target.y, dt, stiffness=6.0)
        elif match.active_worm.alive:
            worm = match.active_worm
            ahead = 0.0
            if (
                self.human_turn
                and match.phase == Phase.AIMING
                and match.weapon.aim
                in (
                    AimMode.CHARGED,
                    AimMode.ANGLE,
                )
            ) and not self.mouse_aiming:  # look a bit where the worm aims
                ahead = worm.facing * math.cos(worm.aim) * self.camera.view_width * LOOK_AHEAD
            self.camera.follow(worm.x + ahead, worm.y, dt)

    # ---------------------------------------------------------------- draw
    def draw(self, canvas: pygame.Surface) -> None:
        dx, dy = self.effects.shake_offset()
        self.camera.x += dx
        self.camera.y += dy
        try:
            layer = self._world_layer(canvas)
            self.renderer.draw(layer, self.camera, self.effects, self.last_dt, overlays=False)
            if layer is not canvas:
                pygame.transform.smoothscale(layer, canvas.get_size(), canvas)
            self.renderer.draw_overlays(canvas, self.camera)
        finally:
            self.camera.x -= dx
            self.camera.y -= dy
        match = self.match
        weapon = match.weapon
        aiming = self.human_turn and match.phase == Phase.AIMING and not self.menu.open
        if aiming and weapon.behavior == "girder":
            self._draw_girder_preview(canvas)
        elif aiming and (weapon.aim == AimMode.TARGET_POINT or match.needs_target):
            mx, my = self.mouse_pos
            if weapon.behavior == "airstrike":
                pygame.draw.line(canvas, COLOR_ACCENT, (mx, 0), (mx, my - 12), 1)
            pygame.draw.circle(canvas, COLOR_ACCENT, (mx, my), 12, 2)
            pygame.draw.line(canvas, COLOR_ACCENT, (mx - 16, my), (mx + 16, my), 1)
            pygame.draw.line(canvas, COLOR_ACCENT, (mx, my - 16), (mx, my + 16), 1)
        self.speech.draw(canvas, self.camera)
        if self.mode is not None:
            self._draw_mode(canvas)
        self.hud.show_quickbar = self.human_turn and not self.paused
        self.hud.draw(canvas, self.ai.thinking)
        if self.effects.banner is not None:
            text, life = self.effects.banner
            self.hud.draw_message(canvas, text, life)
        if self.summary is not None:
            self.hud.draw_summary(canvas, *self.summary)
        self.menu.draw(canvas, self.mouse_pos)
        lines = HELP if self.show_help else ("H: Tastenhilfe",)
        for index, line in enumerate(lines):
            canvas.blit(fonts.outlined(line, 20, COLOR_MUTED), (10, 8 + index * 18))
        if self.handover > 0:
            self._draw_handover(canvas)
        if self.paused and self.pause is not None:
            self.pause.draw(canvas)

    def _world_layer(self, canvas: pygame.Surface) -> pygame.Surface:
        """Where the world is drawn: the canvas itself at zoom 1, else a smaller layer."""
        size = self.camera.layer_size
        if size == canvas.get_size():
            return canvas
        if self._layer is None or self._layer.get_size() != size:
            self._layer = (
                pygame.Surface(size).convert()
                if pygame.display.get_surface()
                else pygame.Surface(size)
            )
        return self._layer

    def _draw_mode(self, canvas: pygame.Surface) -> None:
        mode = self.mode
        assert mode is not None
        if mode.hill is not None:
            sx, sy = self.camera.to_canvas(*mode.hill)
            pygame.draw.circle(canvas, (250, 204, 21), (sx, sy), round(60 * self.camera.scale), 2)
            canvas.blit(fonts.outlined("Hügel", 18, (250, 204, 21)), (sx - 20, sy - 80))
        if mode.bounty is not None and mode.bounty.alive:
            sx, sy = self.camera.to_canvas(mode.bounty.x, mode.bounty.y)
            canvas.blit(fonts.outlined("$", 26, (250, 204, 21)), (sx - 6, sy - 76))
        if mode.treasure is not None and mode.treasure.alive:
            sx, sy = self.camera.to_canvas(mode.treasure.x, mode.treasure.y)
            pygame.draw.circle(canvas, (250, 204, 21), (sx, sy), 14, 1)
        for index, line in enumerate(mode.status()):
            label = fonts.outlined(line, 20, COLOR_TEXT if index else (250, 204, 21))
            canvas.blit(label, (canvas.get_width() // 2 - 140, 64 + index * 20))

    def _draw_girder_preview(self, canvas: pygame.Surface) -> None:
        match = self.match
        world_x, world_y = self.camera.to_world(*self.mouse_pos)
        context = FireContext.for_worm(
            match.world,
            match.active_worm,
            match.weapon,
            target_x=world_x,
            target_y=world_y,
            rotation=match.tool_rotation,
        )
        x0, y0, x1, y1 = girder_segment(
            world_x, world_y, match.tool_rotation, match.weapon.param("length", 70)
        )
        color = (150, 158, 172) if girder_fits(context) else COLOR_ACCENT
        start = self.camera.to_canvas(x0, y0)
        end = self.camera.to_canvas(x1, y1)
        thickness = round(match.weapon.param("thickness", 7) * self.camera.scale)
        pygame.draw.line(canvas, color, start, end, thickness)
