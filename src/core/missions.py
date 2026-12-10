"""Missions, tutorials and the campaign (Phase 9, ADR-0007).

A mission is declarative JSON: map, scheme overrides, teams, objectives, triggers (condition ->
actions) and, for tutorials, hint steps. `build_mission` turns it into a Match; the
`MissionRunner` watches the event bus and the world each tick and decides win or loss.
The player is always team 0.
"""

import copy
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.core.constants import WORLD_HEIGHT, WORLD_WIDTH, WORM_RADIUS
from src.core.crates import draw_content
from src.core.entities import CrateContent, MapObject, ObjectKind, Worm, WormState
from src.core.events import CrateCollected, Damage, Explosion, WeaponFired, WormDied, WormDrowned
from src.core.mapfile import MapData, Marker, load_map_folder, map_folders
from src.core.mapgen import generate_for_options
from src.core.match import Match, Phase, Team
from src.core.persistence import assets_dir, load_json
from src.core.rng import RngStreams
from src.core.scheme import GROUPS, GameScheme, _load_group, load_scheme_by_name
from src.core.terrain import Terrain
from src.core.weapons import all_weapons
from src.core.world import World

PLAYER = 0
MEDALS = ("", "bronze", "silber", "gold")
OBJECTIVE_TYPES = (
    "alle_besiegen",
    "wurm_ueberlebt",
    "kiste_einsammeln",
    "position_erreichen",
    "ueberleben_runden",
    "ziel_zerstoeren",
    "in_runden",
)
ACTION_TYPES = (
    "nachricht",
    "kamera",
    "kiste_spawnen",
    "wasser_steigen",
    "waffe_geben",
    "team_spawnen",
    "sieg",
    "niederlage",
)
TEAM_COLORS = [(244, 63, 94), (56, 189, 248), (250, 204, 21), (74, 222, 128)]


class MissionError(ValueError):
    pass


@dataclass
class Objective:
    id: str
    typ: str
    params: dict[str, Any]
    text: str
    optional: bool = False
    done: bool = False
    failed: bool = False


@dataclass
class Mission:
    id: str
    titel: str
    briefing: str
    art: str  # kampagne | boss | tutorial
    kapitel: int
    data: dict[str, Any]
    path: Path | None = None

    @property
    def objectives(self) -> list[dict[str, Any]]:
        return list(self.data.get("ziele", []))

    @property
    def max_rounds(self) -> int:
        return int(self.data.get("max_runden", 30))


def missions_dir() -> Path:
    return assets_dir() / "missions"


def load_mission(path: Path) -> Mission:
    try:
        data = load_json(path)
    except (OSError, ValueError, TypeError) as error:
        raise MissionError(f"Mission {path.name} ist unlesbar: {error}") from error
    validate(data, path.name)
    return Mission(
        id=str(data["id"]),
        titel=str(data["titel"]),
        briefing=str(data.get("briefing", "")),
        art=str(data.get("art", "kampagne")),
        kapitel=int(data.get("kapitel", 0)),
        data=data,
        path=path,
    )


def validate(data: dict[str, Any], name: str = "Mission") -> None:
    for key in ("id", "titel", "karte", "teams", "ziele"):
        if key not in data:
            raise MissionError(f"{name}: Feld '{key}' fehlt")
    for objective in data["ziele"]:
        if objective.get("typ") not in OBJECTIVE_TYPES:
            raise MissionError(f"{name}: unbekanntes Ziel '{objective.get('typ')}'")
    for trigger in data.get("trigger", []):
        for action in trigger.get("dann", []):
            if action.get("typ") not in ACTION_TYPES:
                raise MissionError(f"{name}: unbekannte Aktion '{action.get('typ')}'")
    if not data["teams"] or not data["teams"][0].get("spieler", False):
        raise MissionError(f"{name}: das erste Team muss das Spieler-Team sein")


