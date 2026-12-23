"""Team list and team editor (plan 5.2): names, colours, hats, gravestones, AI level, voice."""

import dataclasses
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
from src.render import fonts
from src.ui.portrait import draw_badge, draw_worm
from src.ui.scene import UiScene
from src.ui.widgets import (
    Button,
    Card,
    Choice,
    Heading,
    Swatch,
    TextInput,
    Value,
    Widget,
)

CARD = 240


def superweapons() -> list[str]:
    """Weapons that can be a team's favourite super weapon (reserve/limited ones)."""
    return [
        w.key
        for w in all_weapons()
        if (w.ai is not None and w.ai.reserve) or w.param("super", False)
    ]


class TeamsScene(UiScene):
    """All saved teams as cards (plan 3, 20.2)."""

    title = "Teams"
    subtitle = "Eigene Teams mit Namen, Farben, Hüten und KI-Stufe"
    footer = ("Pfeile: wählen  ·  Enter: bearbeiten  ·  ESC: zurück",)

    def __init__(self) -> None:
        super().__init__()
        self.teams = list_teams()
        self.theme = dataclasses.replace(self.theme, column=1000)
        self.form.theme = self.theme

    def back(self) -> None:
        from src.scenes.menu import MainMenuScene

        self.next_scene = MainMenuScene()

    def build(self) -> list[Widget]:
        widgets: list[Widget] = [
            Card(
                "+ Neues Team",
                "Ein neues Team anlegen",
                "new",
                span=CARD,
                adder=True,
                action=self._new,
            )
        ]
        for index, team in enumerate(self.teams):

            def lines(team: TeamProfile = team) -> list[str]:
                control = f"KI {DIFFICULTIES[team.difficulty]}" if team.is_ai else "Mensch"
                stats = team.stats
                return [control, f"{stats.wins} von {stats.games} Spielen gewonnen"]

            widgets.append(
                Card(
                    team.name,
                    "Enter: bearbeiten",
                    f"team{index}",
                    span=CARD,
                    color=team.color,
                    lines=lines,
                    action=lambda t=team: self._edit(t),
                    picture=lambda canvas, rect, t=team: draw_worm(canvas, rect, t),
                )
            )
        widgets.append(Button("Zurück", "", "back", action=self.back))
        return widgets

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


