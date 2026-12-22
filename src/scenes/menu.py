"""Menus: main menu and battle setup (teams, map, scheme, seed, map code)."""

import random
from dataclasses import dataclass, field

import pygame

from src.core import native
from src.core.constants import WORLD_HEIGHT, WORLD_WIDTH
from src.core.mapcode import MapCodeError, bundled_schemes, decode, encode
from src.core.match import TeamConfig
from src.core.scheme import GameScheme, list_schemes, load_scheme_by_name
from src.core.teams import DIFFICULTIES, Handicap, TeamProfile, list_teams
from src.maps import RANDOM_MAP, available_maps, load_map
from src.options import get_options
from src.render import fonts
from src.render.title import build_logo, draw_reticle, side_shade
from src.scenes.ui import ListMenuScene, MenuItem
from src.settings import (
    COLOR_BACKGROUND,
    COLOR_MUTED,
    COLOR_PRIMARY,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TEAM_COLORS,
    TEAM_NAMES,
)
from src.ui.theme import CHALK, HEADING, MUTED, MUTED_ITEM, STONE, THEME

TEXT_X = THEME.left  # left edge of the menu text; the reticle sits left of it
COLUMN = 214  # second column of the small "Werkstatt" entries
CONTROLS_HELP = (
    "Steuerung im Spiel",
    "Pfeile/WASD: Laufen & Zielen  ·  Enter: Sprung  ·  Rücktaste: Hochsprung (2×: Salto)",
    "Leertaste: Laden/Schießen  ·  Tab/Rechtsklick: Waffen  ·  F1-F8: Kategorie  ·  1-5: Zünder",
    "P: Pause  ·  F9: Partie speichern  ·  ESC: Zurück  ·  F11: Vollbild",
)
PREVIEW_SIZE = (300, 150)


def copy_to_clipboard(text: str) -> bool:
    """Best effort: pygame.scrap where available (Windows/macOS/X11)."""
    scrap = getattr(pygame, "scrap", None)
    if scrap is None:
        return False
    try:
        if not scrap.get_init():
            scrap.init()
        scrap.put_text(text)
        return True
    except (pygame.error, AttributeError, NotImplementedError):
        return False


