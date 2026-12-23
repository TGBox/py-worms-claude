"""Phase 9 scenes: tutorial list, campaign map, briefing, the mission match and the result."""

import random
from dataclasses import dataclass

import pygame

from src.core.missions import (
    MEDALS,
    Mission,
    MissionError,
    MissionRunner,
    all_missions,
    better_medal,
    build_mission,
    chapters,
    is_unlocked,
    unlocks_for,
)
from src.core.progress import Progress, load_progress, save_progress
from src.maps import LoadedMap
from src.render import fonts
from src.scenes.base import Scene
from src.scenes.match_scene import MatchScene
from src.scenes.ui import MenuItem
from src.settings import COLOR_BACKGROUND, COLOR_MUTED, COLOR_PRIMARY, COLOR_TEXT
from src.ui.items import ItemsScene
from src.ui.scene import UiScene
from src.ui.theme import Theme
from src.ui.widgets import Heading, Widget

MEDAL_COLORS = {
    "": (70, 76, 92),
    "bronze": (205, 127, 50),
    "silber": (200, 205, 215),
    "gold": (250, 204, 21),
}
MEDAL_NAMES = {"": "–", "bronze": "Bronze", "silber": "Silber", "gold": "Gold"}
CHAPTER_NAMES = {1: "Grüne Insel", 2: "Eisige Küste", 3: "Mondbasis", 4: "Lavagrube"}


def _main_menu() -> Scene:
    from src.scenes.menu import MainMenuScene

    return MainMenuScene()


def record_result(
    mission: Mission, runner: MissionRunner, progress: Progress | None = None
) -> Progress:
    """Store the medal (campaign) or the tick (tutorial) in progress.json."""
    progress = progress or load_progress()
    if runner.state == "gewonnen":
        if mission.art == "tutorial":
            progress.tutorials[mission.id] = True
        else:
            progress.campaign[mission.id] = better_medal(
                progress.campaign.get(mission.id, ""), runner.medal
            )
        save_progress(progress)
    return progress


# ------------------------------------------------------------------ lists
class TutorialMenuScene(ItemsScene):
    title = "Tutorial"
    subtitle = "Acht kurze Lektionen, von den ersten Schritten bis zu Superwaffen"

    def items(self) -> list[MenuItem]:
        done = load_progress().tutorials
        items = [
            MenuItem(
                lambda m=m: f"{m.titel}: {'erledigt' if done.get(m.id) else 'offen'}",
                lambda _d, m=m: self._open(m),
                hint=m.briefing,
            )
            for m in all_missions("tutorial")
        ]
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    def back(self) -> None:
        self.next_scene = _main_menu()

    def _open(self, mission: Mission) -> None:
        self.next_scene = BriefingScene(mission, TutorialMenuScene)


