"""Persistent team profiles (plan 5.1, B.2) and the per-match handicap (plan 5.9)."""

import random
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from src.core.constants import DEFAULT_WORM_NAMES
from src.core.persistence import assets_dir, load_json, migrate, save_json, user_dir

TEAM_VERSION = 1
MAX_FAVORITES = 6  # slots of the quick bar
TEAM_KIND = "team"
MAX_WORMS = 8

# Earned in the campaign (boss rewards, Phase 9.4): hidden in the team editor until unlocked.
CAMPAIGN_HATS = ("wikinger", "zauberer", "astronaut", "feuerwehr")
CAMPAIGN_GRAVESTONES = ("schneemann", "eiskristall", "ufo", "vulkan")


def unlocked_choices(
    options: dict[str, str], locked: tuple[str, ...], earned: list[str]
) -> dict[str, str]:
    return {k: v for k, v in options.items() if k not in locked or k in earned}


DIFFICULTIES = {
    "anfaenger": "Anfänger",
    "leicht": "Leicht",
    "mittel": "Mittel",
    "schwer": "Schwer",
    "experte": "Experte",
}
PERSONALITIES = {
    "ausgewogen": "Ausgewogen",
    "pyromane": "Pyromane",
    "feigling": "Feigling",
    "raecher": "Rächer",
    "draufgaenger": "Draufgänger",
    "sammler": "Sammler",
}
HATS = {
    "": "kein Hut",
    "zylinder": "Zylinder",
    "krone": "Krone",
    "muetze": "Pudelmütze",
    "helm": "Helm",
    "party": "Partyhut",
    "cowboy": "Cowboyhut",
    "pirat": "Piratenhut",
    "wikinger": "Wikingerhelm",
    "zauberer": "Zauberhut",
    "astronaut": "Raumhelm",
    "feuerwehr": "Feuerwehrhelm",
}
GRAVESTONES = {
    "kreuz": "Kreuz",
    "stein": "Grabstein",
    "obelisk": "Obelisk",
    "herz": "Herz",
    "pilz": "Pilz",
    "rakete": "Rakete",
    "blume": "Blume",
    "urne": "Urne",
    "schneemann": "Schneemann",
    "eiskristall": "Eiskristall",
    "ufo": "Ufo",
    "vulkan": "Vulkan",
}
FLAGS = {
    "einfarbig": "Einfarbig",
    "streifen": "Streifen",
    "kreuz": "Kreuz",
    "stern": "Stern",
    "punkte": "Punkte",
    "diagonal": "Diagonal",
}
VOICES = {"normal": "Normal", "frech": "Frech", "vornehm": "Vornehm", "pirat": "Pirat"}
DANCES = {"huepfen": "Hüpfen", "salto": "Salto", "drehen": "Drehen"}
PALETTE = [
    (244, 63, 94),
    (56, 189, 248),
    (250, 204, 21),
    (74, 222, 128),
    (192, 132, 252),
    (251, 146, 60),
    (45, 212, 191),
    (236, 72, 153),
    (148, 163, 184),
    (163, 230, 53),
]


@dataclass
class WormProfile:
    name: str
    hat: str = ""


@dataclass
class TeamRecord:
    games: int = 0
    wins: int = 0
    kills: int = 0
    deaths: int = 0
    best_shot: int = 0  # most damage dealt in one turn
    weapons: dict[str, int] = field(default_factory=dict)  # uses per weapon

    @property
    def favorite(self) -> str:
        return max(self.weapons, key=lambda k: self.weapons[k]) if self.weapons else ""