class MainMenuScene(ListMenuScene):
    """Title screen: logo and a left-aligned menu over a live AI battle (Phase 10.7)."""

    def __init__(self) -> None:
        super().__init__()
        self.spectator = None
        if get_options().spectator_menu:
            try:
                from src.scenes.spectator import SpectatorMatch

                self.spectator = SpectatorMatch(focus_shift=SCREEN_WIDTH * 0.18)
            except RuntimeError:  # no room for the worms on this map: plain menu
                self.spectator = None
        self.logo = build_logo(size=84)
        self.shade = side_shade((SCREEN_WIDTH, SCREEN_HEIGHT), 470, 330)
        self.cursor: tuple[float, float] | None = None
        self.calm = get_options().effect_factor <= 0  # no gliding cursor with effects off
        self._sublines = self._read_progress()

    def backdrop_picture(self, size: tuple[int, int]) -> pygame.Surface | None:
        """The AI battle without the menu on top: background of the sub menus (plan 3, B.2)."""
        if self.spectator is None:
            return None
        picture = pygame.Surface(size)
        self.spectator.draw(picture, dim=False)
        return picture

    # ---------------------------------------------------------------- content
    def _read_progress(self) -> dict[str, str]:
        from src.core.daily import TWISTS, daily_setup
        from src.core.progress import load_progress

        progress = load_progress()
        daily = daily_setup()
        best = progress.daily.get(daily.date)
        best_text = f", dein Bestwert {best['best']}" if isinstance(best, dict) else ""
        medals = sum(1 for value in progress.campaign.values() if value)
        lessons = sum(1 for value in progress.tutorials.values() if value)
        return {
            "quick": "Du gegen die KI auf einer neuen Insel",
            "setup": "Teams, Karte und Regeln selbst wählen",
            "campaign": f"{medals} von 24 Missionen geschafft"
            if medals
            else "Vier Kapitel, 24 Missionen",
            "daily": f"Heute: {TWISTS[daily.twist].split(':')[0]}{best_text}",
            "lan": "Mehrere Rechner im selben Netzwerk",
            "tutorial": f"{lessons} von 8 Lektionen erledigt"
            if lessons
            else "Von den ersten Schritten bis zum Enterseil",
        }

    def sections(self) -> list[tuple[str, list[tuple[MenuItem, str, str]]]]:
        """(heading, [(item, subline key, style)]) in the order the arrow keys walk."""

        def item(label: str, action) -> MenuItem:  # type: ignore[no-untyped-def]
            return MenuItem(lambda: label, lambda _d: action())

        return [
            (
                "Spielen",
                [
                    (item("Schnelles Spiel", self._quick_match), "quick", "big"),
                    (item("Battle einrichten", self._setup), "setup", "normal"),
                    (item("Kampagne", self._campaign), "campaign", "normal"),
                    (item("Tägliche Herausforderung", self._daily), "daily", "normal"),
                    (item("LAN-Spiel", self._lan), "lan", "normal"),
                    (item("Tutorial", self._tutorial), "tutorial", "normal"),
                ],
            ),
            (
                "Werkstatt",
                [
                    (item("Teams", self._teams), "", "small"),
                    (item("Schema-Editor", self._schemes), "", "small"),
                    (item("Karten-Editor", self._editor), "", "small"),
                    (item("Fernpartien", self._remote), "", "small"),
                    (item("Mods", self._mods), "", "small"),
                    (item("Optionen", self._options), "", "small"),
                    (item("Beenden", self.back), "", "small"),
                ],
            ),
        ]

    def items(self) -> list[MenuItem]:
        return [entry[0] for _, entries in self.sections() for entry in entries]

    # ------------------------------------------------------------------ frame
    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        super().update(dt, mouse_pos)
        if self.spectator is not None:
            self.spectator.update(dt)
        target = self._target
        if target is not None:
            if self.cursor is None or self.calm:
                self.cursor = target
            else:  # the reticle glides to the chosen entry
                k = min(1.0, dt * 16)
                self.cursor = (
                    self.cursor[0] + (target[0] - self.cursor[0]) * k,
                    self.cursor[1] + (target[1] - self.cursor[1]) * k,
                )

    _target: tuple[float, float] | None = None

    def draw(self, canvas: pygame.Surface) -> None:
        if self.spectator is not None:
            self.spectator.draw(canvas, dim=False)
        else:
            canvas.fill(COLOR_BACKGROUND)
        canvas.blit(self.shade, (0, 0))
        canvas.blit(self.logo, (46, 16))
        tagline = fonts.styled("Ein Worms-Klon in Python", "body", 19, MUTED)
        canvas.blit(tagline, (58, 16 + self.logo.get_height() - 6))
        self.item_rects = []
        y = 178
        index = 0
        for heading, entries in self.sections():
            canvas.blit(fonts.styled(heading, "menu-medium", 17, HEADING), (TEXT_X, y))
            y += 26
            grid = all(style == "small" for _, _, style in entries)
            for number, (entry, subline_key, style) in enumerate(entries):
                selected = index == self.selected
                x = TEXT_X + (COLUMN if grid and number % 2 else 0)
                size = {"big": 38, "normal": 27, "small": 22}[style]
                color = CHALK if selected else (STONE if style != "small" else MUTED_ITEM)
                label = fonts.styled(entry.label(), "menu", size, color)
                top = y
                canvas.blit(label, (x, y))
                bottom = y + label.get_height() - (6 if style == "big" else 4)
                subline = self._sublines.get(subline_key, "")
                if subline:
                    shade = (188, 196, 212) if selected else MUTED
                    text = fonts.styled(subline, "body", 16, shade)
                    canvas.blit(text, (x + 1, bottom))
                    bottom += text.get_height() + 4
                width = COLUMN - 8 if grid else 470
                self.item_rects.append(
                    (index, pygame.Rect(x - 40, top - 2, width + 40, bottom - top + 2))
                )
                if selected:
                    self._target = (x - 24, top + label.get_height() / 2 - 1)
                if not grid or number % 2 or number == len(entries) - 1:
                    y = bottom + (2 if grid else 6)
                index += 1
            y += 16
        if self.cursor is not None:
            draw_reticle(canvas, self.cursor)
        physics = fonts.styled(f"Physik-Kern: {native.backend_name()}", "body", 16, MUTED)
        canvas.blit(physics, physics.get_rect(bottomright=(SCREEN_WIDTH - 16, SCREEN_HEIGHT - 12)))
        if self.message_time > 0:
            note = fonts.styled(self.message, "menu", 22, CHALK)
            canvas.blit(note, (TEXT_X, SCREEN_HEIGHT - 44))

    def _quick_match(self) -> None:
        from src.scenes.match_scene import MatchScene  # avoid an import cycle

        configs = [
            TeamConfig(TEAM_NAMES[0], TEAM_COLORS[0], is_ai=False),
            TeamConfig(TEAM_NAMES[1], TEAM_COLORS[1], is_ai=True),
        ]
        scheme = load_scheme_by_name("Standard")
        self.next_scene = MatchScene(configs, RANDOM_MAP, scheme, random.randrange(1_000_000))

    def _setup(self) -> None:
        self.next_scene = BattleSetupScene()

    def _lan(self) -> None:
        from src.scenes.lan_scene import LanMenuScene

        self.next_scene = LanMenuScene()

    def _remote(self) -> None:
        from src.scenes.remote_scene import RemoteMenuScene

        self.next_scene = RemoteMenuScene()

    def _teams(self) -> None:
        from src.scenes.team_editor import TeamsScene

        self.next_scene = TeamsScene()

    def _schemes(self) -> None:
        from src.scenes.scheme_editor import SchemeEditorScene

        self.next_scene = SchemeEditorScene()

    def _daily(self) -> None:
        from src.scenes.daily_scene import DailyScene

        self.next_scene = DailyScene()

    def _campaign(self) -> None:
        from src.scenes.mission_scenes import CampaignScene

        self.next_scene = CampaignScene()

    def _tutorial(self) -> None:
        from src.scenes.mission_scenes import TutorialMenuScene

        self.next_scene = TutorialMenuScene()

    def _editor(self) -> None:
        from src.scenes.editor_scene import EditorMenuScene

        self.next_scene = EditorMenuScene()

    def _mods(self) -> None:
        from src.scenes.mods_scene import ModsScene

        self.next_scene = ModsScene()

    def _options(self) -> None:
        from src.scenes.options_scene import OptionsScene

        self.next_scene = OptionsScene()


