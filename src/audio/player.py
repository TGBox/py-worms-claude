"""Plays the synthesized sounds for game events; silent without an audio device."""

from typing import Any

import pygame

from src.audio import synth
from src.core.events import (
    ChunkLanded,
    CrateCollected,
    CrateSpawned,
    Damage,
    Event,
    Explosion,
    Splash,
    WeaponFired,
)
from src.core.weapons import AimMode, get_weapon


class SoundPlayer:
    def __init__(self, volume: float = 0.7) -> None:
        self.volume = volume
        self.sounds: dict[str, Any] = {}
        self.enabled = False
        self.played: list[str] = []  # last sound names (tests, debugging)
        mixer = getattr(pygame, "mixer", None)
        if mixer is None or volume <= 0:
            return
        try:
            if not mixer.get_init():
                mixer.init(frequency=synth.RATE, size=-16, channels=1)
            for name, make in synth.SOUNDS.items():
                self.sounds[name] = mixer.Sound(buffer=make())
            self.enabled = True
        except (pygame.error, AttributeError, NotImplementedError, OSError):
            self.sounds = {}  # no audio device: play nothing

    def play(self, name: str, loudness: float = 1.0) -> None:
        self.played = (self.played + [name])[-20:]
        sound = self.sounds.get(name)
        if sound is None:
            return
        sound.set_volume(max(0.0, min(1.0, self.volume * loudness)))
        sound.play()

    def on_event(self, event: Event) -> None:
        if isinstance(event, Explosion):
            if event.radius >= 30:
                self.play("explosion", min(1.0, event.radius / 60))
            elif event.radius > 0:
                self.play("explosion_small", 0.7)
        elif isinstance(event, WeaponFired):
            try:
                aim = get_weapon(event.weapon_key).aim
            except KeyError:
                return
            self.play("throw" if aim == AimMode.CHARGED else "shot", 0.6)
        elif isinstance(event, Splash):
            self.play("splash", 0.8)
        elif isinstance(event, Damage) and event.amount >= 5:
            self.play("squeak", 0.5)
        elif isinstance(event, CrateCollected):
            self.play("pickup", 0.6)
        elif isinstance(event, CrateSpawned):
            self.play("thud", 0.5)
        elif isinstance(event, ChunkLanded):
            self.play("explosion_small", min(1.0, 0.3 + event.chunk.pixels / 4000))  # rumble
