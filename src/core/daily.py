"""Daily challenge (Phase 10.4): the same match for everybody on a given day.

The date decides seed, theme, wind and the special rule; the player's three worms face two
strong AI teams. The score rewards damage, a win and speed; the best score per day is kept.
"""

import datetime
import random
from dataclasses import dataclass

from src.core.match import Match, TeamConfig
from src.core.scheme import GameScheme, load_scheme_by_name

THEMES = ("erde", "eis", "mond", "lava", "suess")
TWISTS = {
    "normal": "Keine Besonderheit",
    "sturm": "Sturm: doppelter Wind",
    "minenfeld": "Minenfeld: zehn Minen",
    "kistenregen": "Kistenregen: jede Runde Kisten",
    "duenn": "Wenig Leben: alle Würmer mit 50 HP",
}
PLAYER_COLOR = (244, 63, 94)


@dataclass
class DailySetup:
    date: str
    seed: int
    theme: str
    twist: str
    scheme: GameScheme
    configs: list[TeamConfig]

    @property
    def description(self) -> str:
        return f"{self.date} · Thema {self.theme} · {TWISTS[self.twist]}"


def today() -> str:
    return datetime.datetime.now().astimezone().date().isoformat()  # the player's local day


def daily_setup(date: str | None = None) -> DailySetup:
    date = date or today()
    seed = int(date.replace("-", ""))
    rng = random.Random(seed)
    theme = rng.choice(THEMES)
    twist = rng.choice(list(TWISTS))
    scheme = load_scheme_by_name("Standard").copy()
    scheme.name = f"Tägliche Herausforderung {date}"
    scheme.terrain.theme = theme
    scheme.worms.count = 3
    scheme.turn.handover_time = 0
    scheme.rules.party = False
    if twist == "sturm":
        scheme.environment.wind_max = min(2.0, scheme.environment.wind_max * 2 or 1.0)
    elif twist == "minenfeld":
        scheme.objects.mines = 10
    elif twist == "kistenregen":
        scheme.crates.chance = 1.0
    elif twist == "duenn":
        scheme.worms.hp = 50
    configs = [
        TeamConfig("Du", PLAYER_COLOR, is_ai=False),
        TeamConfig("Tagesgegner", (56, 189, 248), is_ai=True, difficulty="schwer"),
        TeamConfig("Nachtgegner", (250, 204, 21), is_ai=True, difficulty="schwer"),
    ]
    return DailySetup(date, seed, theme, twist, scheme, configs)


def score(match: Match) -> int:
    """Damage dealt by the player + 300 for a win + 10 per round left under 30 (on a win)."""
    dealt = match.stats.team(0).damage_dealt
    won = match.winner is match.teams[0]
    bonus = 300 + 10 * max(0, 30 - match.round_number) if won else 0
    return int(dealt + bonus)


def record_score(progress: object, date: str, value: int) -> bool:
    """Keep the best score of the day in progress.daily; True if it is a new best."""
    daily = progress.daily  # type: ignore[attr-defined]
    best = int(daily.get(date, {}).get("best", -1)) if isinstance(daily.get(date), dict) else -1
    if value <= best:
        return False
    daily[date] = {"best": value}
    return True