CONTROL_STEPS = ["mensch", "anfaenger", "leicht", "mittel", "schwer", "experte"]
HP_STEPS = [50, 75, 100, 125, 150, 200]
DEFAULT_TEAMS = ["beispiel-rot", "beispiel-piraten", "beispiel-blau", "beispiel-gaertner"]


@dataclass
class Slot:
    """One team in the battle setup: profile + per-match overrides (control, handicap)."""

    team_id: str
    control: str  # "mensch" or a difficulty
    hp: int = 100
    time: int = 100
    bonus: bool = False  # +1 of the team's super weapon


def default_slots() -> list[Slot]:
    return [Slot(DEFAULT_TEAMS[0], "mensch")] + [Slot(t, "mittel") for t in DEFAULT_TEAMS[1:]]


@dataclass
class SetupState:
    team_count: int = 2
    team_ai: tuple[bool, ...] = (False, True, True, True)
    slots: list[Slot] = field(default_factory=default_slots)
    map_index: int = 0
    scheme_name: str = "Standard"
    worm_count: int | None = None  # None = value from the scheme
    seed: int | None = None  # None = new random seed for every match
    code_scheme: GameScheme | None = None  # scheme decoded from a map code


class BattleSetupScene(ListMenuScene):
    title = "Battle einrichten"
    footer = CONTROLS_HELP
    state = SetupState()  # remembered across matches
    font_size = 30

    def __init__(self) -> None:
        super().__init__()
        self.maps = available_maps()
        self.schemes = list(list_schemes())
        if self.state.map_index >= len(self.maps):
            self.state.map_index = 0
        if self.state.scheme_name not in self.schemes and self.state.code_scheme is None:
            self.state.scheme_name = self.schemes[0]
        self.teams = list_teams() or [TeamProfile(n, c) for n, c in zip(TEAM_NAMES, TEAM_COLORS)]
        while len(self.state.slots) < 4:
            self.state.slots.append(
                Slot(self.teams[len(self.state.slots) % len(self.teams)].id, "mittel")
            )
        self._preview: pygame.Surface | None = None
        self._preview_key: tuple[object, ...] | None = None

    def back(self) -> None:
        self.next_scene = MainMenuScene()

    # ------------------------------------------------------------------ model
    def scheme(self) -> GameScheme:
        s = self.state
        scheme = s.code_scheme.copy() if s.code_scheme else load_scheme_by_name(s.scheme_name)
        if s.worm_count is not None:
            scheme.worms.count = s.worm_count
        return scheme

    def map_name(self) -> str:
        return self.maps[self.state.map_index]

    def code(self) -> str:
        if self.state.seed is None:
            return ""
        try:
            return encode(
                self.map_name(), self.state.seed, self.scheme(), bundled_schemes(), RANDOM_MAP
            )
        except MapCodeError:
            return ""

    def items(self) -> list[MenuItem]:
        s = self.state
        result = [MenuItem(lambda: f"Teams: {s.team_count}", self._change_team_count)]
        for index in range(s.team_count):
            result += self._slot_items(index)

        def worms() -> str:
            return "Schema" if s.worm_count is None else str(s.worm_count)

        def scheme_label() -> str:
            return "aus Code" if s.code_scheme else s.scheme_name

        def seed_label() -> str:
            return "zufällig" if s.seed is None else str(s.seed)

        result += [
            MenuItem(lambda: f"Schema: {scheme_label()}", self._change_scheme),
            MenuItem(lambda: "Schema bearbeiten", lambda _d: self._edit_scheme()),
            MenuItem(lambda: f"Würmer pro Team: {worms()}", self._change_worms),
            MenuItem(lambda: f"Karte: {self.map_name()}", self._change_map),
            MenuItem(
                lambda: f"Seed: {seed_label()}",
                self._change_seed,
                hint="Links: zufällig  ·  Rechts: neuen Seed würfeln (Karte festhalten)",
            ),
            MenuItem(
                lambda: "Karten-Code eingeben",
                lambda _d: None,
                text=self._enter_code,
                hint=f"Code dieser Einstellung: {self.code() or '(erst Seed festlegen)'}",
            ),
            MenuItem(lambda: "Code kopieren", lambda _d: self._copy_code()),
            MenuItem(lambda: "Spiel starten", lambda _d: self._start(), COLOR_PRIMARY),
            MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED),
        ]
        return result

    def profile(self, index: int) -> TeamProfile:
        slot = self.state.slots[index]
        by_id = {t.id: t for t in self.teams}
        if slot.team_id not in by_id:
            slot.team_id = self.teams[index % len(self.teams)].id
        return by_id[slot.team_id]

    def _slot_items(self, index: int) -> list[MenuItem]:
        slot = self.state.slots[index]

        def team_label() -> str:
            return f"Team {index + 1}: {self.profile(index).name}"

        def change_team(direction: int) -> None:
            ids = [t.id for t in self.teams]
            used = {self.state.slots[i].team_id for i in range(self.state.team_count) if i != index}
            current = ids.index(slot.team_id) if slot.team_id in ids else 0
            for step in range(1, len(ids) + 1):
                candidate = ids[(current + direction * step) % len(ids)]
                if candidate not in used:
                    slot.team_id = candidate
                    profile = self.profile(index)
                    slot.control = profile.difficulty if profile.is_ai else "mensch"
                    return

        def control_label() -> str:
            control = "Mensch" if slot.control == "mensch" else f"KI {DIFFICULTIES[slot.control]}"
            return f"    Steuerung: {control}"

        def change_control(direction: int) -> None:
            current = CONTROL_STEPS.index(slot.control) if slot.control in CONTROL_STEPS else 0
            slot.control = CONTROL_STEPS[(current + direction) % len(CONTROL_STEPS)]

        def handicap_label() -> str:
            return f"    Gesundheit: {slot.hp} %"

        def change_handicap(direction: int) -> None:
            index_hp = HP_STEPS.index(slot.hp) if slot.hp in HP_STEPS else 2
            slot.hp = HP_STEPS[(index_hp + direction) % len(HP_STEPS)]

        def change_time(direction: int) -> None:
            slot.time = max(50, min(150, slot.time + 25 * direction))

        color = self.profile(index).color
        return [
            MenuItem(team_label, change_team, color, hint="Links/Rechts: anderes Team"),
            MenuItem(control_label, change_control, color),
            MenuItem(handicap_label, change_handicap, color, hint="Links/Rechts: Gesundheit"),
            MenuItem(lambda: f"    Zugzeit: {slot.time} %", change_time, color),
            MenuItem(
                lambda: f"    Bonus-Superwaffe: {'ja' if slot.bonus else 'nein'}",
                lambda _d: setattr(slot, "bonus", not slot.bonus),
                color,
            ),
        ]

    def _change_team_count(self, direction: int) -> None:
        self.state.team_count = (self.state.team_count - 2 + direction) % 3 + 2

    def config(self, index: int) -> TeamConfig:
        slot = self.state.slots[index]
        profile = self.profile(index)
        is_ai = slot.control != "mensch"
        extra = {profile.superweapon: 1} if slot.bonus and profile.superweapon else {}
        return TeamConfig(
            profile.name,
            profile.color,
            is_ai,
            difficulty=slot.control if is_ai else profile.difficulty,
            personality=profile.personality,
            handicap=Handicap(slot.hp, slot.time, extra),
            profile=profile,
        )

    def _change_scheme(self, direction: int) -> None:
        self.state.code_scheme = None
        self.schemes = list(list_schemes())
        names = self.schemes
        index = names.index(self.state.scheme_name) if self.state.scheme_name in names else 0
        self.state.scheme_name = names[(index + direction) % len(names)]

    def _edit_scheme(self) -> None:
        from src.scenes.scheme_editor import SchemeEditorScene

        def close(name: str) -> "BattleSetupScene":
            if name in list_schemes():
                self.state.scheme_name = name
            self.state.code_scheme = None
            return BattleSetupScene()

        self.next_scene = SchemeEditorScene(self.state.scheme_name, close)

    def _change_worms(self, direction: int) -> None:
        options: list[int | None] = [None, 1, 2, 3, 4, 5, 6, 7, 8]
        index = options.index(self.state.worm_count)
        self.state.worm_count = options[(index + direction) % len(options)]

    def _change_map(self, direction: int) -> None:
        self.state.map_index = (self.state.map_index + direction) % len(self.maps)

    def _change_seed(self, direction: int) -> None:
        self.state.seed = None if direction < 0 else random.randrange(1_000_000)

    def _enter_code(self, text: str) -> None:
        if not text:
            return
        try:
            decoded = decode(text, self.maps, bundled_schemes(), RANDOM_MAP)
        except MapCodeError as error:
            self.notify(str(error))
            return
        self.state.map_index = self.maps.index(decoded.map_name)
        self.state.seed = decoded.seed
        named = decoded.scheme.name in self.schemes and decoded.scheme.name != "Code-Schema"
        self.state.code_scheme = None if named else decoded.scheme
        if named:
            self.state.scheme_name = decoded.scheme.name
        self.state.worm_count = None
        self.notify("Code übernommen")

    def _copy_code(self) -> None:
        if self.state.seed is None:
            self.state.seed = random.randrange(1_000_000)
        code = self.code()
        copied = copy_to_clipboard(code)
        self.notify(f"{code} {'kopiert' if copied else '(zum Abschreiben)'}")

    def _start(self) -> None:
        from src.scenes.match_scene import MatchScene  # avoid an import cycle

        s = self.state
        configs = [self.config(i) for i in range(s.team_count)]
        seed = s.seed if s.seed is not None else random.randrange(1_000_000)
        self.next_scene = MatchScene(configs, self.map_name(), self.scheme(), seed)

    # -------------------------------------------------------------- preview
    def preview(self) -> pygame.Surface | None:
        """Small picture of the map (only when the seed is fixed or a PNG map is chosen)."""
        s = self.state
        terrain = self.scheme().terrain
        key = (
            self.map_name(),
            s.seed,
            terrain.water_level,
            terrain.islands,
            terrain.caves,
            terrain.platforms,
            terrain.roughness,
            terrain.style,
            terrain.theme,
        )
        if key == self._preview_key:
            return self._preview
        self._preview_key = key
        if self.map_name() == RANDOM_MAP and s.seed is None:
            self._preview = None
            return None
        from src.render.themes import theme

        loaded = load_map(self.map_name(), s.seed or 0, terrain.water_level, terrain)
        palette = theme(terrain.theme)
        data = loaded.terrain.data
        width, height = PREVIEW_SIZE
        surface = pygame.Surface(PREVIEW_SIZE)
        surface.fill(palette.sky_bottom)
        step_x, step_y = WORLD_WIDTH / width, WORLD_HEIGHT / height
        for x in range(width):
            column = int(x * step_x)
            run_start = None
            for y in range(height + 1):
                solid = y < height and data[int(y * step_y) * WORLD_WIDTH + column]
                if solid and run_start is None:
                    run_start = y
                elif not solid and run_start is not None:
                    surface.fill(palette.soil, (x, run_start, 1, y - run_start))
                    run_start = None
        water = int(terrain.water_level / step_y)
        surface.fill(palette.water, (0, water, width, height - water))
        self._preview = surface
        return surface

    def draw(self, canvas: pygame.Surface) -> None:
        super().draw(canvas)
        preview = self.preview()
        x, y = canvas.get_width() - PREVIEW_SIZE[0] - 30, 170
        if preview is not None:
            canvas.blit(preview, (x, y))
            frame = (x - 1, y - 1, PREVIEW_SIZE[0] + 2, PREVIEW_SIZE[1] + 2)
            pygame.draw.rect(canvas, COLOR_MUTED, frame, 1)
        else:
            label = fonts.text("Vorschau: Seed festlegen", 22, COLOR_MUTED)
            canvas.blit(label, (x, y))
