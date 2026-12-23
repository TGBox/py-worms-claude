"""Map editor (Phase 8): draw terrain, place start points, objects and mission markers,
undo/redo, save/load (ADR-0005), PNG import and test play."""

import copy
import random
from pathlib import Path

import pygame

from src import display
from src.core.constants import WORLD_HEIGHT, WORLD_WIDTH
from src.core.editor import AIR, HARD, SOIL, EditorDocument
from src.core.mapfile import (
    MapData,
    MapFileError,
    load_map_folder,
    map_folders,
    save_map,
    user_maps_dir,
)
from src.core.match import Match, TeamConfig
from src.core.scheme import GameScheme, TerrainOptions, load_scheme_by_name
from src.core.terrain import Terrain
from src.maps import loaded_from_data, read_picture
from src.render import fonts
from src.render.camera import Camera
from src.render.terrain_view import TerrainView
from src.render.themes import THEMES, theme
from src.scenes.base import Scene
from src.scenes.ui import MenuItem
from src.settings import (
    COLOR_MUTED,
    COLOR_PRIMARY,
    COLOR_TEXT,
    SCREEN_HEIGHT,
    TEAM_COLORS,
    TEAM_NAMES,
)
from src.ui.items import ItemsScene
from src.ui.theme import THEME

TOOLS = (
    ("pinsel", "Pinsel"),
    ("radierer", "Radierer"),
    ("rechteck", "Rechteck"),
    ("ellipse", "Ellipse"),
    ("polygon", "Polygon"),
    ("fuellen", "Füllen"),
    ("hart", "Hart-Pinsel"),
    ("start", "Startpunkt"),
    ("objekt", "Objekt"),
    ("marker", "Missionsziel"),
)
TOOL_KEYS = {getattr(pygame, f"K_{(i + 1) % 10}"): key for i, (key, _) in enumerate(TOOLS)}
OBJECT_KINDS = ("mine", "barrel", "crate")
OBJECT_NAMES = {"mine": "Mine", "barrel": "Fass", "crate": "Kiste"}
ZOOMS = (0.5, 1.0, 2.0)
TOOLBAR = 34
HELP = (
    "1-0 Werkzeug · [ ] Größe · Tab Team · O Objektart · Entf Objekt löschen · Strg+Z/Y · "
    "T Thema · Bild auf/ab Wasser · G Neue Insel · Strg+S Speichern · F5 Testspielen · Esc"
)


def blank_map(name: str = "Neue Karte") -> MapData:
    return MapData(name, Terrain(WORLD_WIDTH, WORLD_HEIGHT), water_level=WORLD_HEIGHT - 80)