@dataclass
class TeamProfile:
    name: str
    color: tuple[int, int, int] = (244, 63, 94)
    controller: str = "mensch"  # "mensch" | "ki"
    difficulty: str = "mittel"
    personality: str = "ausgewogen"
    worms: list[WormProfile] = field(default_factory=list)
    gravestone: str = "kreuz"
    flag: str = "einfarbig"
    superweapon: str = ""
    voice: str = "normal"
    victory_dance: str = "huepfen"
    stats: TeamRecord = field(default_factory=TeamRecord)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    favorites: list[str] = field(default_factory=list)  # pinned weapons (plan 3, 17.5)

    @property
    def is_ai(self) -> bool:
        return self.controller == "ki"

    def worm_names(self, count: int, rng: random.Random | None = None) -> list[str]:
        """Names for `count` worms: the profile's names first, then random ones."""
        names = [w.name for w in self.worms if w.name][:count]
        pool = [n for n in DEFAULT_WORM_NAMES if n not in names]
        (rng or random.Random(self.id)).shuffle(pool)
        while len(names) < count:
            names.append(pool.pop() if pool else f"Wurm {len(names) + 1}")
        return names

    def hat(self, index: int) -> str:
        return self.worms[index].hat if index < len(self.worms) else ""

    # ----------------------------------------------------------------- files
    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["color"] = list(self.color)
        return {"version": TEAM_VERSION, "kind": TEAM_KIND, **data}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TeamProfile":
        data = migrate(TEAM_KIND, data, TEAM_VERSION)
        profile = cls(name=str(data.get("name", "Team")))
        color = data.get("color")
        if isinstance(color, list) and len(color) == 3:
            profile.color = (int(color[0]), int(color[1]), int(color[2]))
        choices = {
            "controller": ("mensch", "ki"),
            "difficulty": DIFFICULTIES,
            "personality": PERSONALITIES,
            "gravestone": GRAVESTONES,
            "flag": FLAGS,
            "voice": VOICES,
            "victory_dance": DANCES,
        }
        for key, allowed in choices.items():
            if data.get(key) in allowed:
                setattr(profile, key, data[key])
        profile.superweapon = str(data.get("superweapon", ""))
        favorites = data.get("favorites", [])  # missing in older files: none pinned
        if isinstance(favorites, list):
            profile.favorites = [str(key) for key in favorites][:MAX_FAVORITES]
        profile.id = str(data.get("id", profile.id))
        for worm in list(data.get("worms", []))[:MAX_WORMS]:
            if isinstance(worm, dict):
                hat = worm.get("hat") or ""
                profile.worms.append(
                    WormProfile(str(worm.get("name", ""))[:16], hat if hat in HATS else "")
                )
        stats = data.get("stats", {})
        if isinstance(stats, dict):
            record = TeamRecord()
            for key in ("games", "wins", "kills", "deaths", "best_shot"):
                setattr(record, key, int(stats.get(key, 0)))
            weapons = stats.get("weapons", {})
            if isinstance(weapons, dict):
                record.weapons = {str(k): int(v) for k, v in weapons.items()}
            profile.stats = record
        return profile


@dataclass
class Handicap:
    """Per-match advantage or disadvantage of one team (plan 5.9)."""

    hp_percent: int = 100  # 50..200
    time_percent: int = 100  # 50..150
    extra_weapons: dict[str, int] = field(default_factory=dict)  # bonus ammo at the start

    @property
    def active(self) -> bool:
        return self.hp_percent != 100 or self.time_percent != 100 or bool(self.extra_weapons)


# ------------------------------------------------------------------------- storage
def bundled_teams_dir() -> Path:
    return assets_dir() / "teams"


def team_path(profile: TeamProfile) -> Path:
    return user_dir("teams") / f"{profile.id}.json"


def save_team(profile: TeamProfile) -> Path:
    path = team_path(profile)
    save_json(path, profile.to_dict())
    return path


def delete_team(profile: TeamProfile) -> bool:
    path = team_path(profile)
    if path.is_file():
        path.unlink()
        return True
    return False


def list_teams() -> list[TeamProfile]:
    """User teams (by id) override bundled ones; sorted by name."""
    found: dict[str, TeamProfile] = {}
    for directory in (bundled_teams_dir(), user_dir("teams")):
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.json")):
            try:
                profile = TeamProfile.from_dict(load_json(path))
            except (OSError, ValueError, TypeError, KeyError):
                continue
            found[profile.id] = profile
    return sorted(found.values(), key=lambda p: p.name.lower())


def random_team_name(rng: random.Random) -> str:
    first = ["Die wilden", "Die tapferen", "Die frechen", "Die schnellen", "Die schlauen"]
    second = ["Regenwürmer", "Maulwürfe", "Bohrköpfe", "Schleimer", "Gräber", "Kriecher"]
    return f"{rng.choice(first)} {rng.choice(second)}"
