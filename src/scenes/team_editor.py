"""Team list and team editor (plan 5.2): names, colours, hats, gravestones, AI level, voice."""

import random

import pygame

from src.core.constants import DEFAULT_WORM_NAMES
from src.core.teams import (
    CAMPAIGN_GRAVESTONES,
    CAMPAIGN_HATS,
    DANCES,
    DIFFICULTIES,
    FLAGS,
    GRAVESTONES,
    HATS,
    MAX_WORMS,
    PALETTE,
    PERSONALITIES,
    VOICES,
    TeamProfile,
    WormProfile,
    delete_team,
    list_teams,
    random_team_name,
    save_team,
    unlocked_choices,
)
from src.core.weapons import all_weapons, get_weapon
from src.render.cosmetics import draw_flag, draw_gravestone, draw_hat
from src.scenes.ui import ListMenuScene, MenuItem, TabbedMenuScene
from src.settings import COLOR_ACCENT, COLOR_MUTED, COLOR_PRIMARY


def superweapons() -> list[str]:
    """Weapons that can be a team's favourite super weapon (reserve/limited ones)."""
    return [
        w.key
        for w in all_weapons()
        if (w.ai is not None and w.ai.reserve) or w.param("super", False)
    ]


def cycle(options: list[str] | dict[str, str], current: str, direction: int) -> str:
    keys = list(options)
    index = keys.index(current) if current in keys else 0
    return keys[(index + direction) % len(keys)]


class TeamsScene(ListMenuScene):
    title = "Teams"
    footer = ("Enter: bearbeiten  ·  ESC: zurück",)
    font_size = 30

    def __init__(self) -> None:
        super().__init__()
        self.teams = list_teams()

    def back(self) -> None:
        from src.scenes.menu import MainMenuScene

        self.next_scene = MainMenuScene()

    def items(self) -> list[MenuItem]:
        items = [MenuItem(lambda: "Neues Team", lambda _d: self._new(), COLOR_PRIMARY)]
        for team in self.teams:

            def label(team: TeamProfile = team) -> str:
                control = DIFFICULTIES[team.difficulty] if team.is_ai else "Mensch"
                stats = team.stats
                return f"{team.name}  ({control}, {stats.wins}/{stats.games} Siege)"

            items.append(MenuItem(label, lambda _d, t=team: self._edit(t), team.color))
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    def _new(self) -> None:
        rng = random.Random()
        names = list(DEFAULT_WORM_NAMES)
        rng.shuffle(names)
        team = TeamProfile(
            random_team_name(rng),
            rng.choice(PALETTE),
            worms=[WormProfile(n) for n in names[:4]],
        )
        self.next_scene = TeamEditorScene(team)

    def _edit(self, team: TeamProfile) -> None:
        self.next_scene = TeamEditorScene(team)