@dataclass(eq=False)
class MissionTile(Widget):
    """A mission on the chapter path: a medal-coloured disc, its number, a line to the last."""

    span: int = 96
    height: int = 78
    mission: Mission | None = None
    medal: str = ""
    open: bool = False
    first: bool = False
    marks_focus = True

    def on_key(self, action: str) -> bool:
        return False  # left/right walk along the path (form navigation), Enter: scene

    def on_click(self, pos: tuple[int, int], button: int) -> bool:
        return False

    def draw(self, canvas: pygame.Surface, theme: Theme, focused: bool) -> None:
        assert self.mission is not None
        boss = self.mission.art == "boss"
        radius = 27 if boss else 22
        center = (self.rect.centerx, self.rect.top + 32)
        if not self.first:
            pygame.draw.line(
                canvas,
                theme.field_edge,
                (self.rect.left - self.span // 2 + radius + 4, center[1]),
                (center[0] - radius - 4, center[1]),
                3,
            )
        color = MEDAL_COLORS[self.medal] if self.open else (40, 44, 56)
        pygame.draw.circle(canvas, color, center, radius)
        if focused:
            pygame.draw.circle(canvas, theme.accent, center, radius + 6, 3)
        label = (
            "B" if boss else str(self.mission.id.split("-")[1] if "-" in self.mission.id else "")
        )
        dark = bool(self.medal) and self.open
        text = fonts.styled(
            label if self.open else "–",
            theme.item_face,
            22,
            COLOR_BACKGROUND if dark else theme.text,
        )
        canvas.blit(text, text.get_rect(center=center))
        if focused or self.medal:
            name = MEDAL_NAMES[self.medal] if self.medal else ("offen" if self.open else "gesperrt")
            small = fonts.styled(name, theme.body_face, 15, theme.muted)
            canvas.blit(small, small.get_rect(midtop=(center[0], center[1] + radius + 6)))


class CampaignScene(UiScene):
    """Chapters as rows of missions with their medals, the selected mission on the right."""

    title = "Kampagne"
    footer = ("Pfeile: Mission wählen  ·  Enter: Briefing  ·  ESC: zurück",)

    def __init__(self) -> None:
        super().__init__()
        self.progress = load_progress()
        self.rows = [[m for m in all_missions("kampagne") if m.kapitel == c] for c in chapters()]
        medals = self.progress.campaign
        done = sum(1 for m in all_missions("kampagne") if medals.get(m.id))
        self.subtitle = f"{done} von {sum(len(r) for r in self.rows)} Missionen geschafft"
        self.ensure_built()
        start = next(
            (
                m
                for row in self.rows
                for m in row
                if is_unlocked(m, medals) and not medals.get(m.id)
            ),
            self.rows[0][0],
        )
        self.form.focus_key(start.id)

    def back(self) -> None:
        self.next_scene = _main_menu()

    def build(self) -> list[Widget]:
        medals = self.progress.campaign
        widgets: list[Widget] = []
        for row in self.rows:
            chapter = row[0].kapitel
            name = CHAPTER_NAMES.get(chapter, f"Kapitel {chapter}")
            got = sum(1 for m in row if medals.get(m.id))
            widgets.append(Heading(f"Kapitel {chapter}: {name}  ·  {got}/{len(row)}"))
            for index, mission in enumerate(row):
                widgets.append(
                    MissionTile(
                        "",
                        mission.titel,
                        mission.id,
                        mission=mission,
                        medal=medals.get(mission.id, ""),
                        open=is_unlocked(mission, medals),
                        first=index == 0,
                    )
                )
        return widgets

    @property
    def selected(self) -> Mission:
        widget = self.form.focused
        if isinstance(widget, MissionTile) and widget.mission is not None:
            return widget.mission
        return self.rows[0][0]

    def extra_key(self, key: int) -> None:
        if key in (pygame.K_SPACE, getattr(pygame, "K_KP_ENTER", -1)):
            self._open()

    def _key(self, key: int) -> None:
        from src.controls import Action, get_controls

        if get_controls().matches(Action.CONFIRM, key):
            self._open()
            return
        super()._key(key)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            index = self.form.widget_at(event.pos)
            if index is not None:
                self.form.focus = index
                self._open()
                return
        super().handle_event(event)

    def _open(self) -> None:
        mission = self.selected
        if not is_unlocked(mission, self.progress.campaign):
            self.notify("Noch gesperrt: erst die vorige Mission schaffen")
            return
        self.next_scene = BriefingScene(mission, CampaignScene)

    def draw_extra(self, canvas: pygame.Surface) -> None:
        """The selected mission: title, briefing, medal and what the campaign unlocked."""
        theme = self.theme
        medals = self.progress.campaign
        mission = self.selected
        panel = pygame.Rect(720, 150, 500, 420)
        shade = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(shade, (*theme.panel, 215), shade.get_rect(), 0, 14)
        canvas.blit(shade, panel)
        x, y = panel.left + 24, panel.top + 20
        open_ = is_unlocked(mission, medals)
        title = fonts.styled(
            mission.titel, theme.item_face, 28, theme.focus if open_ else theme.muted
        )
        canvas.blit(title, (x, y))
        y += title.get_height() + 6
        medal = medals.get(mission.id, "")
        state = MEDAL_NAMES[medal] if medal else ("noch keine Medaille" if open_ else "gesperrt")
        if medal:
            pygame.draw.circle(canvas, MEDAL_COLORS[medal], (x + 9, y + 11), 9)
        info = fonts.styled(state, theme.body_face, 19, theme.text)
        canvas.blit(info, (x + (26 if medal else 0), y))
        y += 40
        for line in wrap(mission.briefing if open_ else "Erst die vorige Mission schaffen.", 46):
            text = fonts.styled(line, theme.body_face, 18, theme.muted)
            canvas.blit(text, (x, y))
            y += 24
        earned = unlocks_for(medals)
        unlocked = earned.get("waffen", []) + earned.get("huete", []) + earned.get("grabsteine", [])
        label = fonts.styled("Freigeschaltet", "menu-medium", 17, theme.heading)
        canvas.blit(label, (x, panel.bottom - 72))
        for i, line in enumerate(wrap(", ".join(unlocked) or "noch nichts", 50)[:2]):
            text = fonts.styled(line, theme.body_face, 17, theme.text)
            canvas.blit(text, (x, panel.bottom - 48 + i * 20))


def wrap(text: str, width: int) -> list[str]:
    lines: list[str] = []
    for word in text.split():
        if lines and len(lines[-1]) + len(word) < width:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return lines


# ------------------------------------------------------------- briefing
class BriefingScene(ItemsScene):
    font_size = 28

    def __init__(self, mission: Mission, back_to: type = CampaignScene) -> None:
        super().__init__()
        self.mission = mission
        self.back_to = back_to
        self.title = mission.titel
        self.subtitle = mission.briefing
        rounds = mission.data.get("gold_runden")
        self.footer = (f"Gold: alle Zusatzziele in höchstens {rounds} Runden",) if rounds else ()

    def items(self) -> list[MenuItem]:
        items = [MenuItem(lambda: "Mission starten", lambda _d: self.start(), COLOR_PRIMARY)]
        for objective in self.mission.objectives:
            label = ("Zusatz: " if objective.get("optional") else "Ziel: ") + str(
                objective.get("text", objective["typ"])
            )
            items.append(
                MenuItem(lambda text=label: text, lambda _d: None, COLOR_MUTED, enabled=False)
            )
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    def back(self) -> None:
        self.next_scene = self.back_to()

    def start(self, seed: int | None = None) -> None:
        try:
            self.next_scene = MissionMatchScene(self.mission, seed, self.back_to)
        except MissionError as error:
            self.notify(str(error))


# ------------------------------------------------------------ the match
class MissionMatchScene(MatchScene):
    results_screen = False  # the mission result (medal) follows instead

    def __init__(
        self, mission: Mission, seed: int | None = None, back_to: type = CampaignScene
    ) -> None:
        seed = random.randrange(1_000_000) if seed is None else seed
        progress = load_progress()
        unlocked = unlocks_for(progress.campaign).get("waffen", [])
        match = build_mission(mission, seed, unlocked)
        assert match.layout is not None
        loaded = LoadedMap(match.world.terrain, None, mission.titel, match.layout)
        super().__init__([], mission.titel, match.scheme, seed, prepared=(match, loaded))
        self.mission = mission
        self.runner = MissionRunner(mission, match)
        self.record_results = False  # missions score with medals, not team statistics
        self.back_to = back_to
        self._shown = 0
        self.exit_scene = self._exit

    def after_step(self) -> None:
        runner = self.runner
        runner.update()
        if len(runner.messages) > self._shown:
            self.effects.banner = (runner.messages[-1], 4.0)
            self._shown = len(runner.messages)
        if runner.camera is not None:
            self.camera.center_on(*runner.camera)
            self.free_camera = 1.5
            runner.camera = None
        if runner.state != "laeuft" and not self._finished:
            self._finished = True
            record_result(self.mission, runner)
            text = "Mission geschafft!" if runner.state == "gewonnen" else "Mission gescheitert"
            self.effects.banner = (f"{text}  (Enter)", 6.0)

    def _exit(self) -> Scene:
        return MissionResultScene(self.mission, self.runner, self.back_to)

    def draw(self, canvas: pygame.Surface) -> None:
        super().draw(canvas)
        x, y = canvas.get_width() - 420, 70
        for objective in self.runner.objectives:
            mark = (
                "[x]"
                if objective.done and not objective.failed
                else "[!]"
                if objective.failed
                else "[ ]"
            )
            prefix = "Zusatz: " if objective.optional else ""
            color = COLOR_MUTED if objective.optional else COLOR_TEXT
            canvas.blit(fonts.outlined(f"{mark} {prefix}{objective.text}", 20, color), (x, y))
            y += 22
        rounds = f"Runde {self.match.round_number} / {self.mission.max_rounds}"
        canvas.blit(fonts.outlined(rounds, 20, COLOR_MUTED), (x, y + 4))
        hint = self.runner.hint
        if hint:
            label = fonts.outlined(hint, 30, (255, 230, 120))
            canvas.blit(
                label,
                label.get_rect(midbottom=(canvas.get_width() // 2, canvas.get_height() - 110)),
            )
        layout = self.match.layout
        if layout is not None:
            for marker in layout.markers:
                sx, sy = self.camera.to_canvas(marker.x, marker.y)
                radius = int(marker.radius * self.camera.scale)
                pygame.draw.circle(canvas, (255, 210, 60), (sx, sy), radius, 2)


class MissionResultScene(ItemsScene):
    def __init__(self, mission: Mission, runner: MissionRunner, back_to: type) -> None:
        super().__init__()
        self.mission = mission
        self.runner = runner
        self.back_to = back_to
        state = runner.state
        self.title = {"gewonnen": "Geschafft!", "verloren": "Gescheitert"}.get(state, "Abgebrochen")
        medal = MEDAL_NAMES[runner.medal] if runner.medal else ""
        detail = runner.reason or (
            f"Medaille: {medal} · {runner.rounds_used} Runden" if medal else ""
        )
        self.subtitle = f"{mission.titel} · {detail}" if detail else mission.titel

    def items(self) -> list[MenuItem]:
        items = []
        following = self._next()
        if self.runner.state == "gewonnen" and following is not None:
            items.append(
                MenuItem(
                    lambda: f"Weiter: {following.titel}",
                    lambda _d: self._go(following),
                    COLOR_PRIMARY,
                )
            )
        items.append(MenuItem(lambda: "Nochmal", lambda _d: self._go(self.mission)))
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    def _next(self) -> Mission | None:
        kind = "tutorial" if self.mission.art == "tutorial" else "kampagne"
        ordered = all_missions(kind)
        index = next(i for i, m in enumerate(ordered) if m.id == self.mission.id)
        return ordered[index + 1] if index + 1 < len(ordered) else None

    def _go(self, mission: Mission) -> None:
        self.next_scene = BriefingScene(mission, self.back_to)

    def back(self) -> None:
        self.next_scene = self.back_to()

    def draw(self, canvas: pygame.Surface) -> None:
        super().draw(canvas)
        if self.runner.medal:
            centre = (canvas.get_width() // 2, 190)
            pygame.draw.circle(canvas, MEDAL_COLORS[self.runner.medal], centre, 34)
            pygame.draw.circle(canvas, COLOR_BACKGROUND, centre, 34, 3)


__all__ = [
    "MEDALS",
    "BriefingScene",
    "CampaignScene",
    "MissionMatchScene",
    "MissionResultScene",
    "TutorialMenuScene",
    "record_result",
]