class EditorScene(Scene):
    def __init__(self, data: MapData | None = None, seed: int = 1) -> None:
        super().__init__()
        self.doc = EditorDocument(data or blank_map())
        self.seed = seed
        self.camera = Camera(display.width(), SCREEN_HEIGHT - TOOLBAR, WORLD_WIDTH, WORLD_HEIGHT)
        self.camera.center_on(WORLD_WIDTH / 2, WORLD_HEIGHT * 0.7)
        self.zoom = 1.0
        self.tool = "pinsel"
        self.size = 18
        self.team = -1
        self.object_kind = "mine"
        self.drag_start: tuple[float, float] | None = None
        self.last_point: tuple[float, float] | None = None
        self.polygon: list[tuple[float, float]] = []
        self.panning = False
        self.mouse = (0, 0)
        self.naming: str | None = None  # file name being typed for "save"
        self.message = ""
        self.message_time = 0.0
        self.tool_rects: list[tuple[str, pygame.Rect]] = []
        self._rebuild_view()

    # ------------------------------------------------------------ helpers
    @property
    def data(self) -> MapData:
        return self.doc.data

    def _rebuild_view(self) -> None:
        texture = None
        if self.data.texture is not None:
            size = (self.data.terrain.width, self.data.terrain.height)
            texture = pygame.image.frombytes(self.data.texture, size, "RGBA")
        self.view = TerrainView(self.data.terrain, texture, self.seed, theme(self.data.theme))
        self._view_theme = self.data.theme
        self.doc.dirty.clear()
        self.doc.full_redraw = False

    def notify(self, text: str) -> None:
        self.message, self.message_time = text, 3.0

    def to_world(self, pos: tuple[int, int]) -> tuple[float, float]:
        x, y = pos[0], pos[1] - TOOLBAR
        return self.camera.x + x / self.zoom, self.camera.y + y / self.zoom

    def to_screen(self, x: float, y: float) -> tuple[int, int]:
        return (
            round((x - self.camera.x) * self.zoom),
            round((y - self.camera.y) * self.zoom) + TOOLBAR,
        )

    def _set_zoom(self, step: int) -> None:
        index = ZOOMS.index(self.zoom)
        index = max(0, min(len(ZOOMS) - 1, index + step))
        cx, cy = self.to_world(self.mouse)
        self.zoom = ZOOMS[index]
        self.camera.view_width = round(display.width() / self.zoom)
        self.camera.view_height = round((SCREEN_HEIGHT - TOOLBAR) / self.zoom)
        self.camera.center_on(cx, cy)

    def _value(self) -> int:
        return {"radierer": AIR, "hart": HARD}.get(self.tool, SOIL)

    # -------------------------------------------------------------- input
    def handle_event(self, event: pygame.event.Event) -> None:
        if self.naming is not None:
            self._name_key(event)
            return
        if event.type == pygame.KEYDOWN:
            self._key(event)
        elif event.type == pygame.MOUSEMOTION:
            self.mouse = event.pos
            if self.panning:
                self.camera.pan(-event.rel[0] / self.zoom, -event.rel[1] / self.zoom)
            elif self.last_point is not None and self.tool in ("pinsel", "radierer", "hart"):
                x, y = self.to_world(event.pos)
                self.doc.line(*self.last_point, x, y, self.size, self._value())
                self.last_point = (x, y)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self.mouse = event.pos
            if event.button == 1:
                if event.pos[1] < TOOLBAR:
                    self._toolbar_click(event.pos)
                else:
                    self._press(self.to_world(event.pos))
            elif event.button == 3:
                if self.tool == "polygon" and len(self.polygon) >= 3:
                    self.doc.polygon(self.polygon, SOIL)  # right click closes the polygon
                    self.polygon = []
                else:
                    self.panning = True
            elif event.button == 4:
                self._set_zoom(1)
            elif event.button == 5:
                self._set_zoom(-1)
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1:
                self._release(self.to_world(event.pos))
            elif event.button == 3:
                self.panning = False
        elif event.type == getattr(pygame, "MOUSEWHEEL", -1):
            self._set_zoom(1 if event.y > 0 else -1)

    def _press(self, point: tuple[float, float]) -> None:
        x, y = point
        tool, doc = self.tool, self.doc
        if tool in ("pinsel", "radierer", "hart"):
            doc.begin()
            doc.brush(x, y, self.size, self._value())
            self.last_point = point
        elif tool in ("rechteck", "ellipse"):
            self.drag_start = point
        elif tool == "polygon":
            self.polygon.append(point)
        elif tool == "fuellen":
            doc.fill(x, y, AIR if doc.terrain.is_solid(x, y) else SOIL)  # fill air, clear ground
        elif tool == "start":
            doc.place("spawn", x, y, self.team)
        elif tool == "objekt":
            doc.place(self.object_kind, x, y)
        elif tool == "marker":
            doc.place("marker", x, y)

    def _release(self, point: tuple[float, float]) -> None:
        if self.last_point is not None:
            self.doc.commit()
            self.last_point = None
        if self.drag_start is not None:
            x0, y0 = self.drag_start
            if self.tool == "rechteck":
                self.doc.rect(x0, y0, *point, SOIL)
            else:
                self.doc.ellipse(x0, y0, *point, SOIL)
            self.drag_start = None

    def _toolbar_click(self, pos: tuple[int, int]) -> None:
        for key, rect in self.tool_rects:
            if rect.collidepoint(pos):
                self.tool = key
                self.polygon = []

    def _key(self, event: pygame.event.Event) -> None:
        key = event.key
        ctrl = bool(pygame.key.get_mods() & getattr(pygame, "KMOD_CTRL", 0)) or getattr(
            event, "mod", 0
        ) & getattr(pygame, "KMOD_CTRL", 0)
        if key == pygame.K_ESCAPE:
            if self.polygon:
                self.polygon = []
            else:
                self.next_scene = EditorMenuScene()
        elif ctrl and key == pygame.K_z:
            self.notify("Rückgängig" if self.doc.undo() else "Nichts rückgängig zu machen")
        elif ctrl and key == pygame.K_y:
            self.notify("Wiederholt" if self.doc.redo() else "Nichts zu wiederholen")
        elif ctrl and key == pygame.K_s:
            self.naming = self.data.name
        elif key in TOOL_KEYS:
            self.tool = TOOL_KEYS[key]
            self.polygon = []
        elif key == pygame.K_LEFTBRACKET:
            self.size = max(2, self.size - 2)
        elif key == pygame.K_RIGHTBRACKET:
            self.size = min(120, self.size + 2)
        elif key == pygame.K_TAB:
            self.team = self.team + 1 if self.team < 3 else -1
        elif key == pygame.K_o:
            index = OBJECT_KINDS.index(self.object_kind)
            self.object_kind = OBJECT_KINDS[(index + 1) % len(OBJECT_KINDS)]
            self.tool = "objekt"
        elif key == pygame.K_DELETE or key == pygame.K_BACKSPACE:
            if not self.doc.remove_near(*self.to_world(self.mouse), 20):
                self.notify("Kein Objekt unter dem Mauszeiger")
        elif key == pygame.K_t:
            names = list(THEMES)
            self.doc.set_theme(
                names[(names.index(self.data.theme) + 1) % len(names)]
                if self.data.theme in names
                else names[0]
            )
        elif key == pygame.K_PAGEUP:
            self.doc.set_water(self.data.water_level - 20)
        elif key == pygame.K_PAGEDOWN:
            self.doc.set_water(self.data.water_level + 20)
        elif key == pygame.K_g:
            self.seed += 1
            self.doc.generate(TerrainOptions(), self.seed)
            self.notify(f"Neue Insel (Seed {self.seed})")
        elif key == pygame.K_F5:
            self.test_play()

    def _name_key(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN or self.naming is None:
            return
        if event.key == pygame.K_RETURN:
            name = self.naming.strip() or "Neue Karte"
            self.naming = None
            self.save(name)
        elif event.key == pygame.K_ESCAPE:
            self.naming = None
        elif event.key == pygame.K_BACKSPACE:
            self.naming = self.naming[:-1]
        elif getattr(event, "unicode", "") and event.unicode.isprintable():
            self.naming = (self.naming + event.unicode)[:40]

    # ------------------------------------------------------------ actions
    def save(self, name: str) -> Path:
        self.data.name = name
        folder = save_map(self.data)
        self.notify(f"Gespeichert: {folder.name}")
        return folder

    def test_play(self) -> None:
        """F5: a quick match (you against the AI) on exactly this map."""
        from src.scenes.match_scene import MatchScene

        if len(self.data.terrain.data) and not self.data.terrain.solid_count():
            self.notify("Die Karte ist leer: erst etwas Boden zeichnen")
            return
        scheme = copy.deepcopy(load_scheme_by_name("Standard"))
        scheme.terrain.theme = self.data.theme
        scheme.terrain.water_level = self.data.water_level
        scheme.turn.handover_time = 0
        configs = [
            TeamConfig(TEAM_NAMES[0], TEAM_COLORS[0], is_ai=False),
            TeamConfig(TEAM_NAMES[1], TEAM_COLORS[1], is_ai=True),
        ]
        loaded = loaded_from_data(copy.deepcopy(self.data))
        try:
            match = Match.create(configs, loaded.terrain, self.seed, scheme, layout=loaded.data)
        except RuntimeError:
            self.notify("Kein Platz für die Würmer: mehr Boden oder Startpunkte setzen")
            return
        scene = MatchScene(configs, loaded.name, scheme, self.seed, prepared=(match, loaded))
        scene.record_results = False
        data = self.data
        scene.exit_scene = lambda: EditorScene(data, self.seed)
        self.next_scene = scene

    # ---------------------------------------------------------- update/draw
    def update(self, dt: float, mouse_pos: tuple[int, int]) -> None:
        self.message_time = max(0.0, self.message_time - dt)
        keys = pygame.key.get_pressed()
        speed = 900 * dt / self.zoom
        dx = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        dy = (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w])
        if (
            (dx or dy)
            and self.naming is None
            and not pygame.key.get_mods() & getattr(pygame, "KMOD_CTRL", 0)
        ):
            self.camera.pan(dx * speed, dy * speed)

    def _sync_view(self) -> None:
        doc = self.doc
        if doc.full_redraw or self._view_theme != self.data.theme:
            self._rebuild_view()
            return
        for x0, y0, x1, y1 in doc.dirty:
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            radius = max(x1 - x0, y1 - y0) // 2 + 2
            doc.terrain.carved.append((cx, cy, radius))
        doc.dirty.clear()
        self.view.sync()

    def draw(self, canvas: pygame.Surface) -> None:
        self._sync_view()
        palette = theme(self.data.theme)
        canvas.fill(palette.sky_bottom)
        view_w = round(display.width() / self.zoom)
        view_h = round((SCREEN_HEIGHT - TOOLBAR) / self.zoom)
        window = pygame.Surface((view_w, view_h), pygame.SRCALPHA)
        window.blit(self.view.surface, (-round(self.camera.x), -round(self.camera.y)))
        if self.zoom != 1.0:
            window = pygame.transform.scale(window, (display.width(), SCREEN_HEIGHT - TOOLBAR))
        canvas.blit(window, (0, TOOLBAR))
        self._draw_water(canvas)
        self._draw_objects(canvas)
        self._draw_preview(canvas)
        self._draw_toolbar(canvas)

    def _draw_water(self, canvas: pygame.Surface) -> None:
        _, top = self.to_screen(0, self.data.water_level)
        if top < SCREEN_HEIGHT:
            water = pygame.Surface(
                (display.width(), SCREEN_HEIGHT - max(TOOLBAR, top)), pygame.SRCALPHA
            )
            water.fill((*theme(self.data.theme).water, 150))
            canvas.blit(water, (0, max(TOOLBAR, top)))
            pygame.draw.line(canvas, (180, 220, 255), (0, top), (display.width(), top), 2)

    def _draw_objects(self, canvas: pygame.Surface) -> None:
        for spawn in self.data.spawns:
            sx, sy = self.to_screen(spawn.x, spawn.y)
            color = (
                TEAM_COLORS[spawn.team % len(TEAM_COLORS)] if spawn.team >= 0 else (255, 255, 255)
            )
            pygame.draw.circle(canvas, color, (sx, sy), 7, 2)
            pygame.draw.line(canvas, color, (sx, sy - 14), (sx, sy - 6), 2)
        for item in self.data.items:
            sx, sy = self.to_screen(item.x, item.y)
            color = {"mine": (90, 90, 100), "barrel": (200, 60, 50), "crate": (200, 160, 90)}[
                item.kind
            ]
            if item.kind == "crate":
                pygame.draw.rect(canvas, color, (sx - 7, sy - 7, 14, 14))
            else:
                pygame.draw.circle(canvas, color, (sx, sy), 6)
        for marker in self.data.markers:
            sx, sy = self.to_screen(marker.x, marker.y)
            pygame.draw.circle(
                canvas, (255, 210, 60), (sx, sy), max(4, round(marker.radius * self.zoom)), 2
            )
            label = fonts.text(marker.id, 16, (255, 210, 60))
            canvas.blit(label, (sx + 6, sy - 20))

    def _draw_preview(self, canvas: pygame.Surface) -> None:
        mx, my = self.mouse
        if my < TOOLBAR:
            return
        if self.tool in ("pinsel", "radierer", "hart"):
            pygame.draw.circle(
                canvas, COLOR_TEXT, (mx, my), max(2, round(self.size * self.zoom)), 1
            )
        if self.drag_start is not None:
            ax, ay = self.to_screen(*self.drag_start)
            rect = pygame.Rect(min(ax, mx), min(ay, my), abs(mx - ax), abs(my - ay))
            if self.tool == "rechteck":
                pygame.draw.rect(canvas, COLOR_PRIMARY, rect, 1)
            else:
                pygame.draw.ellipse(canvas, COLOR_PRIMARY, rect, 1)
        if self.polygon:
            points = [self.to_screen(*p) for p in self.polygon] + [(mx, my)]
            if len(points) >= 2:
                pygame.draw.lines(canvas, COLOR_PRIMARY, False, points, 1)

    def _draw_toolbar(self, canvas: pygame.Surface) -> None:
        """Tool bar on top and status bar below in the style of the menus (plan 3, 20.6)."""
        t = THEME
        bar = pygame.Surface((display.width(), TOOLBAR), pygame.SRCALPHA)
        bar.fill((*t.panel, 235))
        canvas.blit(bar, (0, 0))
        pygame.draw.line(canvas, t.field_edge, (0, TOOLBAR - 1), (display.width(), TOOLBAR - 1))
        self.tool_rects = []
        x = 10
        for index, (key, label) in enumerate(TOOLS):
            text = f"{(index + 1) % 10} {label}"
            if key == "objekt":
                text += f": {OBJECT_NAMES[self.object_kind]}"
            if key == "start":
                text += f": {'frei' if self.team < 0 else TEAM_NAMES[self.team % len(TEAM_NAMES)]}"
            active = key == self.tool
            surface = fonts.styled(text, t.body_face, 17, t.focus if active else t.text)
            rect = pygame.Rect(x - 6, 5, surface.get_width() + 12, TOOLBAR - 10)
            if active:
                pygame.draw.rect(canvas, t.field, rect, 0, 12)
                pygame.draw.rect(canvas, t.accent, rect, 2, 12)
            canvas.blit(surface, surface.get_rect(midleft=(x, rect.centery)))
            self.tool_rects.append((key, rect))
            x += surface.get_width() + 16
        status_bar = pygame.Surface((display.width(), 56), pygame.SRCALPHA)
        status_bar.fill((*t.panel, 220))
        canvas.blit(status_bar, (0, SCREEN_HEIGHT - 56))
        status = (
            f"{self.data.name}  ·  Thema {self.data.theme}  ·  Größe {self.size}  ·  "
            f"Zoom {self.zoom:g}×"
        )
        canvas.blit(fonts.styled(status, t.item_face, 19, t.focus), (12, SCREEN_HEIGHT - 52))
        canvas.blit(fonts.styled(HELP, t.body_face, 15, t.muted), (12, SCREEN_HEIGHT - 26))
        if self.message_time > 0:
            note = fonts.styled(self.message, t.item_face, 22, t.focus)
            box = note.get_rect(midtop=(display.width() // 2, TOOLBAR + 12)).inflate(28, 12)
            pygame.draw.rect(canvas, t.panel, box, 0, 10)
            canvas.blit(note, note.get_rect(center=box.center))
        if self.naming is not None:
            box = pygame.Rect(display.width() // 2 - 300, SCREEN_HEIGHT // 2 - 50, 600, 100)
            pygame.draw.rect(canvas, t.panel, box, 0, 14)
            pygame.draw.rect(canvas, t.field_edge, box, 2, 14)
            title = fonts.styled("Name der Karte", "menu-medium", 17, t.heading)
            canvas.blit(title, (box.left + 24, box.top + 14))
            prompt = fonts.styled(f"{self.naming}_", t.item_face, 28, t.focus)
            canvas.blit(prompt, (box.left + 24, box.top + 44))


class EditorMenuScene(ItemsScene):
    """Start page of the editor: new map, generator, own maps, PNG import."""

    title = "Karten-Editor"
    footer = ("Eigene Karten liegen im Datenordner unter maps/.",)

    def __init__(self) -> None:
        super().__init__()
        self.picture = ""

    def items(self) -> list[MenuItem]:
        items = [
            MenuItem(lambda: "Neue leere Karte", lambda _d: self._open(blank_map()), COLOR_PRIMARY),
            MenuItem(lambda: "Neue Insel (Generator)", lambda _d: self._island()),
            MenuItem(
                lambda: f"Bild importieren (PNG-Pfad): {self.picture or '-'}",
                lambda _d: None,
                text=self._import,
                current_text=lambda: self.picture,
                hint="Alpha-Kanal = Boden, Farben bleiben als Textur erhalten",
            ),
        ]
        own = user_maps_dir()
        for name, folder in map_folders().items():
            if folder.parent == own:
                items.append(
                    MenuItem(lambda n=name: f"Bearbeiten: {n}", lambda _d, f=folder: self._load(f))
                )
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    def back(self) -> None:
        from src.scenes.menu import MainMenuScene

        self.next_scene = MainMenuScene()

    def _open(self, data: MapData, seed: int = 1) -> None:
        self.next_scene = EditorScene(data, seed)

    def _island(self) -> None:
        seed = random.randrange(1_000_000)
        data = blank_map("Neue Insel")
        scene = EditorScene(data, seed)
        scene.doc.generate(GameScheme().terrain, seed)
        scene.doc.undo_stack.clear()
        self.next_scene = scene

    def _load(self, folder: Path) -> None:
        try:
            self._open(load_map_folder(folder))
        except MapFileError as error:
            self.notify(str(error))

    def _import(self, path_text: str) -> None:
        self.picture = path_text.strip().strip('"')
        path = Path(self.picture).expanduser()
        try:
            rgba = read_picture(path, (WORLD_WIDTH, WORLD_HEIGHT))
        except (pygame.error, OSError, FileNotFoundError) as error:
            self.notify(f"Bild nicht lesbar: {error}")
            return
        scene = EditorScene(blank_map(path.stem), 1)
        scene.doc.import_rgba(rgba)
        scene.doc.undo_stack.clear()
        scene._rebuild_view()
        self.next_scene = scene
