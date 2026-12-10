"""Cached font and text rendering helpers.

`text`/`outlined` use pygame's default font; `styled` uses the bundled typefaces in
assets/fonts (Archivo Black for the logo, Fira Sans for the main menu, both SIL OFL) and falls
back to the default font if a file is missing.
"""

import pygame

from src.core.persistence import assets_dir

FACES = {
    "logo": "ArchivoBlack-Regular.ttf",
    "menu": "FiraSans-SemiBold.ttf",
    "menu-medium": "FiraSans-Medium.ttf",
    "body": "FiraSans-Regular.ttf",
}
_faces: dict[tuple[str, int], pygame.font.Font] = {}

_fonts: dict[int, pygame.font.Font] = {}
_texts: dict[tuple[str, int, tuple[int, int, int]], pygame.Surface] = {}
_MAX_CACHED_TEXTS = 512


def font(size: int) -> pygame.font.Font:
    if size not in _fonts:
        _fonts[size] = pygame.font.Font(None, size)
    return _fonts[size]


def text(content: str, size: int, color: tuple[int, int, int]) -> pygame.Surface:
    key = (content, size, color)
    surface = _texts.get(key)
    if surface is None:
        if len(_texts) > _MAX_CACHED_TEXTS:
            _texts.clear()
        surface = font(size).render(content, True, color)
        _texts[key] = surface
    return surface


def outlined(content: str, size: int, color: tuple[int, int, int]) -> pygame.Surface:
    """Text with a 1px dark outline, readable on any background."""
    key = ("\0outline" + content, size, color)
    surface = _texts.get(key)
    if surface is None:
        inner = font(size).render(content, True, color)
        shadow = font(size).render(content, True, (10, 12, 18))
        surface = pygame.Surface((inner.get_width() + 2, inner.get_height() + 2), pygame.SRCALPHA)
        for ox, oy in ((0, 1), (2, 1), (1, 0), (1, 2)):
            surface.blit(shadow, (ox, oy))
        surface.blit(inner, (1, 1))
        _texts[key] = surface
    return surface


def face(name: str, size: int) -> pygame.font.Font:
    key = (name, size)
    if key not in _faces:
        path = assets_dir() / "fonts" / FACES.get(name, "")
        try:
            _faces[key] = pygame.font.Font(str(path), size) if path.is_file() else font(size)
        except (pygame.error, OSError):
            _faces[key] = font(size)
    return _faces[key]


def styled(content: str, name: str, size: int, color: tuple[int, int, int]) -> pygame.Surface:
    key = (f"\0{name}\0{content}", size, color)
    surface = _texts.get(key)
    if surface is None:
        if len(_texts) > _MAX_CACHED_TEXTS:
            _texts.clear()
        surface = face(name, size).render(content, True, color)
        _texts[key] = surface
    return surface
