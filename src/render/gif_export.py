"""GIF export of the last round (Phase 10.8): replays invisibly, renders every second frame at
half resolution and writes an animated GIF with Pillow (optional dependency)."""

from pathlib import Path

import pygame

from src.core.match import Match
from src.core.persistence import user_dir
from src.scenes.replay_scene import RoundPlayer
from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

FRAME_STEP = 2  # render every second simulation frame (30 fps)
SCALE = 0.5
MAX_SECONDS = 40.0
COLORS = 64


class GifError(RuntimeError):
    pass


def export_round(snapshot: Match, commands: list, end_tick: int, path: Path | None = None) -> Path:  # type: ignore[type-arg]
    try:
        from PIL import Image
    except ImportError as error:  # Pillow is optional
        raise GifError("Für den GIF-Export wird Pillow gebraucht (pip install pillow)") from error
    player = RoundPlayer(snapshot, commands, end_tick, steady=True)
    start = max(player.match.tick, end_tick - int(MAX_SECONDS * 60))
    while player.match.tick < start:  # long rounds: only the last seconds
        player.step()
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    size = (int(SCREEN_WIDTH * SCALE), int(SCREEN_HEIGHT * SCALE))
    frames = []
    palette = None
    while not player.done:
        player.step()
        if player.match.tick % FRAME_STEP:
            continue
        player.draw(canvas)
        small = pygame.transform.scale(canvas, size)
        image = Image.frombytes("RGBA", size, pygame.image.tobytes(small, "RGBA")).convert("RGB")
        if palette is None:  # one shared palette: unchanged pixels stay identical (small deltas)
            palette = image.quantize(colors=COLORS, method=Image.Quantize.MEDIANCUT)
        frames.append(image.quantize(palette=palette, dither=Image.Dither.NONE))
    if not frames:
        raise GifError("Die Runde ist leer")
    if path is None:
        path = user_dir("clips") / f"runde_{snapshot.turn_number}_{end_tick}.gif"
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=int(1000 * FRAME_STEP / 60),
        loop=0,
        optimize=False,
        disposal=1,
    )
    return path
