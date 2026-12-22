"""Speech bubbles from voice packs (assets/voices/*.json, plan 5.5). Purely cosmetic."""

import random
from dataclasses import dataclass

import pygame

from src.core.constants import WORM_RADIUS
from src.core.entities import Worm
from src.core.events import (
    CrateCollected,
    Damage,
    Event,
    GameOver,
    TurnStarted,
    WormDied,
    WormDrowned,
)
from src.core.match import Match
from src.core.persistence import assets_dir, load_json
from src.render import fonts
from src.render.camera import Camera

BUBBLE_TIME = 2.2
CHANCE = 0.6  # not every event gets a line


def load_voice(name: str) -> dict[str, list[str]]:
    path = assets_dir() / "voices" / f"{name}.json"
    if not path.is_file():
        path = assets_dir() / "voices" / "normal.json"
    try:
        lines = load_json(path).get("lines", {})
    except (OSError, ValueError, TypeError):
        return {}
    return {str(k): [str(t) for t in v] for k, v in lines.items() if isinstance(v, list)}


@dataclass
class Bubble:
    worm: Worm
    text: str
    life: float


class SpeechBubbles:
    def __init__(self, match: Match, seed: int = 0) -> None:
        self.match = match
        self.rng = random.Random(seed)
        self.bubbles: list[Bubble] = []
        self._voices: dict[str, dict[str, list[str]]] = {}

    def voice(self, worm: Worm) -> dict[str, list[str]]:
        profile = self.match.teams[worm.team_index].profile
        name = profile.voice if profile is not None else "normal"
        if name not in self._voices:
            self._voices[name] = load_voice(name)
        return self._voices[name]

    def say(self, worm: Worm, key: str, chance: float = CHANCE) -> None:
        lines = self.voice(worm).get(key)
        if not lines or self.rng.random() > chance:
            return
        self.bubbles = [b for b in self.bubbles if b.worm is not worm]
        self.bubbles.append(Bubble(worm, self.rng.choice(lines), BUBBLE_TIME))

    def on_event(self, event: Event) -> None:
        match = self.match
        if isinstance(event, TurnStarted):
            worm = event.worm
            if match.revenge_target(worm) is not None:
                self.say(worm, "rache", 0.8)
            else:
                self.say(worm, "zug", 0.35)
        elif isinstance(event, Damage) and event.amount >= 8:
            attacker = event.attacker
            if attacker is event.worm:
                self.say(event.worm, "selbsttor", 0.9)
            else:
                self.say(event.worm, "aua")
                if attacker is not None and attacker.alive and event.amount >= 25:
                    self.say(attacker, "treffer", 0.5)
        elif isinstance(event, WormDrowned):
            self.say(event.worm, "ertrunken", 1.0)
        elif isinstance(event, WormDied):
            self.say(event.worm, "abschied", 1.0)
        elif isinstance(event, CrateCollected):
            self.say(event.worm, "kiste", 0.9)
        elif isinstance(event, GameOver) and event.winner_index is not None:
            for worm in match.teams[event.winner_index].worms:
                if worm.alive:
                    self.say(worm, "sieg", 1.0)
                    break

    def update(self, dt: float) -> None:
        for bubble in self.bubbles:
            bubble.life -= dt
        self.bubbles = [b for b in self.bubbles if b.life > 0]

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        for bubble in self.bubbles:
            sx, sy = camera.to_canvas(bubble.worm.x, bubble.worm.y - WORM_RADIUS)
            label = fonts.text(bubble.text, 18, (20, 22, 30))
            rect = label.get_rect(midbottom=(sx, sy - 55)).inflate(12, 8)
            pygame.draw.rect(canvas, (250, 250, 250), rect, 0, 8)
            pygame.draw.rect(canvas, (40, 44, 56), rect, 1, 8)
            tail = [(sx - 4, rect.bottom - 1), (sx + 4, rect.bottom - 1), (sx, rect.bottom + 6)]
            pygame.draw.polygon(canvas, (250, 250, 250), tail)
            canvas.blit(label, label.get_rect(center=rect.center))