class TeamEditorScene(UiScene):
    """One team in tabs, with a preview of its worms, flag and gravestone (plan 3, 20.2)."""

    tabs = ("Team", "Würmer", "Aussehen", "Statistik")
    footer = ("Tab: Reiter  ·  Pfeile: wählen und ändern  ·  Enter: Text eingeben  ·  ESC: zurück",)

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
        while len(team.worms) < MAX_WORMS:
            team.worms.append(WormProfile(""))

    def back(self) -> None:
        self.next_scene = TeamsScene()

    def _set(self, name: str, value: object) -> None:
        setattr(self.team, name, value)

    def _choice(self, label: str, name: str, options: dict[str, str], hint: str = "") -> Choice:
        return Choice(
            label,
            hint,
            name,
            options=list(options.items()),
            get=lambda: getattr(self.team, name),
            set=lambda v: self._set(name, v),
        )

    def build(self) -> list[Widget]:
        tab = self.tabs[self.tab]
        t = self.team
        widgets: list[Widget]
        if tab == "Team":

            def rename(value: str) -> None:
                if value:
                    t.name = value[:24]
                    self.title = f"Team: {t.name}"

            supers = {"": "keine"} | {key: get_weapon(key).name for key in superweapons()}
            widgets = [
                TextInput("Name", "Enter: Namen eingeben", "name", get=lambda: t.name, set=rename),
                Swatch(
                    "Farbe",
                    "",
                    "color",
                    colors=PALETTE,
                    get=lambda: t.color,
                    set=lambda v: self._set("color", v),
                ),
                Choice(
                    "Steuerung",
                    "",
                    "controller",
                    options=[("mensch", "Mensch"), ("ki", "KI")],
                    get=lambda: "ki" if t.is_ai else "mensch",
                    set=lambda v: self._set("controller", v),
                ),
                self._choice("KI-Stufe", "difficulty", DIFFICULTIES),
                self._choice("Persönlichkeit", "personality", PERSONALITIES),
                self._choice(
                    "Lieblings-Superwaffe",
                    "superweapon",
                    supers,
                    "Kann im Battle als Bonus dazukommen",
                ),
                self._choice("Sprachpaket", "voice", VOICES),
                Button("Speichern", "", "save", span=200, primary=True, action=self._save),
                Button("Löschen", "", "delete", span=180, action=self._delete),
                Button("Zurück", "", "back", span=180, action=self.back),
            ]
        elif tab == "Würmer":
            widgets = [Heading("Namen (leer = zufällig)")]
            for index in range(MAX_WORMS):
                worm = t.worms[index]

                def rename_worm(value: str, worm: WormProfile = worm) -> None:
                    worm.name = value[:16]

                widgets.append(
                    TextInput(
                        f"Wurm {index + 1}",
                        "",
                        f"worm{index}",
                        get=lambda worm=worm: worm.name,
                        set=rename_worm,
                        max_length=16,
                    )
                )
            widgets.append(Button("Namen würfeln", "", "dice", primary=True, action=self._dice))
        elif tab == "Aussehen":
            widgets = [
                self._choice("Fahne", "flag", FLAGS),
                self._choice("Grabstein", "gravestone", self.gravestones),
                self._choice("Siegestanz", "victory_dance", DANCES),
                Heading("Hüte"),
            ]
            for index in range(4):
                worm = t.worms[index]
                widgets.append(
                    Choice(
                        f"Wurm {index + 1}",
                        "",
                        f"hat{index}",
                        options=list(self.hats.items()),
                        get=lambda worm=worm: worm.hat,
                        set=lambda v, worm=worm: setattr(worm, "hat", v),
                    )
                )
            widgets.append(Button("Alle Hüte wie Wurm 1", "", "samehats", action=self._same_hats))
        else:
            s = t.stats
            favorite = get_weapon(s.favorite).name if s.favorite else "–"
            widgets = [
                Value("Spiele", text=str(s.games)),
                Value("Siege", text=str(s.wins)),
                Value("Kills", text=str(s.kills)),
                Value("Tode", text=str(s.deaths)),
                Value("Bester Zug", text=f"{s.best_shot} Schaden"),
                Value("Lieblingswaffe", text=favorite),
                Button("Zurück", "", "back", span=180, action=self.back),
            ]
        return widgets

    def _dice(self) -> None:
        names = list(DEFAULT_WORM_NAMES)
        random.shuffle(names)
        for worm, name in zip(self.team.worms, names, strict=False):
            worm.name = name

    def _same_hats(self) -> None:
        hat = self.team.worms[0].hat if self.team.worms else ""
        for worm in self.team.worms:
            worm.hat = hat

    def _save(self) -> None:
        self.team.worms = [w for w in self.team.worms if w.name or w.hat] or self.team.worms[:1]
        save_team(self.team)
        while len(self.team.worms) < MAX_WORMS:
            self.team.worms.append(WormProfile(""))
        self.notify("Team gespeichert")

    def _delete(self) -> None:
        if delete_team(self.team):
            self.next_scene = TeamsScene()
        else:
            self.notify("Mitgelieferte Teams können nicht gelöscht werden")

    def draw_extra(self, canvas: pygame.Surface) -> None:
        """Preview: the first four worms with their hats, the flag and the gravestone."""
        t = self.team
        panel = pygame.Rect(740, 150, 460, 300)
        shade = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(shade, (*self.theme.panel, 215), shade.get_rect(), 0, 14)
        canvas.blit(shade, panel)
        name = fonts.styled(t.name, self.theme.item_face, 28, t.color)
        canvas.blit(name, (panel.left + 24, panel.top + 18))
        for index in range(4):
            area = pygame.Rect(panel.left + 24 + index * 104, panel.top + 70, 96, 96)
            draw_worm(canvas, area, t, index)
            label = t.worms[index].name or "zufällig"
            text = fonts.styled(label, self.theme.body_face, 16, self.theme.muted)
            canvas.blit(text, text.get_rect(midtop=(area.centerx, area.bottom + 2)))
        draw_badge(canvas, pygame.Rect(panel.left + 24, panel.top + 200, 220, 80), t)
