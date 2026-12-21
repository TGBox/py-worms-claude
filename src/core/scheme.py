"""Game scheme: every option a player can tune for a battle, stored as versioned JSON.

Fields carry metadata (label, range, choices) so that the scheme editor can be generated from
the dataclasses. Unknown keys in files are ignored and missing keys fall back to defaults, which
keeps old and newer files loadable.
"""

import copy
import dataclasses
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.core.persistence import assets_dir, load_json, migrate, save_json, user_dir

SCHEME_VERSION = 1
SCHEME_KIND = "scheme"


def option(default: Any, label: str, **meta: Any) -> Any:
    """Dataclass field with editor metadata (label, min, max, step, choices, multi)."""
    if isinstance(default, list):
        return field(default_factory=lambda: list(default), metadata={"label": label, **meta})
    return field(default=default, metadata={"label": label, **meta})


@dataclass
class TurnOptions:
    turn_time: float = option(45.0, "Zugzeit (s)", min=5, max=180, step=5)
    retreat_time: float = option(3.0, "Rückzugszeit (s)", min=0, max=10, step=0.5)
    handover_time: float = option(
        5.0, "Übergabe-Bildschirm (s, 0 = aus)", min=0, max=15, step=1
    )  # only between two human teams (hotseat)
    worm_select: str = option(
        "reihum", "Wurmauswahl", choices={"reihum": "Reihum", "frei": "Frei wählen (C)"}
    )


@dataclass
class WormOptions:
    count: int = option(3, "Würmer pro Team", min=1, max=8, step=1)
    hp: int = option(100, "Gesundheit", min=1, max=400, step=10)
    fall_damage: bool = option(True, "Fallschaden")
    fall_damage_factor: float = option(1.0, "Fallschaden-Faktor", min=0.0, max=3.0, step=0.25)
    collision: str = option(
        "ueberkriechen",
        "Wurm-Kollision",
        choices={"aus": "Aus", "blockieren": "Blockieren", "ueberkriechen": "Überkriechen"},
    )
    jump_strength: float = option(1.0, "Sprungkraft", min=0.5, max=2.0, step=0.1)


@dataclass
class TerrainOptions:
    water_level: int = option(930, "Wasserspiegel (px)", min=600, max=990, step=10)
    theme: str = option(
        "erde",
        "Thema",
        choices={
            "erde": "Erde",
            "eis": "Eis (rutschig)",
            "mond": "Mond (wenig Schwerkraft)",
            "lava": "Lava",
            "suess": "Süßigkeiten",
        },
    )
    indestructible: bool = option(False, "Unzerstörbares Terrain")
    style: str = option("insel", "Kartenstil", choices={"insel": "Insel", "festung": "Festung"})
    islands: int = option(1, "Inseln", min=1, max=4, step=1)
    caves: int = option(-1, "Höhlen (-1 = Zufall)", min=-1, max=12, step=1)
    platforms: int = option(-1, "Schwebende Plattformen (-1 = Zufall)", min=-1, max=10, step=1)
    roughness: float = option(1.0, "Rauheit", min=0.25, max=2.5, step=0.25)
    collapse: str = option(  # plan 2, phase 13: loose chunks fall down
        "aus", "Erdrutsch", choices={"aus": "Aus", "klein": "Klein", "voll": "Voll"}
    )


@dataclass
class EnvironmentOptions:
    wind_max: float = option(1.0, "Maximaler Wind", min=0.0, max=2.0, step=0.1)
    gravity: float = option(1.0, "Schwerkraft", min=0.25, max=2.0, step=0.05)
    water_rise: int = option(0, "Wasseranstieg pro Runde (px)", min=0, max=80, step=5)
    lightning: int = option(0, "Blitze pro Runde", min=0, max=5, step=1)
    meteors: int = option(0, "Meteore pro Runde", min=0, max=10, step=1)
    gusts: bool = option(False, "Windböen während des Zugs")


