"""Player progress in progress.json: achievements, counters, team statistics (plan 5.3, 5.6).

Campaign and tutorial progress (Phase 9) live in the same file.
"""

import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.core.persistence import data_dir, load_json, migrate, save_json
from src.core.teams import save_team

if TYPE_CHECKING:
    from src.core.match import Match

PROGRESS_VERSION = 1
PROGRESS_KIND = "progress"

ACHIEVEMENTS = {
    "erster_sieg": ("Erster Sieg", "Gewinne eine Partie mit einem menschlichen Team."),
    "kettenreaktion": ("Kettenreaktion", "Löse eine Kette aus drei oder mehr Explosionen aus."),
    "fischfutter": ("Fischfutter", "Versenke insgesamt 10 gegnerische Würmer im Wasser."),
    "homerun": ("Homerun", "Schlage einen Wurm mit dem Baseballschläger ins Wasser."),
    "knapp": ("Auf den letzten Drücker", "Gewinne mit höchstens 10 Gesundheit im Team."),
    "ohne_verlust": ("Makellos", "Gewinne, ohne einen Wurm zu verlieren."),
    "sammler": ("Kistenjäger", "Sammle insgesamt 10 Kisten ein."),
    "hotseat": ("Couch-Duell", "Spiele eine Partie mit zwei menschlichen Teams zu Ende."),
    "sudden_death": ("Nervenstark", "Gewinne eine Partie im Sudden Death."),
    "eigentor": ("Eigentor", "Erledige einen Wurm aus dem eigenen Team."),
    "experte": ("Bezwinger", "Besiege ein KI-Team der Stufe Experte."),
    "veteran": ("Veteran", "Spiele 10 Partien zu Ende."),
}


@dataclass
class Progress:
    achievements: dict[str, str] = field(default_factory=dict)  # key -> date unlocked
    counters: dict[str, int] = field(default_factory=dict)
    campaign: dict[str, Any] = field(default_factory=dict)  # mission id -> medal (Phase 9)
    tutorials: dict[str, bool] = field(default_factory=dict)
    daily: dict[str, Any] = field(default_factory=dict)  # date -> best result (Phase 10)

    def count(self, key: str, amount: int = 1) -> int:
        self.counters[key] = self.counters.get(key, 0) + amount
        return self.counters[key]

    def unlock(self, key: str) -> bool:
        if key in self.achievements or key not in ACHIEVEMENTS:
            return False
        self.achievements[key] = datetime.datetime.now(tz=datetime.UTC).date().isoformat()
        return True

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": PROGRESS_VERSION,
            "kind": PROGRESS_KIND,
            "achievements": self.achievements,
            "counters": self.counters,
            "campaign": self.campaign,
            "tutorials": self.tutorials,
            "daily": self.daily,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Progress":
        data = migrate(PROGRESS_KIND, data, PROGRESS_VERSION)
        progress = cls()
        for name in ("achievements", "counters", "campaign", "tutorials", "daily"):
            value = data.get(name)
            if isinstance(value, dict):
                setattr(progress, name, dict(value))
        return progress


def progress_path() -> Path:
    return data_dir() / "progress.json"


def load_progress() -> Progress:
    path = progress_path()
    if path.is_file():
        try:
            return Progress.from_dict(load_json(path))
        except (OSError, ValueError, TypeError):
            pass
    return Progress()


def save_progress(progress: Progress) -> None:
    save_json(progress_path(), progress.to_dict())


def finish_match(match: "Match", progress: Progress | None = None, save: bool = True) -> list[str]:
    """After GAME_OVER: update team profiles and achievements. Returns new achievement keys."""
    progress = progress or load_progress()
    stats = match.stats
    winner = match.winner
    for index, team in enumerate(match.teams):
        profile = team.profile
        if profile is None:
            continue
        record = profile.stats
        record.games += 1
        record.wins += team is winner
        record.kills += stats.team(index).kills
        record.deaths += stats.team(index).deaths
        record.best_shot = max(record.best_shot, stats.best_turn.get(index, 0))
        for key, uses in stats.team_weapons.get(index, {}).items():
            record.weapons[key] = record.weapons.get(key, 0) + uses
        if save:
            save_team(profile)
    humans = [i for i, t in enumerate(match.teams) if not t.is_ai]
    new: list[str] = []
    if not humans:
        return new

    def check(key: str, condition: bool) -> None:
        if condition and progress.unlock(key):
            new.append(key)

    human_won = winner is not None and not winner.is_ai
    drowned = (
        sum(stats.teams.get(i, None).kills for i in humans if i in stats.teams) if False else 0
    )
    drowned = sum(s.drowned for s in stats.weapons.values())  # all drownings this match
    games = progress.count("spiele")
    total_drowned = progress.count("ertrunken", drowned)
    crates = progress.count("kisten", sum(stats.team(i).crates for i in humans))
    check("erster_sieg", human_won)
    check("kettenreaktion", stats.longest_chain >= 3)
    check("fischfutter", total_drowned >= 10)
    check(
        "homerun",
        stats.weapons.get("baseball") is not None and stats.weapons["baseball"].drowned > 0,
    )
    if human_won and winner is not None:
        check("knapp", 0 < winner.total_hp <= 10)
        check("ohne_verlust", all(w.alive for w in winner.worms))
        check("sudden_death", match.sudden_death)
        check(
            "experte",
            any(t.is_ai and t.difficulty == "experte" for t in match.teams if t is not winner),
        )
    check("sammler", crates >= 10)
    check("hotseat", len(humans) >= 2)
    check("eigentor", stats.own_kills > 0)
    check("veteran", games >= 10)
    if save:
        save_progress(progress)
    return new
