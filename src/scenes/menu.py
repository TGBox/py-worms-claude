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
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TEAM_COLORS,
    TEAM_NAMES,
)
from src.ui.portrait import draw_worm
from src.ui.scene import UiScene
from src.ui.theme import CHALK, HEADING, MUTED, MUTED_ITEM, STONE, THEME
from src.ui.widgets import Button, Card, Choice, Heading, Picture, TextInput, Toggle, Widget

TEXT_X = THEME.left  # left edge of the menu text; the reticle sits left of it
COLUMN = 214  # second column of the small "Werkstatt" entries
CONTROLS_HELP = (
    "Steuerung im Spiel",
    "Pfeile/WASD: Laufen & Zielen  ·  Enter: Sprung  ·  Rücktaste: Hochsprung (2×: Salto)",
    "Leertaste: Laden/Schießen  ·  Tab/Rechtsklick: Waffen  ·  F1-F8: Kategorie  ·  1-5: Zünder",
    "P: Pause  ·  F9: Partie speichern  ·  ESC: Zurück  ·  F11: Vollbild",
)
PREVIEW_SIZE = (440, 180)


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
        physics = fonts.styled(f"Physik-Kern: {native.backend_detail()}", "body", 16, MUTED)
        canvas.blit(
            physics, physics.get_rect(bottomright=(canvas.get_width() - 16, SCREEN_HEIGHT - 12))
        )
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
TIME_STEPS = [50, 75, 100, 125, 150]
MAX_TEAMS = 4
CARD_WIDTH = 200
RIGHT_X = 700  # the map column of the battle setup
RIGHT_WIDTH = 520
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
    seed: int | None = None  # drawn when the setup opens, unless `seed_locked`
    seed_locked: bool = False  # keep the seed (and so the map) for the next match
    code_scheme: GameScheme | None = None  # scheme decoded from a map code