def all_missions(kind: str | None = None) -> list[Mission]:
    """Bundled missions sorted by chapter and id; kind: tutorial | kampagne (incl. boss)."""
    found = []
    for path in sorted(missions_dir().glob("**/*.json")):
        mission = load_mission(path)
        is_tutorial = mission.art == "tutorial"
        if kind is None or (kind == "tutorial") == is_tutorial:
            found.append(mission)
    return sorted(found, key=lambda m: (m.kapitel, m.id))


def mission_by_id(mission_id: str) -> Mission:
    for mission in all_missions():
        if mission.id == mission_id:
            return mission
    raise MissionError(f"Mission '{mission_id}' gibt es nicht")


# ------------------------------------------------------------------ building
def _terrain(spec: dict[str, Any], seed: int, scheme: GameScheme) -> tuple[Terrain, MapData | None]:
    typ = spec.get("typ", "insel")
    if typ == "datei":
        folder = map_folders().get(str(spec["name"]))
        if folder is None:
            raise MissionError(f"Karte '{spec['name']}' fehlt")
        data = load_map_folder(folder)
        return data.terrain, data
    terrain = Terrain(WORLD_WIDTH, WORLD_HEIGHT)
    if typ == "flach":
        ground = int(spec.get("boden", 700))
        for x in range(WORLD_WIDTH):
            terrain.fill_column(x, ground)
        for x0, x1, top in spec.get("bloecke", []):
            for x in range(int(x0), int(x1)):
                terrain.fill_column(x, int(top))
        for x0, x1 in spec.get("luecken", []):
            for y in range(WORLD_HEIGHT):
                start = y * WORLD_WIDTH
                terrain.data[start + int(x0) : start + int(x1)] = bytes(int(x1) - int(x0))
        for x0, x1, y0, y1 in spec.get("decken", []):  # floating slabs (rope parcours)
            for y in range(int(y0), int(y1)):
                start = y * WORLD_WIDTH
                terrain.data[start + int(x0) : start + int(x1)] = b"\x01" * (int(x1) - int(x0))
        return terrain, None
    options = copy.copy(scheme.terrain)
    for key in ("islands", "caves", "platforms", "roughness", "style"):
        if key in spec:
            setattr(options, key, spec[key])
    return generate_for_options(
        WORLD_WIDTH, WORLD_HEIGHT, options, int(spec.get("seed", seed))
    ), None


def _ground(terrain: Terrain, x: float, lift: float = WORM_RADIUS + 1) -> float:
    top = terrain.surface_y(x, 0)
    if top is None:
        raise MissionError(f"Bei x={x} gibt es keinen Boden")
    return top - lift


def _spot(
    terrain: Terrain, x: float, water: float, lift: float = WORM_RADIUS + 1
) -> tuple[float, float]:
    """Nearest column to x with ground above the water (generated maps have gaps)."""
    for offset in range(0, 400, 4):
        for candidate in (x + offset, x - offset):
            top = terrain.surface_y(candidate, 0)
            if top is None or top - lift >= water - 30 or not 10 < candidate < terrain.width - 10:
                continue
            if not terrain.circle_collides(candidate, top - lift, lift - 1):
                return candidate, top - lift
    raise MissionError(f"Bei x={x} gibt es keinen Boden")


def _scheme(data: dict[str, Any]) -> GameScheme:
    scheme = load_scheme_by_name(str(data.get("schema_basis", "Standard"))).copy()
    for group, values in dict(data.get("schema", {})).items():
        if group in GROUPS:
            setattr(scheme, group, _load_group(GROUPS[group], values, getattr(scheme, group)))
    scheme.turn.handover_time = 0
    scheme.rules.party = False
    scheme.name = f"Mission {data['id']}"
    return scheme