@dataclass
class SuddenDeathOptions:
    enabled: bool = option(True, "Sudden Death")
    after_minutes: float = option(15.0, "Nach Spielminuten", min=0.0, max=60.0, step=1.0)
    mode: str = option(
        "wasser",
        "Modus",
        choices={
            "wasser": "Wasser steigt",
            "hp1": "Alle auf 1 HP",
            "beides": "Beides",
            "unentschieden": "Unentschieden",
        },
    )
    water_rise: int = option(30, "Wasseranstieg pro Zug (px)", min=5, max=100, step=5)


PARTY_RULES = {
    "nahkampf": "Nur Nahkampf",
    "doppelwind": "Doppelter Wind",
    "kistenregen": "Kistenregen",
    "mond": "Mondschwerkraft",
    "halbezeit": "Halbe Zugzeit",
    "unbegrenzt": "Alle Waffen unbegrenzt",
    "glatteis": "Glatteis",
    "minenfeld": "Minenfeld",
    "broeselboden": "Bröselboden",  # plan 2, 13.6: loose chunks fall for one round
}


@dataclass
class RuleOptions:
    build_rounds: int = option(0, "Bauphase (Runden nur Werkzeuge)", min=0, max=5, step=1)
    party: bool = option(False, "Party-Regeln")
    party_every: int = option(1, "Neue Party-Regel alle N Runden", min=1, max=5, step=1)
    party_rules: list = option(  # type: ignore[type-arg]  # noqa: RUF009
        list(PARTY_RULES), "Erlaubte Party-Regeln", multi=PARTY_RULES
    )
    super_weapons: str = option(
        "normal",
        "Superwaffen",
        choices={"normal": "Normal", "kisten": "Nur aus Kisten", "aus": "Aus"},
    )
    favorite_super: bool = option(False, "Lieblings-Superwaffe der Teams (1x)")
    mode: str = option(
        "normal",
        "Spielmodus",
        choices={
            "normal": "Normal",
            "koenig": "König des Hügels",
            "kopfgeld": "Kopfgeld",
            "schatz": "Schatzsuche",
        },
    )
    mode_points: int = option(5, "Punkte zum Sieg (Modus)", min=1, max=20, step=1)


@dataclass
class WeaponOptions:
    ammo: int = option(-1, "Munition (-1 = unbegrenzt)", min=-1, max=9, step=1)
    delay: int = option(0, "Verfügbar ab Runde", min=0, max=20, step=1)
    power: float = option(1.0, "Stärke", min=0.25, max=3.0, step=0.25)
    crate_weight: int = option(1, "Kisten-Gewicht", min=0, max=20, step=1)


@dataclass
class ObjectOptions:
    mines: int = option(4, "Minen beim Start", min=0, max=30, step=1)
    mine_fuse: float = option(2.0, "Minen-Zünder (s)", min=0.0, max=5.0, step=0.5)
    mine_dud_chance: float = option(0.1, "Blindgänger-Chance", min=0.0, max=1.0, step=0.05)
    barrels: int = option(3, "Ölfässer beim Start", min=0, max=30, step=1)


@dataclass
class CrateOptions:
    chance: float = option(0.35, "Kisten-Chance pro Zug", min=0.0, max=1.0, step=0.05)
    max_on_map: int = option(4, "Kisten gleichzeitig", min=0, max=12, step=1)
    weight_weapon: int = option(55, "Gewicht Waffenkiste", min=0, max=100, step=5)
    weight_health: int = option(30, "Gewicht Gesundheitskiste", min=0, max=100, step=5)
    weight_tool: int = option(15, "Gewicht Werkzeugkiste", min=0, max=100, step=5)
    health_amount: int = option(25, "Gesundheit pro Kiste", min=5, max=100, step=5)
    trap_chance: float = option(0.05, "Fallen-Chance", min=0.0, max=1.0, step=0.05)


GROUPS: dict[str, type] = {
    "turn": TurnOptions,
    "worms": WormOptions,
    "terrain": TerrainOptions,
    "environment": EnvironmentOptions,
    "objects": ObjectOptions,
    "crates": CrateOptions,
    "sudden_death": SuddenDeathOptions,
    "rules": RuleOptions,
}


