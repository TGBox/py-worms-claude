"""Small drawings of a team for cards and editors: worm with hat, flag, gravestone."""

import pygame

from src.core.teams import TeamProfile
from src.render.cosmetics import draw_flag, draw_gravestone, draw_hat

SKIN = (255, 168, 176)
SKIN_SHADE = (214, 120, 132)
OUTLINE = (120, 52, 66)


def draw_worm(
    canvas: pygame.Surface, rect: pygame.Rect, profile: TeamProfile | None, index: int = 0
) -> None:
    """A worm facing right with the team's hat, scaled to fit `rect`."""
    small = pygame.Surface((32, 32), pygame.SRCALPHA)
    body = ((8, 26, 4.5), (12, 25, 5), (16, 22, 5.5), (19, 17, 6))
    for x, y, r in body:
        pygame.draw.circle(small, OUTLINE, (x, y), r + 1)
    for i, (x, y, r) in enumerate(body):
        pygame.draw.circle(small, SKIN_SHADE if i < 1 else SKIN, (x, y), r)
    for ex, ey in ((18, 15), (22, 15.5)):
        pygame.draw.circle(small, (255, 255, 255), (ex, ey), 2.2)
        pygame.draw.circle(small, (20, 20, 24), (ex + 0.8, ey), 1.0)
    if profile is not None:
        color = profile.color

        def at(dx: float, dy: float) -> tuple[float, float]:
            return (19 + dx, 17 + dy)

        draw_hat(small, profile.hat(index), at, color)
    size = min(rect.width, rect.height)
    picture = pygame.transform.scale(small, (size, size))
    canvas.blit(picture, picture.get_rect(center=rect.center))


def draw_badge(canvas: pygame.Surface, rect: pygame.Rect, profile: TeamProfile) -> None:
    """Flag and gravestone side by side (team editor preview)."""
    flag = pygame.Rect(rect.left, rect.top, rect.width // 2 - 6, rect.height // 2)
    draw_flag(canvas, profile.flag, flag, profile.color)
    stone = pygame.Surface((24, 26), pygame.SRCALPHA)
    draw_gravestone(stone, profile.gravestone, (12, 14), profile.color)
    size = rect.height
    stone = pygame.transform.scale(stone, (round(size * 24 / 26), size))
    canvas.blit(stone, stone.get_rect(midright=(rect.right, rect.centery)))