def build_mission(mission: Mission, seed: int = 1, unlocked: list[str] | None = None) -> Match:
    """A ready match for the mission; `match.layout` carries the markers."""
    data = mission.data
    scheme = _scheme(data)
    terrain, file_data = _terrain(dict(data["karte"]), seed, scheme)
    karte = data["karte"]
    if "thema" in karte:
        scheme.terrain.theme = karte["thema"]
    if "wasser" in karte:
        scheme.terrain.water_level = int(karte["wasser"])
    rng = RngStreams(seed)
    world = World(terrain, scheme, rng.stream("objects"))
    layout = file_data or MapData(
        mission.titel, terrain, scheme.terrain.theme, scheme.terrain.water_level
    )
    for spec in data.get("marker", []):
        x = float(spec["x"])
        if "y" in spec:
            y = float(spec["y"])
        else:
            x, y = _spot(terrain, x, scheme.terrain.water_level, float(spec.get("hoehe", 10)))
        layout.markers.append(Marker(str(spec["id"]), x, y, float(spec.get("radius", 30))))
    teams: list[Team] = []
    for index, spec in enumerate(data["teams"]):
        worms = []
        for number, worm_spec in enumerate(spec.get("wuermer", [])):
            x = float(worm_spec["x"])
            if "y" in worm_spec:
                y = float(worm_spec["y"])
            else:
                x, y = _spot(terrain, x, scheme.terrain.water_level)
            name = str(worm_spec.get("name", f"{spec.get('name', 'Team')} {number + 1}"))
            hp = int(worm_spec.get("hp", scheme.worms.hp))
            facing = int(worm_spec.get("blick", 1 if x < WORLD_WIDTH / 2 else -1))
            worms.append(world.add_worm(Worm(name, index, hp=hp, facing=facing, x=x, y=y)))
        color = tuple(spec.get("farbe", TEAM_COLORS[index % len(TEAM_COLORS)]))
        team = Team(
            str(spec.get("name", f"Team {index + 1}")),
            color,  # type: ignore[arg-type]
            not spec.get("spieler", False),
            worms,
            difficulty=str(spec.get("ki", "mittel")),
            personality=str(spec.get("persoenlichkeit", "ausgewogen")),
        )
        teams.append(team)
    for spec in data.get("objekte", []):
        kind = ObjectKind(spec["art"])
        x = float(spec["x"])
        if "y" in spec:
            y = float(spec["y"])
        else:
            x, y = _spot(terrain, x, scheme.terrain.water_level, 9)
        obj = MapObject(kind, x=x, y=y, radius=8.0 if kind == ObjectKind.CRATE else 6.0)
        if kind == ObjectKind.CRATE:
            content = spec.get("inhalt")
            obj.content = _content(content, rng, scheme)
        if kind == ObjectKind.MINE and spec.get("blind"):
            obj.dud = True
        obj.asleep = True
        world.add_object(obj)
    match = Match(world, teams, rng, scheme)
    match.layout = layout
    for index, spec in enumerate(data["teams"]):
        team = match.teams[index]
        if "waffen" in spec:
            if spec.get("nur_waffen", True):
                team.ammo = {w.key: 0 for w in all_weapons()}
            for key, amount in spec["waffen"].items():
                team.ammo[key] = int(amount)
        if index == PLAYER and data.get("freischaltungen_nutzen"):
            for key in unlocked or []:
                if team.ammo.get(key, 0) >= 0:
                    team.ammo[key] = team.ammo.get(key, 0) + 1
        available = [w.key for w in all_weapons() if match.is_available(w, team)]
        if available:
            team.weapon_key = available[0]
    return match


def _content(spec: Any, rng: RngStreams, scheme: GameScheme) -> CrateContent:
    if spec in (None, "zufall"):
        return draw_content(rng.stream("crates"), scheme)
    if spec == "gesundheit":
        return CrateContent("gesundheit", amount=scheme.crates.health_amount)
    return CrateContent("waffe", weapon_key=str(spec))


