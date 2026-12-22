"""Phase 9 scenes: tutorial list, campaign map, briefing, the mission match and the result."""

import random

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
from src.scenes.ui import ListMenuScene, MenuItem
from src.settings import COLOR_BACKGROUND, COLOR_MUTED, COLOR_PRIMARY, COLOR_TEXT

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
class TutorialMenuScene(ListMenuScene):
    title = "Tutorial"
    subtitle = "Acht kurze Lektionen, von den ersten Schritten bis zu Superwaffen"

    def items(self) -> list[MenuItem]:
        done = load_progress().tutorials
        items = [
            MenuItem(
                lambda m=m: f"{'[x]' if done.get(m.id) else '[ ]'} {m.titel}",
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


class CampaignScene(Scene):
    """Chapter path: one row per chapter, one node per mission with its medal."""

    def __init__(self) -> None:
        super().__init__()
        self.progress = load_progress()
        self.rows = [[m for m in all_missions("kampagne") if m.kapitel == c] for c in chapters()]
        self.row, self.col = 0, 0
        for r, row in enumerate(self.rows):  # start at the first open mission without a medal
            for c, mission in enumerate(row):
                if is_unlocked(mission, self.progress.campaign) and not self.progress.campaign.get(
                    mission.id
                ):
                    self.row, self.col = r, c
                    break
            else:
                continue
            break
        self.node_rects: list[tuple[int, int, pygame.Rect]] = []
        self.message = ""

    @property
    def selected(self) -> Mission:
        return self.rows[self.row][self.col]

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.next_scene = _main_menu()
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self.col = max(0, self.col - 1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.col = min(len(self.rows[self.row]) - 1, self.col + 1)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.row = max(0, self.row - 1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.row = min(len(self.rows) - 1, self.row + 1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, getattr(pygame, "K_KP_ENTER", -1)):
                self._open()
            self.col = min(self.col, len(self.rows[self.row]) - 1)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for r, c, rect in self.node_rects:
                if rect.collidepoint(event.pos):
                    self.row, self.col = r, c
                    self._open()

    def _open(self) -> None:
        mission = self.selected
        if not is_unlocked(mission, self.progress.campaign):
            self.message = "Noch gesperrt: erst die vorige Mission schaffen"
            return
        self.next_scene = BriefingScene(mission, CampaignScene)

    def draw(self, canvas: pygame.Surface) -> None:
        canvas.fill(COLOR_BACKGROUND)
        width = canvas.get_width()
        title = fonts.outlined("Kampagne", 64, COLOR_PRIMARY)
        canvas.blit(title, title.get_rect(midtop=(width // 2, 20)))
        medals = self.progress.campaign
        self.node_rects = []
        top = 120
        for r, row in enumerate(self.rows):
            y = top + r * 120
            name = CHAPTER_NAMES.get(row[0].kapitel, f"Kapitel {row[0].kapitel}")
            canvas.blit(fonts.text(f"Kapitel {row[0].kapitel}: {name}", 26, COLOR_TEXT), (80, y))
            for c, mission in enumerate(row):
                x = 120 + c * 180
                cy = y + 66
                if c:
                    pygame.draw.line(canvas, (70, 76, 92), (x - 150, cy), (x - 30, cy), 3)
                open_ = is_unlocked(mission, medals)
                medal = medals.get(mission.id, "")
                radius = 30 if mission.art == "boss" else 24
                color = MEDAL_COLORS[medal] if open_ else (40, 44, 56)
                pygame.draw.circle(canvas, color, (x, cy), radius)
                if (r, c) == (self.row, self.col):
                    pygame.draw.circle(canvas, COLOR_PRIMARY, (x, cy), radius + 6, 3)
                label = "B" if mission.art == "boss" else str(c + 1)
                text = fonts.text(
                    label if open_ else "-", 24, COLOR_BACKGROUND if medal else COLOR_TEXT
                )
                canvas.blit(text, text.get_rect(center=(x, cy)))
                self.node_rects.append(
                    (r, c, pygame.Rect(x - radius, cy - radius, 2 * radius, 2 * radius))
                )
        mission = self.selected
        info = f"{mission.titel}  ·  Medaille: {MEDAL_NAMES[medals.get(mission.id, '')]}"
        bottom = canvas.get_height()
        canvas.blit(fonts.text(info, 26, COLOR_TEXT), (80, bottom - 120))
        earned = unlocks_for(medals)
        unlocked = ", ".join(
            earned.get("waffen", []) + earned.get("huete", []) + earned.get("grabsteine", [])
        )
        canvas.blit(
            fonts.text(f"Freigeschaltet: {unlocked or '-'}", 20, COLOR_MUTED), (80, bottom - 84)
        )
        hint = self.message or "Pfeile wählen · Enter starten · Esc zurück"
        canvas.blit(fonts.text(hint, 20, COLOR_MUTED), (80, bottom - 52))


# ------------------------------------------------------------- briefing
class BriefingScene(ListMenuScene):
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


class MissionResultScene(ListMenuScene):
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