class TeamEditorScene(TabbedMenuScene):
    tabs = ("Team", "Würmer", "Aussehen", "Statistik")
    footer = ("Tab: Reiter  ·  Pfeile: wählen/ändern  ·  Enter: Text eingeben  ·  ESC: zurück",)
    font_size = 28

    def __init__(self, team: TeamProfile) -> None:
        super().__init__()
        self.team = team
        self.title = f"Team: {team.name}"
        from src.core.missions import unlocks_for
        from src.core.progress import load_progress

        earned = unlocks_for(load_progress().campaign)
        self.hats = unlocked_choices(
            HATS, CAMPAIGN_HATS, earned.get("huete", []) + [h.hat for h in team.worms]
        )
        self.gravestones = unlocked_choices(
            GRAVESTONES, CAMPAIGN_GRAVESTONES, earned.get("grabsteine", []) + [team.gravestone]
        )

    def back(self) -> None:
        self.next_scene = TeamsScene()

    def items(self) -> list[MenuItem]:
        tab = self.tabs[self.tab]
        if tab == "Team":
            return self._team_items()
        if tab == "Würmer":
            return self._worm_items()
        if tab == "Aussehen":
            return self._look_items()
        return self._stats_items()

    def _set(self, name: str, value: object) -> None:
        setattr(self.team, name, value)

    def _team_items(self) -> list[MenuItem]:
        t = self.team

        def rename(value: str) -> None:
            if value:
                t.name = value[:24]
                self.title = f"Team: {t.name}"

        def color(direction: int) -> None:
            index = PALETTE.index(t.color) if t.color in PALETTE else 0
            t.color = PALETTE[(index + direction) % len(PALETTE)]

        supers = [""] + superweapons()
        return [
            MenuItem(
                lambda: f"Name: {t.name}", lambda _d: None, text=rename, current_text=lambda: t.name
            ),
            MenuItem(lambda: "Farbe", color, t.color),
            MenuItem(
                lambda: f"Steuerung: {'KI' if t.is_ai else 'Mensch'}",
                lambda _d: self._set("controller", "mensch" if t.is_ai else "ki"),
            ),
            MenuItem(
                lambda: f"KI-Stufe: {DIFFICULTIES[t.difficulty]}",
                lambda d: self._set("difficulty", cycle(DIFFICULTIES, t.difficulty, d)),
                enabled=True,
            ),
            MenuItem(
                lambda: f"Persönlichkeit: {PERSONALITIES[t.personality]}",
                lambda d: self._set("personality", cycle(PERSONALITIES, t.personality, d)),
            ),
            MenuItem(
                lambda: (
                    "Lieblings-Superwaffe: "
                    + (get_weapon(t.superweapon).name if t.superweapon else "keine")
                ),
                lambda d: self._set("superweapon", cycle(supers, t.superweapon, d)),
            ),
            MenuItem(
                lambda: f"Sprachpaket: {VOICES[t.voice]}",
                lambda d: self._set("voice", cycle(VOICES, t.voice, d)),
            ),
            MenuItem(lambda: "Speichern", lambda _d: self._save(), COLOR_PRIMARY),
            MenuItem(lambda: "Löschen", lambda _d: self._delete(), COLOR_ACCENT),
            MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED),
        ]

    def _worm_items(self) -> list[MenuItem]:
        t = self.team
        while len(t.worms) < MAX_WORMS:
            t.worms.append(WormProfile(""))
        items = []
        for index in range(MAX_WORMS):
            worm = t.worms[index]

            def rename(value: str, worm: WormProfile = worm) -> None:
                worm.name = value[:16]

            items.append(
                MenuItem(
                    lambda worm=worm, i=index: f"Wurm {i + 1}: {worm.name or '(zufällig)'}",
                    lambda _d: None,
                    text=rename,
                    current_text=lambda worm=worm: worm.name,
                )
            )
        items.append(MenuItem(lambda: "Namen würfeln", lambda _d: self._dice(), COLOR_PRIMARY))
        return items

    def _dice(self) -> None:
        names = list(DEFAULT_WORM_NAMES)
        random.shuffle(names)
        for worm, name in zip(self.team.worms, names, strict=False):
            worm.name = name

    def _look_items(self) -> list[MenuItem]:
        t = self.team
        items = [
            MenuItem(
                lambda: f"Fahne: {FLAGS[t.flag]}",
                lambda d: self._set("flag", cycle(FLAGS, t.flag, d)),
            ),
            MenuItem(
                lambda: f"Grabstein: {GRAVESTONES[t.gravestone]}",
                lambda d: self._set("gravestone", cycle(self.gravestones, t.gravestone, d)),
            ),
            MenuItem(
                lambda: f"Siegestanz: {DANCES[t.victory_dance]}",
                lambda d: self._set("victory_dance", cycle(DANCES, t.victory_dance, d)),
            ),
        ]
        for index in range(4):
            if index >= len(t.worms):
                t.worms.append(WormProfile(""))
            worm = t.worms[index]

            def change(direction: int, worm: WormProfile = worm) -> None:
                worm.hat = cycle(self.hats, worm.hat, direction)

            items.append(
                MenuItem(lambda worm=worm, i=index: f"Hut Wurm {i + 1}: {HATS[worm.hat]}", change)
            )
        items.append(MenuItem(lambda: "Alle Hüte wie Wurm 1", lambda _d: self._same_hats()))
        return items

    def _same_hats(self) -> None:
        hat = self.team.worms[0].hat if self.team.worms else ""
        for worm in self.team.worms:
            worm.hat = hat

    def _stats_items(self) -> list[MenuItem]:
        s = self.team.stats
        favorite = get_weapon(s.favorite).name if s.favorite else "-"
        lines = [
            f"Spiele: {s.games}",
            f"Siege: {s.wins}",
            f"Kills: {s.kills}",
            f"Tode: {s.deaths}",
            f"Bester Zug: {s.best_shot} Schaden",
            f"Lieblingswaffe: {favorite}",
        ]
        return [MenuItem(lambda line=line: line, lambda _d: None) for line in lines]

    def _save(self) -> None:
        self.team.worms = [w for w in self.team.worms if w.name or w.hat] or self.team.worms[:1]
        save_team(self.team)
        self.notify("Team gespeichert")

    def _delete(self) -> None:
        if delete_team(self.team):
            self.next_scene = TeamsScene()
        else:
            self.notify("Mitgelieferte Teams können nicht gelöscht werden")

    def draw(self, canvas: pygame.Surface) -> None:
        super().draw(canvas)
        t = self.team
        x, y = canvas.get_width() - 150, 150
        draw_flag(canvas, t.flag, pygame.Rect(x, y, 48, 32), t.color)
        draw_gravestone(canvas, t.gravestone, (x + 90, y + 18), t.color)
        for index, worm in enumerate(t.worms[:4]):
            cx, cy = x + 10 + index * 32, y + 90
            pygame.draw.circle(canvas, (255, 168, 176), (cx, cy), 8)
            pygame.draw.circle(canvas, t.color, (cx, cy + 9), 3)
            draw_hat(canvas, worm.hat, lambda dx, dy, cx=cx, cy=cy: (cx + dx, cy + dy), t.color)