# ------------------------------------------------------------------- runner
class MissionRunner:
    """Evaluates objectives, triggers and tutorial steps for a running mission match."""

    def __init__(self, mission: Mission, match: Match) -> None:
        self.mission = mission
        self.match = match
        data = mission.data
        self.objectives = [
            Objective(
                str(o.get("id", f"z{i}")),
                str(o["typ"]),
                dict(o),
                str(o.get("text", o["typ"])),
                bool(o.get("optional", False)),
            )
            for i, o in enumerate(data["ziele"])
        ]
        self.triggers = [dict(t, _fired=False) for t in data.get("trigger", [])]
        self.steps = [dict(s) for s in data.get("schritte", [])]
        self.step = 0
        self.state = "laeuft"  # laeuft | gewonnen | verloren
        self.reason = ""
        self.messages: list[str] = []
        self.camera: tuple[float, float] | None = None
        self.counters: dict[str, int] = {"schaden": 0, "kisten": 0, "schuesse": 0, "gegner_tot": 0}
        self.fired: list[str] = []
        self.jumps: set[str] = set()
        self.explosions: list[tuple[float, float]] = []
        self.rounds_used = 0
        self.medal = ""
        bus = match.world.bus
        bus.subscribe(Damage, self._on_damage)
        bus.subscribe(CrateCollected, self._on_crate)
        bus.subscribe(WeaponFired, self._on_fired)
        bus.subscribe(Explosion, lambda e: self.explosions.append((e.x, e.y)))
        bus.subscribe(WormDied, self._on_death)
        bus.subscribe(WormDrowned, self._on_death)
        self._check_triggers()

    # --------------------------------------------------------------- events
    def _on_damage(self, event: Damage) -> None:
        attacker = event.attacker
        if (
            attacker is not None
            and attacker.team_index == PLAYER
            and event.worm.team_index != PLAYER
        ):
            self.counters["schaden"] += event.amount

    def _on_crate(self, event: CrateCollected) -> None:
        if event.worm.team_index == PLAYER:
            self.counters["kisten"] += 1

    def _on_fired(self, event: WeaponFired) -> None:
        if event.worm.team_index == PLAYER:
            self.counters["schuesse"] += 1
            self.fired.append(event.weapon_key)

    def _on_death(self, event: Any) -> None:
        if event.worm.team_index != PLAYER:
            self.counters["gegner_tot"] += 1

    # ------------------------------------------------------------ helpers
    def marker(self, marker_id: str) -> Marker:
        layout = self.match.layout
        found = layout.marker(marker_id) if layout is not None else None
        if found is None:
            raise MissionError(f"Marker '{marker_id}' fehlt")
        return found

    def player_worms(self) -> list[Worm]:
        return [w for w in self.match.teams[PLAYER].worms if w.alive]

    def _in_marker(self, marker_id: str) -> bool:
        m = self.marker(marker_id)
        reach = m.radius + WORM_RADIUS
        return any(math.hypot(w.x - m.x, w.y - m.y) <= reach for w in self.player_worms())

    def condition(self, spec: dict[str, Any]) -> bool:
        """Shared by triggers and tutorial steps."""
        match = self.match
        typ = spec.get("typ", "immer")
        if typ == "immer":
            return True
        if typ == "runde":
            return match.round_number >= int(spec.get("ab", 1))
        if typ == "position":
            return self._in_marker(str(spec["marker"]))
        if typ == "sprung":
            return str(spec.get("art", "forward")) in self.jumps
        if typ == "waffe":
            team = match.teams[PLAYER]
            return team.weapon_key == spec["waffe"] and match.team_index == PLAYER
        if typ == "schuss":
            key = spec.get("waffe")
            return any(k == key for k in self.fired) if key else bool(self.fired)
        if typ == "schaden":
            return self.counters["schaden"] >= int(spec.get("mindestens", 1))
        if typ == "kiste":
            return self.counters["kisten"] >= int(spec.get("anzahl", 1))
        if typ == "gegner_tot":
            return self.counters["gegner_tot"] >= int(spec.get("anzahl", 1))
        if typ == "explosion_bei":
            m = self.marker(str(spec["marker"]))
            return any(math.hypot(x - m.x, y - m.y) <= m.radius + 20 for x, y in self.explosions)
        if typ == "objekt_weg":
            m = self.marker(str(spec["marker"]))
            return not any(
                o.alive and math.hypot(o.x - m.x, o.y - m.y) <= m.radius
                for o in match.world.objects
            )
        raise MissionError(f"Unbekannte Bedingung '{typ}'")

    # -------------------------------------------------------------- actions
    def act(self, action: dict[str, Any]) -> None:
        match = self.match
        world = match.world
        typ = action["typ"]
        if typ == "nachricht":
            self.messages.append(str(action["text"]))
        elif typ == "kamera":
            m = self.marker(str(action["marker"]))
            self.camera = (m.x, m.y)
        elif typ == "kiste_spawnen":
            m = self.marker(str(action["marker"]))
            crate = MapObject(ObjectKind.CRATE, x=m.x, y=max(0.0, m.y - 200), radius=8.0)
            crate.content = _content(action.get("inhalt"), match.rng, match.scheme)
            world.add_object(crate)
        elif typ == "wasser_steigen":
            world.water_level -= float(action.get("um", 30))
        elif typ == "waffe_geben":
            team = match.teams[int(action.get("team", PLAYER))]
            amount = int(action.get("anzahl", 1))
            current = team.ammo.get(action["waffe"], 0)
            if current >= 0:
                team.ammo[action["waffe"]] = current + amount if amount > 0 else -1
        elif typ == "team_spawnen":
            m = self.marker(str(action["marker"]))
            team = match.teams[int(action.get("team", 1))]
            for i in range(int(action.get("anzahl", 1))):
                x = m.x + (i - (int(action.get("anzahl", 1)) - 1) / 2) * 30
                y = _ground(world.terrain, x) if world.terrain.surface_y(x, 0) else m.y
                worm = Worm(
                    f"{team.name} +{len(team.worms) + 1}",
                    match.teams.index(team),
                    hp=int(action.get("hp", 60)),
                    x=x,
                    y=y,
                )
                team.worms.append(world.add_worm(worm))
        elif typ == "sieg":
            self._finish("gewonnen", str(action.get("text", "")))
        elif typ == "niederlage":
            self._finish("verloren", str(action.get("text", "")))

    def _check_triggers(self) -> None:
        """One-off triggers fire once; repeating ones ("einmal": false) once per round."""
        for trigger in self.triggers:
            if trigger["_fired"] and trigger.get("einmal", True):
                continue
            if trigger.get("_round") == self.match.round_number:
                continue
            if self.condition(dict(trigger.get("wenn", {"typ": "immer"}))):
                trigger["_fired"] = True
                trigger["_round"] = self.match.round_number
                for action in trigger.get("dann", []):
                    self.act(action)
                    if self.state != "laeuft":
                        return

    # ------------------------------------------------------------ objectives
    def _evaluate(self) -> None:
        match = self.match
        for o in self.objectives:
            if o.done and o.typ not in ("wurm_ueberlebt", "in_runden"):
                continue
            p = o.params
            typ = o.typ
            if typ == "alle_besiegen":
                o.done = not any(t.alive for t in match.teams[1:])
            elif typ == "wurm_ueberlebt":
                worm = next((w for w in match.world.worms if w.name == p["wurm"]), None)
                o.failed = worm is None or not worm.alive
                o.done = not o.failed
            elif typ == "kiste_einsammeln":
                o.done = self.counters["kisten"] >= int(p.get("anzahl", 1))
            elif typ == "position_erreichen":
                o.done = self._in_marker(str(p["marker"]))
            elif typ == "ueberleben_runden":
                o.done = match.round_number > int(p["runden"])
            elif typ == "ziel_zerstoeren":
                o.done = self.condition({"typ": "objekt_weg", "marker": p["marker"]})
            elif typ == "in_runden":
                o.failed = match.round_number > int(p["runden"])
                o.done = not o.failed

    def required(self) -> list[Objective]:
        return [o for o in self.objectives if not o.optional]

    def _finish(self, state: str, reason: str = "") -> None:
        if self.state != "laeuft":
            return
        match = self.match
        self.state, self.reason = state, reason
        self.rounds_used = match.round_number
        if state == "gewonnen":
            self._evaluate()
            optional = [o for o in self.objectives if o.optional]
            silver = all(o.done and not o.failed for o in optional)
            gold_rounds = int(self.mission.data.get("gold_runden", 0))
            gold = silver and (not gold_rounds or self.rounds_used <= gold_rounds)
            self.medal = "gold" if gold else "silber" if silver else "bronze"
            match.winner = match.teams[PLAYER]
        else:
            self.medal = ""
            others = [t for t in match.teams[1:] if t.alive]
            match.winner = others[0] if others else None
        match.phase = Phase.GAME_OVER

    def update(self) -> None:
        """Call after every simulation step."""
        if self.state != "laeuft":
            return
        match = self.match
        worm = match.active_worm
        if match.team_index == PLAYER and worm.alive:
            names = {
                WormState.JUMP: "forward",
                WormState.HIGH_JUMP: "high",
                WormState.BACKFLIP: "backflip",
            }
            if worm.state in names:
                self.jumps.add(names[worm.state])
        while self.step < len(self.steps) and self.condition(
            dict(self.steps[self.step].get("bis", {}))
        ):
            self.step += 1
        self._check_triggers()
        if self.state != "laeuft":
            return
        self._evaluate()
        if not match.teams[PLAYER].alive:
            self._finish("verloren", "Dein Team wurde besiegt.")
        elif any(o.failed for o in self.required()):
            failed = next(o for o in self.required() if o.failed)
            self._finish("verloren", f"Ziel verfehlt: {failed.text}")
        elif match.round_number > self.mission.max_rounds:
            self._finish("verloren", "Die Zeit ist abgelaufen.")
        elif self.step >= len(self.steps) and all(o.done for o in self.required()):
            self._finish("gewonnen")
        elif match.phase == Phase.GAME_OVER:  # the normal game end (all enemies gone)
            won = match.winner is match.teams[PLAYER]
            self._finish("gewonnen" if won else "verloren")

    @property
    def hint(self) -> str:
        """Current tutorial hint (empty when there are no steps left)."""
        if self.step < len(self.steps):
            return str(self.steps[self.step].get("text", ""))
        return ""


# --------------------------------------------------------------- campaign
def chapter_missions(chapter: int) -> list[Mission]:
    return [m for m in all_missions("kampagne") if m.kapitel == chapter]


def chapters() -> list[int]:
    return sorted({m.kapitel for m in all_missions("kampagne")})


def is_unlocked(mission: Mission, medals: dict[str, Any]) -> bool:
    """Missions open one after another; a chapter opens when the previous boss is beaten."""
    ordered = all_missions("kampagne")
    index = next(i for i, m in enumerate(ordered) if m.id == mission.id)
    return index == 0 or bool(medals.get(ordered[index - 1].id))


def better_medal(old: str, new: str) -> str:
    return max(old or "", new or "", key=lambda m: MEDALS.index(m) if m in MEDALS else 0)


def unlocks_for(medals: dict[str, Any]) -> dict[str, list[str]]:
    """Weapons, hats and gravestones earned by beaten bosses (their 'freischaltung')."""
    earned: dict[str, list[str]] = {"waffen": [], "huete": [], "grabsteine": []}
    for mission in all_missions("kampagne"):
        if medals.get(mission.id):
            for key, values in dict(mission.data.get("freischaltung", {})).items():
                earned.setdefault(key, []).extend(values)
    return earned