class BattleSetupScene(UiScene):
    """Teams as cards, the map with its preview, the rules and the start (plan 3, B.6)."""

    title = "Battle einrichten"
    footer = (
        "Pfeile: wählen  ·  Enter: Team-Details / auslösen  ·  Links/Rechts: ändern  ·  ESC: zurück",
    )
    state = SetupState()  # remembered across matches

    def __init__(self) -> None:
        super().__init__()
        self.maps = available_maps()
        self.schemes = list(list_schemes())
        if self.state.map_index >= len(self.maps):
            self.state.map_index = 0
        if self.state.scheme_name not in self.schemes and self.state.code_scheme is None:
            self.state.scheme_name = self.schemes[0]
        self.teams = list_teams() or [TeamProfile(n, c) for n, c in zip(TEAM_NAMES, TEAM_COLORS)]
        while len(self.state.slots) < MAX_TEAMS:
            self.state.slots.append(
                Slot(self.teams[len(self.state.slots) % len(self.teams)].id, "mittel")
            )
        if self.state.seed is None or not self.state.seed_locked:
            self.state.seed = random.randrange(1_000_000)  # the preview always shows the map
        self.form.second = (RIGHT_X, RIGHT_WIDTH)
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

    def profile(self, index: int) -> TeamProfile:
        slot = self.state.slots[index]
        by_id = {t.id: t for t in self.teams}
        if slot.team_id not in by_id:
            slot.team_id = self.teams[index % len(self.teams)].id
        return by_id[slot.team_id]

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

    # ---------------------------------------------------------------- widgets
    def build(self) -> list[Widget]:
        s = self.state
        widgets: list[Widget] = [Heading(f"Teams ({s.team_count} von {MAX_TEAMS})")]
        for index in range(s.team_count):
            widgets.append(self._card(index))
        if s.team_count < MAX_TEAMS:
            widgets.append(
                Card(
                    "+ Team",
                    "Ein weiteres Team dazunehmen",
                    "add",
                    span=CARD_WIDTH,
                    adder=True,
                    action=self._add_team,
                )
            )
        worm_options: list[tuple[int | None, str]] = [(None, "wie im Schema")]
        worm_options += [(n, str(n)) for n in range(1, 9)]
        widgets += [
            Heading("Regeln"),
            Choice(
                "Schema",
                "Links/Rechts: anderes Schema",
                "scheme",
                options=[(name, name) for name in self.schemes]
                + ([("Code-Schema", "aus Code")] if s.code_scheme else []),
                get=lambda: "Code-Schema" if s.code_scheme else s.scheme_name,
                set=self._set_scheme,
            ),
            Choice(
                "Würmer pro Team",
                "",
                "worms",
                options=worm_options,
                get=lambda: s.worm_count,
                set=lambda value: setattr(s, "worm_count", value),
            ),
            Button(
                "Schema bearbeiten",
                "Regeln, Waffen und Karte ändern",
                "edit",
                action=self._edit_scheme,
            ),
            Button("Zurück", "", "back", span=200, action=self.back),
            Button("Spiel starten", "", "start", span=300, primary=True, action=self._start),
            # second column: the map
            Heading("Karte", side=1),
            Picture(side=1, height=PREVIEW_SIZE[1] + 34, paint=self._paint_preview),
            Choice(
                "Karte",
                "Links/Rechts: andere Karte",
                "map",
                side=1,
                options=[(i, name) for i, name in enumerate(self.maps)],
                get=lambda: s.map_index,
                set=lambda value: setattr(s, "map_index", value),
            ),
            Button(
                "Neu würfeln",
                "Neuer Seed: eine andere Zufallskarte",
                "roll",
                side=1,
                detail=str(s.seed),
                action=self._roll,
            ),
            Toggle(
                "Seed festhalten",
                "An: die Karte bleibt beim nächsten Mal gleich",
                "lock",
                side=1,
                get=lambda: s.seed_locked,
                set=lambda value: setattr(s, "seed_locked", value),
            ),
            TextInput(
                "Karten-Code",
                f"Enter: Code eingeben  ·  dieser: {self.code()}",
                "code",
                side=1,
                get=lambda: "",
                set=self._enter_code,
                max_length=40,
            ),
            Button("Code kopieren", "", "copy", side=1, action=self._copy_code),
        ]
        return widgets

    def _card(self, index: int) -> Card:
        slot = self.state.slots[index]
        profile = self.profile(index)

        def lines() -> list[str]:
            control = "Mensch" if slot.control == "mensch" else f"KI {DIFFICULTIES[slot.control]}"
            result = [control, f"Leben {slot.hp} %  ·  Zeit {slot.time} %"]
            return result + (["+ Superwaffe"] if slot.bonus else [])

        return Card(
            profile.name,
            "Enter: Team, Steuerung und Handicap",
            f"team{index}",
            span=CARD_WIDTH,
            color=profile.color,
            lines=lines,
            action=lambda: self.open_team(index),
            picture=lambda canvas, rect: draw_worm(canvas, rect, profile),
        )

    # ------------------------------------------------------------- team dialog
    def open_team(self, index: int) -> None:
        self.open_dialog(f"Team {index + 1}", lambda: self._team_widgets(index))

    def _team_widgets(self, index: int) -> list[Widget]:
        slot = self.state.slots[index]
        s = self.state
        used = {s.slots[i].team_id for i in range(s.team_count) if i != index}
        teams = [(t.id, t.name) for t in self.teams if t.id not in used]

        def set_team(team_id: str) -> None:
            slot.team_id = team_id
            profile = self.profile(index)
            slot.control = profile.difficulty if profile.is_ai else "mensch"

        controls = [("mensch", "Mensch")] + [
            (c, f"KI {DIFFICULTIES[c]}") for c in CONTROL_STEPS[1:]
        ]
        widgets: list[Widget] = [
            Choice(
                "Team",
                "Gespeicherte Teams (Teams-Menü)",
                "team",
                options=teams,
                get=lambda: slot.team_id,
                set=set_team,
            ),
            Choice(
                "Steuerung",
                "",
                "control",
                options=controls,
                get=lambda: slot.control,
                set=lambda v: setattr(slot, "control", v),
            ),
            Choice(
                "Gesundheit",
                "Handicap: Lebenspunkte der Würmer",
                "hp",
                options=[(v, f"{v} %") for v in HP_STEPS],
                get=lambda: slot.hp,
                set=lambda v: setattr(slot, "hp", v),
            ),
            Choice(
                "Zugzeit",
                "Handicap: Zeit pro Zug",
                "time",
                options=[(v, f"{v} %") for v in TIME_STEPS],
                get=lambda: slot.time,
                set=lambda v: setattr(slot, "time", v),
            ),
            Toggle(
                "Bonus-Superwaffe",
                "Eine Superwaffe des Teams zusätzlich",
                "bonus",
                get=lambda: slot.bonus,
                set=lambda v: setattr(slot, "bonus", v),
            ),
        ]
        if s.team_count > 2:
            widgets.append(
                Button(
                    "Team entfernen",
                    "",
                    "remove",
                    span=230,
                    action=lambda: self._remove_team(index),
                )
            )
        widgets.append(
            Button("Fertig", "", "done", span=180, primary=True, action=self.close_dialog)
        )
        return widgets

    def _add_team(self) -> None:
        s = self.state
        if s.team_count >= MAX_TEAMS:
            return
        s.team_count += 1
        index = s.team_count - 1
        used = {s.slots[i].team_id for i in range(index)}
        if s.slots[index].team_id in used:
            free = [t.id for t in self.teams if t.id not in used]
            if free:
                s.slots[index].team_id = free[0]
        self.rebuild()
        self.form.focus_key(f"team{index}")

    def _remove_team(self, index: int) -> None:
        s = self.state
        slot = s.slots.pop(index)
        s.slots.append(slot)
        s.team_count -= 1
        self.close_dialog()

    # ---------------------------------------------------------------- actions
    def _set_scheme(self, name: str) -> None:
        if name == "Code-Schema":
            return
        self.state.code_scheme = None
        self.state.scheme_name = name
        self.rebuild()

    def _edit_scheme(self) -> None:
        from src.scenes.scheme_editor import SchemeEditorScene

        def close(name: str) -> "BattleSetupScene":
            if name in list_schemes():
                self.state.scheme_name = name
            self.state.code_scheme = None
            return BattleSetupScene()

        self.next_scene = SchemeEditorScene(self.state.scheme_name, close)

    def _roll(self) -> None:
        self.state.seed = random.randrange(1_000_000)
        self.rebuild()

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
        self.state.seed_locked = True
        named = decoded.scheme.name in self.schemes and decoded.scheme.name != "Code-Schema"
        self.state.code_scheme = None if named else decoded.scheme
        if named:
            self.state.scheme_name = decoded.scheme.name
        self.state.worm_count = None
        self.notify("Code übernommen")
        self.rebuild()

    def _copy_code(self) -> None:
        if self.state.seed is None:
            self.state.seed = random.randrange(1_000_000)
        code = self.code()
        copied = copy_to_clipboard(code)
        self.notify(f"{code} {'kopiert' if copied else '(zum Abschreiben)'}")

    def after_change(self) -> None:
        self.rebuild()  # card lines, code and preview follow the choices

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

    def _paint_preview(self, canvas: pygame.Surface, rect: pygame.Rect) -> None:
        preview = self.preview()
        x, y = rect.left + 40, rect.top + 4
        frame = pygame.Rect(x - 2, y - 2, PREVIEW_SIZE[0] + 4, PREVIEW_SIZE[1] + 4)
        pygame.draw.rect(canvas, THEME.field_edge, frame, 2, 6)
        if preview is not None:
            canvas.blit(preview, (x, y))
        code = self.code()
        if code:
            label = fonts.styled(f"Code: {code}", THEME.body_face, 17, MUTED)
            canvas.blit(label, (x, y + PREVIEW_SIZE[1] + 8))

    def draw_under(self, canvas: pygame.Surface) -> None:
        """A dark panel behind the map column, like the side panel on the left."""
        panel = pygame.Rect(RIGHT_X - 8, THEME.top - 30, RIGHT_WIDTH + 16, 520)
        shade = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(shade, (*THEME.panel, 215), shade.get_rect(), 0, 14)
        canvas.blit(shade, panel)
