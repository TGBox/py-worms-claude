"""Daily challenge scene (Phase 10.4): briefing with the best score and the match itself."""

import copy

from src.core.daily import daily_setup, record_score, score
from src.core.match import Match
from src.core.progress import load_progress, save_progress
from src.maps import RANDOM_MAP, load_map
from src.scenes.base import Scene
from src.scenes.match_scene import MatchScene
from src.scenes.ui import MenuItem
from src.settings import COLOR_MUTED, COLOR_PRIMARY
from src.ui.items import ItemsScene


class DailyScene(ItemsScene):
    title = "Tägliche Herausforderung"

    def __init__(self, date: str | None = None) -> None:
        super().__init__()
        self.setup = daily_setup(date)
        entry = load_progress().daily.get(self.setup.date)
        best = entry.get("best") if isinstance(entry, dict) else None
        self.subtitle = self.setup.description
        self.footer = (
            f"Bestwert heute: {best}" if best is not None else "Heute noch nicht gespielt",
            "Punkte: Schaden + 300 für den Sieg + 10 je Runde unter 30",
        )

    def items(self) -> list[MenuItem]:
        return [
            MenuItem(lambda: "Spielen", lambda _d: self.start(), COLOR_PRIMARY),
            MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED),
        ]

    def back(self) -> None:
        from src.scenes.menu import MainMenuScene

        self.next_scene = MainMenuScene()

    def start(self) -> None:
        self.next_scene = DailyMatchScene(self.setup.date)


class DailyMatchScene(MatchScene):
    rematch_available = False  # one fixed challenge per day  # type: ignore[assignment]

    def __init__(self, date: str | None = None) -> None:
        setup = daily_setup(date)
        scheme = copy.deepcopy(setup.scheme)
        loaded = load_map(RANDOM_MAP, setup.seed, scheme.terrain.water_level, scheme.terrain)
        match = Match.create(setup.configs, loaded.terrain, setup.seed, scheme)
        super().__init__(setup.configs, RANDOM_MAP, scheme, setup.seed, prepared=(match, loaded))
        self.setup = setup
        self.daily_score: int | None = None
        self.exit_scene = lambda: DailyScene(setup.date)

    def _game_over(self) -> None:
        super()._game_over()
        if self.daily_score is not None:
            return
        self.daily_score = score(self.match)
        progress = load_progress()
        best = record_score(progress, self.setup.date, self.daily_score)
        save_progress(progress)
        note = "Neuer Tagesbestwert!" if best else "Punkte"
        self.effects.banner = (f"{note}: {self.daily_score}", 6.0)


__all__ = ["DailyMatchScene", "DailyScene", "Scene"]