@dataclass
class GameScheme:
    name: str = "Standard"
    turn: TurnOptions = field(default_factory=TurnOptions)
    worms: WormOptions = field(default_factory=WormOptions)
    terrain: TerrainOptions = field(default_factory=TerrainOptions)
    environment: EnvironmentOptions = field(default_factory=EnvironmentOptions)
    objects: ObjectOptions = field(default_factory=ObjectOptions)
    crates: CrateOptions = field(default_factory=CrateOptions)
    sudden_death: SuddenDeathOptions = field(default_factory=SuddenDeathOptions)
    rules: RuleOptions = field(default_factory=RuleOptions)
    weapons: dict[str, WeaponOptions] = field(default_factory=dict)

    def weapon(self, key: str) -> WeaponOptions:
        """Options for one weapon; falls back to the weapon's catalog defaults."""
        if key not in self.weapons:
            from src.core.weapons import get_weapon

            definition = get_weapon(key)
            self.weapons[key] = WeaponOptions(
                ammo=definition.default_ammo,
                delay=definition.default_delay,
                crate_weight=definition.crate_weight,
            )
        return self.weapons[key]

    def copy(self) -> "GameScheme":
        return copy.deepcopy(self)

    # -------------------------------------------------------------- serialization
    def to_dict(self) -> dict[str, Any]:
        from src.core.weapons import all_weapons

        data: dict[str, Any] = {"version": SCHEME_VERSION, "name": self.name}
        for group in GROUPS:
            data[group] = dataclasses.asdict(getattr(self, group))
        data["weapons"] = {w.key: dataclasses.asdict(self.weapon(w.key)) for w in all_weapons()}
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GameScheme":
        data = migrate(SCHEME_KIND, data, SCHEME_VERSION)
        scheme = cls(name=str(data.get("name", "Unbenannt")))
        for group, group_type in GROUPS.items():
            setattr(scheme, group, _load_group(group_type, data.get(group, {})))
        for key, values in dict(data.get("weapons", {})).items():
            base = None
            try:
                base = GameScheme().weapon(key)  # catalog defaults for missing fields
            except KeyError:
                pass  # weapon not registered (e.g. from a mod): plain defaults
            scheme.weapons[key] = _load_group(WeaponOptions, values, base)
        return scheme


def _load_group(group_type: type, values: Any, base: Any = None) -> Any:
    """Build a group dataclass, coercing known fields and ignoring unknown ones."""
    instance = copy.copy(base) if base is not None else group_type()
    if not isinstance(values, dict):
        return instance
    for f in dataclasses.fields(group_type):
        if f.name in values:
            default = getattr(instance, f.name)
            try:
                value = type(default)(values[f.name])
            except (TypeError, ValueError):
                continue
            choices = f.metadata.get("choices")
            multi = f.metadata.get("multi")
            if multi is not None:
                value = [v for v in value if v in multi]
            if choices is None or value in choices:
                setattr(instance, f.name, value)
    return instance


# ------------------------------------------------------------------- files
def bundled_schemes_dir() -> Path:
    return assets_dir() / "schemes"


def list_schemes() -> dict[str, Path]:
    """Scheme name -> file. User schemes override bundled ones with the same name."""
    found: dict[str, Path] = {}
    for directory in (bundled_schemes_dir(), user_dir("schemes")):
        if directory.is_dir():
            for path in sorted(directory.glob("*.json")):
                try:
                    name = str(load_json(path).get("name", path.stem))
                except (OSError, ValueError, TypeError):
                    continue
                found[name] = path
    if "Standard" not in found:
        found = {"Standard": Path(), **found}
    return dict(sorted(found.items(), key=lambda item: (item[0] != "Standard", item[0])))


def load_scheme(path: Path) -> GameScheme:
    return GameScheme.from_dict(load_json(path))


def load_scheme_by_name(name: str) -> GameScheme:
    path = list_schemes().get(name)
    if path is None or path == Path():
        return GameScheme()
    return load_scheme(path)


def save_scheme(scheme: GameScheme, path: Path | None = None) -> Path:
    target = path or user_dir("schemes") / f"{_slug(scheme.name)}.json"
    save_json(target, scheme.to_dict())
    return target


def _slug(name: str) -> str:
    cleaned = "".join(c.lower() if c.isalnum() else "-" for c in name).strip("-")
    return cleaned or "schema"
