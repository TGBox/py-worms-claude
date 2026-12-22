"""Mod folders: weapons as data (plan 2, phase 14, B.5 and ADR-0014).

A mod is a folder `<user data>/mods/<mod-id>/` (or `assets/mods/<mod-id>/` for bundled
examples) with a `mod.json`. Mods only combine existing behaviors with checked parameters; no
code is ever loaded. Weapons get the internal key `mod.<mod-id>.<key>`, so they can never
replace built-in weapons. The fingerprint of the active mods travels with replays, turn files
and LAN games: a match only runs with exactly the same mods.
"""

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.core.persistence import assets_dir, data_dir, load_json, save_json, user_dir
from src.core.weapons import (
    AIHint,
    AIKind,
    AimMode,
    Category,
    WeaponDef,
    get_weapon,
    register_weapon,
    unregister_weapon,
)
from src.core.weapons.params import behaviors_for_mods, check_params

MOD_FORMAT = 1
MOD_FILE = "mod.json"
SETTINGS_KIND = "mods"
PREFIX = "mod."
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
KEY_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
MAX_DESCRIPTION = 160  # characters of the optional one-line description (plan 3, 17.3)
MAX_AMMO = 9
MAX_DELAY = 20
MAX_CRATE_WEIGHT = 20
CATEGORIES = {**{c.value.lower(): c for c in Category}, **{c.name.lower(): c for c in Category}}
AIMS = {a.value: a for a in AimMode}
AI_KINDS = {k.value: k for k in AIKind}


class ModError(Exception):
    """A match or file needs mods that are not active (German message for the player)."""


@dataclass
class Mod:
    id: str
    name: str
    version: str
    path: Path  # the mod folder
    raw: dict[str, Any]  # the mod.json content (for the fingerprint)
    author: str = ""
    bundled: bool = False
    weapons: list[WeaponDef] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)  # German messages, one per problem

    @property
    def label(self) -> str:
        return f"{self.name} {self.version}"


_ACTIVE: list[Mod] = []


# ------------------------------------------------------------------- discovery
def mod_dirs() -> list[Path]:
    return [assets_dir() / "mods", user_dir("mods")]


def user_mods_dir() -> Path:
    return user_dir("mods")


def discover() -> list[Mod]:
    """All mods found in the bundled and the user folder (user mods win on equal ids)."""
    found: dict[str, Mod] = {}
    for directory in mod_dirs():
        if not directory.is_dir():
            continue
        bundled = directory == assets_dir() / "mods"
        for folder in sorted(p for p in directory.iterdir() if (p / MOD_FILE).is_file()):
            mod = load_mod(folder, bundled)
            found[mod.id] = mod
    return sorted(found.values(), key=lambda m: m.id)


def load_mod(folder: Path, bundled: bool = False) -> Mod:
    """Read and check one mod folder; problems end up in `mod.errors`, never as exceptions."""
    try:
        data = json.loads((folder / MOD_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return Mod(folder.name, folder.name, "?", folder, {}, errors=[f"mod.json: {error}"])
    return parse_mod(data, folder, bundled)


def parse_mod(data: Any, folder: Path, bundled: bool = False) -> Mod:
    if not isinstance(data, dict):
        return Mod(folder.name, folder.name, "?", folder, {}, errors=["mod.json: kein Objekt"])
    mod_id = str(data.get("id", folder.name))
    mod = Mod(
        mod_id,
        str(data.get("name", mod_id)),
        str(data.get("version", "0.0.0")),
        folder,
        data,
        author=str(data.get("author", "")),
        bundled=bundled,
    )
    if data.get("format") != MOD_FORMAT:
        mod.errors.append(f"unbekanntes Format {data.get('format')!r} (erwartet {MOD_FORMAT})")
        return mod
    if not ID_PATTERN.match(mod_id):
        mod.errors.append(f"ungültige Mod-ID „{mod_id}“ (nur a-z, 0-9 und -)")
        return mod
    weapons = data.get("weapons", [])
    if not isinstance(weapons, list):
        mod.errors.append("„weapons“ muss eine Liste sein")
        return mod
    seen: set[str] = set()
    for index, raw in enumerate(weapons):
        weapon, errors = parse_weapon(mod_id, raw, folder)
        label = raw.get("name", f"Waffe {index + 1}") if isinstance(raw, dict) else index + 1
        mod.errors += [f"{label}: {error}" for error in errors]
        if weapon is not None and weapon.key in seen:
            mod.errors.append(f"{label}: Schlüssel doppelt")
        elif weapon is not None:
            seen.add(weapon.key)
            mod.weapons.append(weapon)
    return mod


def parse_weapon(mod_id: str, raw: Any, folder: Path) -> tuple[WeaponDef | None, list[str]]:
    """One weapon entry -> WeaponDef, or None with the reasons (German)."""
    if not isinstance(raw, dict):
        return None, ["Eintrag muss ein Objekt sein"]
    errors: list[str] = []
    key = str(raw.get("key", ""))
    if not KEY_PATTERN.match(key):
        errors.append(f"ungültiger Schlüssel „{key}“ (nur a-z, 0-9, _ und -)")
    name = str(raw.get("name", "")).strip()
    if not name:
        errors.append("Name fehlt")
    category = CATEGORIES.get(str(raw.get("category", "verrückt")).lower())
    if category is None:
        errors.append(f"unbekannte Kategorie „{raw.get('category')}“")
    aim = AIMS.get(str(raw.get("aim", "charged")))
    if aim is None:
        errors.append(f"unbekannte Zielart „{raw.get('aim')}“ ({', '.join(AIMS)})")
    behavior = str(raw.get("behavior", ""))
    if behavior not in behaviors_for_mods():
        errors.append(f"unbekanntes Verhalten „{behavior}“")
        params: dict[str, Any] = {}
    else:
        params = raw.get("params", {})
        errors += check_params(behavior, params)
    hint, hint_errors = _parse_hint(raw.get("ai"))
    errors += hint_errors
    numbers = {}
    for field_name, low, high, default in (
        ("ammo", -1, MAX_AMMO, 1),
        ("delay", 0, MAX_DELAY, 0),
        ("crate_weight", 0, MAX_CRATE_WEIGHT, 1),
    ):
        value = raw.get(field_name, default)
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            errors.append(f"„{field_name}“ muss eine Ganzzahl von {low} bis {high} sein")
        numbers[field_name] = value
    shots = raw.get("shots", 1)
    if isinstance(shots, bool) or not isinstance(shots, int) or not 1 <= shots <= 5:
        errors.append("„shots“ muss eine Ganzzahl von 1 bis 5 sein")
    description = raw.get("description", "")
    if not isinstance(description, str) or len(description) > MAX_DESCRIPTION:
        errors.append(f"„description“ muss ein Text mit höchstens {MAX_DESCRIPTION} Zeichen sein")
    if errors:
        return None, errors
    icon = ""
    icon_name = str(raw.get("icon", ""))
    if icon_name:
        path = (folder / icon_name).resolve()
        if path.suffix.lower() == ".png" and path.is_file() and folder.resolve() in path.parents:
            icon = str(path)
    return (
        WeaponDef(
            key=f"{PREFIX}{mod_id}.{key}",
            name=name,
            category=category,  # type: ignore[arg-type]
            aim=aim,  # type: ignore[arg-type]
            behavior=behavior,
            params=dict(params),
            shots_per_turn=shots,
            ends_turn=bool(raw.get("ends_turn", True)),
            ai=hint,
            icon=icon,
            default_ammo=numbers["ammo"],
            default_delay=numbers["delay"],
            crate_weight=numbers["crate_weight"],
            description=str(description).strip(),
        ),
        [],
    )


def _parse_hint(raw: Any) -> tuple[AIHint | None, list[str]]:
    if raw is None:
        return None, []
    if not isinstance(raw, dict):
        return None, ["„ai“ muss ein Objekt sein"]
    kind = AI_KINDS.get(str(raw.get("kind", "")))
    if kind is None or kind == AIKind.SPECIAL:  # special scorers belong to built-in weapons
        allowed = ", ".join(k for k in AI_KINDS if k != AIKind.SPECIAL.value)
        return None, [f"„ai.kind“ muss einer dieser Werte sein: {allowed}"]
    return AIHint(kind, reserve=bool(raw.get("reserve", False))), []


# ------------------------------------------------------------------ activation
def active_mods() -> list[Mod]:
    return list(_ACTIVE)


def activate(ids: list[str], available: list[Mod] | None = None) -> list[Mod]:
    """Register the weapons of the given mods (replacing earlier active mods)."""
    deactivate()
    mods = {m.id: m for m in (available if available is not None else discover())}
    for mod_id in sorted(set(ids)):
        mod = mods.get(mod_id)
        if mod is None:
            continue
        for weapon in mod.weapons:
            register_weapon(weapon, replace=True)
        _ACTIVE.append(mod)
    return active_mods()


def deactivate() -> None:
    for mod in _ACTIVE:
        for weapon in mod.weapons:
            unregister_weapon(weapon.key)
    _ACTIVE.clear()


def fingerprint(mods: list[Mod] | None = None) -> str:
    """SHA-256 over the normalised mod.json of the active mods ("" without mods)."""
    chosen = sorted(mods if mods is not None else _ACTIVE, key=lambda m: m.id)
    if not chosen:
        return ""
    text = json.dumps([m.raw for m in chosen], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def summary(mods: list[Mod] | None = None) -> list[dict[str, str]]:
    """Id, name and version of the active mods (stored next to the fingerprint)."""
    chosen = sorted(mods if mods is not None else _ACTIVE, key=lambda m: m.id)
    return [{"id": m.id, "name": m.name, "version": m.version} for m in chosen]


def require(expected_hash: str, expected: list[dict[str, str]]) -> None:
    """Raise ModError (German) unless the active mods match a file's or partner's mods."""
    if expected_hash == fingerprint():
        return
    if not expected:
        names = ", ".join(m.label for m in _ACTIVE)
        raise ModError(f"Diese Partie läuft ohne Mods. Bitte deaktiviere: {names}")
    wanted = ", ".join(f"„{m.get('name', m.get('id'))}“ {m.get('version', '')}" for m in expected)
    raise ModError(f"Diese Partie braucht die Mods {wanted} (genau diese Versionen).")


def missing_weapons(scheme_weapons: dict[str, Any]) -> list[str]:
    """Mod weapon keys of a scheme whose mod is not active (they are skipped in the match)."""
    missing = []
    for key in scheme_weapons:
        if not key.startswith(PREFIX):
            continue
        try:
            get_weapon(key)
        except KeyError:
            missing.append(key)
    return missing


# -------------------------------------------------------------------- settings
def settings_path() -> Path:
    return data_dir() / "mods.json"


def load_active_ids() -> list[str]:
    path = settings_path()
    if not path.is_file():
        return []
    try:
        data = load_json(path)
    except (OSError, ValueError, TypeError):
        return []
    return [str(i) for i in data.get("active", []) if isinstance(i, str)]


def save_active_ids(ids: list[str]) -> None:
    save_json(settings_path(), {"version": 1, "kind": SETTINGS_KIND, "active": sorted(set(ids))})


def activate_saved() -> list[Mod]:
    """At start-up: activate the mods chosen in the workshop."""
    return activate(load_active_ids())
