"""Draws the weapon icons in assets/icons/ (128 x 128 PNG, cartoon style).

Only needed to change or add icons; the game just loads the PNGs. Needs cairo:
    pip install cairocffi        (Linux/macOS with libcairo installed)
    python scripts/make_icons.py [key ...]

Style: every part has a dark outline, a top-to-bottom gradient and a soft shine; the whole
icon gets a small drop shadow. Coordinates are in a 128 x 128 box.
"""

import math
import sys
from collections.abc import Callable
from pathlib import Path

import cairocffi as cairo

S = 128
OUTLINE = (0.09, 0.10, 0.14)
LINE = 6.0
OUT_DIR = Path(__file__).resolve().parents[1] / "assets" / "icons"

Color = tuple[int, int, int]
Ctx = cairo.Context


def rgb(c: Color) -> tuple[float, float, float]:
    return c[0] / 255, c[1] / 255, c[2] / 255


def mix(c: Color, other: Color, t: float) -> Color:
    return tuple(round(a + (b - a) * t) for a, b in zip(c, other, strict=True))  # type: ignore[return-value]


def light(c: Color, t: float = 0.35) -> Color:
    return mix(c, (255, 255, 255), t)


def dark(c: Color, t: float = 0.3) -> Color:
    return mix(c, (0, 0, 0), t)


# ------------------------------------------------------------------- paths
def rrect(x: float, y: float, w: float, h: float, r: float) -> Callable[[Ctx], None]:
    def path(ctx: Ctx) -> None:
        rr = min(r, w / 2, h / 2)
        ctx.new_sub_path()
        ctx.arc(x + w - rr, y + rr, rr, -math.pi / 2, 0)
        ctx.arc(x + w - rr, y + h - rr, rr, 0, math.pi / 2)
        ctx.arc(x + rr, y + h - rr, rr, math.pi / 2, math.pi)
        ctx.arc(x + rr, y + rr, rr, math.pi, 3 * math.pi / 2)
        ctx.close_path()

    return path


def circle(x: float, y: float, r: float) -> Callable[[Ctx], None]:
    def path(ctx: Ctx) -> None:
        ctx.new_sub_path()
        ctx.arc(x, y, r, 0, 2 * math.pi)

    return path


def ellipse(x: float, y: float, rx: float, ry: float) -> Callable[[Ctx], None]:
    def path(ctx: Ctx) -> None:
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(rx, ry)
        ctx.new_sub_path()
        ctx.arc(0, 0, 1, 0, 2 * math.pi)
        ctx.restore()

    return path


def poly(*points: tuple[float, float]) -> Callable[[Ctx], None]:
    def path(ctx: Ctx) -> None:
        ctx.move_to(*points[0])
        for p in points[1:]:
            ctx.line_to(*p)
        ctx.close_path()

    return path


def curve(points: list[tuple[float, float]], closed: bool = True) -> Callable[[Ctx], None]:
    """Smooth closed shape through points (Catmull-Rom as Bezier)."""

    def path(ctx: Ctx) -> None:
        n = len(points)
        ctx.move_to(*points[0])
        for i in range(n if closed else n - 1):
            p0, p1 = points[i - 1], points[i]
            p2, p3 = points[(i + 1) % n], points[(i + 2) % n]
            c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
            c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
            ctx.curve_to(*c1, *c2, *p2)
        if closed:
            ctx.close_path()

    return path


def star(x: float, y: float, outer: float, inner: float, n: int = 5, turn: float = -math.pi / 2):
    pts = []
    for i in range(n * 2):
        r = outer if i % 2 == 0 else inner
        a = turn + i * math.pi / n
        pts.append((x + math.cos(a) * r, y + math.sin(a) * r))
    return poly(*pts)


# ------------------------------------------------------------------ drawing
class Icon:
    def __init__(self) -> None:
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
        self.ctx = cairo.Context(self.surface)
        self.ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        self.ctx.set_line_cap(cairo.LINE_CAP_ROUND)

    def part(
        self,
        path: Callable[[Ctx], None],
        color: Color,
        outline: bool = True,
        shine: bool = True,
        flat: bool = False,
        width: float = LINE,
    ) -> None:
        ctx = self.ctx
        path(ctx)
        x0, y0, x1, y1 = ctx.fill_extents()
        if flat:
            ctx.set_source_rgb(*rgb(color))
        else:
            gradient = cairo.LinearGradient(0, y0, 0, y1)
            gradient.add_color_stop_rgb(0, *rgb(light(color, 0.3)))
            gradient.add_color_stop_rgb(1, *rgb(dark(color, 0.22)))
            ctx.set_source(gradient)
        ctx.fill_preserve()
        if shine and (x1 - x0) > 8 and (y1 - y0) > 8:
            ctx.save()
            ctx.clip_preserve()
            ctx.new_path()
            w, h = x1 - x0, y1 - y0
            ctx.save()
            ctx.translate(x0 + w * 0.38, y0 + h * 0.22)
            ctx.scale(w * 0.42, h * 0.2)
            ctx.arc(0, 0, 1, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(1, 1, 1, 0.28)
            ctx.fill()
            ctx.restore()
            path(ctx)
        if outline:
            ctx.set_source_rgb(*OUTLINE)
            ctx.set_line_width(width)
            ctx.stroke()
        else:
            ctx.new_path()

    def line(
        self, points: list[tuple[float, float]], color: Color, width: float, outline: bool = True
    ) -> None:
        """A stroke (fuse, string, beam) with an outline around it."""
        ctx = self.ctx
        for w, c in (((width + LINE, OUTLINE),) if outline else ()) + ((width, rgb(color)),):
            ctx.move_to(*points[0])
            for p in points[1:]:
                ctx.line_to(*p)
            ctx.set_source_rgb(*c)
            ctx.set_line_width(w)
            ctx.stroke()

    def arc_line(
        self, x: float, y: float, r: float, a0: float, a1: float, color: Color, width: float
    ) -> None:
        ctx = self.ctx
        for w, c in ((width + LINE, OUTLINE), (width, rgb(color))):
            ctx.new_sub_path()
            ctx.arc(x, y, r, a0, a1)
            ctx.set_source_rgb(*c)
            ctx.set_line_width(w)
            ctx.stroke()

    def outline(self, path: Callable[[Ctx], None]) -> None:
        ctx = self.ctx
        ctx.new_path()
        path(ctx)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(LINE)
        ctx.stroke()

    def dot(self, x: float, y: float, r: float, color: Color, alpha: float = 1.0) -> None:
        ctx = self.ctx
        ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgba(*rgb(color), alpha)
        ctx.fill()

    def text(self, x: float, y: float, value: str, size: float, color: Color) -> None:
        ctx = self.ctx
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(size)
        ext = ctx.text_extents(value)
        ctx.move_to(x - ext[2] / 2 - ext[0], y - ext[3] / 2 - ext[1])
        ctx.text_path(value)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(LINE)
        ctx.stroke_preserve()
        ctx.set_source_rgb(*rgb(color))
        ctx.fill()

    def rotated(self, angle_deg: float, cx: float = 64, cy: float = 64):  # type: ignore[no-untyped-def]
        icon = self

        class _Rot:
            def __enter__(self) -> Icon:
                icon.ctx.save()
                icon.ctx.translate(cx, cy)
                icon.ctx.rotate(math.radians(angle_deg))
                icon.ctx.translate(-cx, -cy)
                return icon

            def __exit__(self, *exc: object) -> None:
                icon.ctx.restore()

        return _Rot()

    def flame(self, x: float, y: float, size: float, angle: float = 0.0) -> None:
        """Flame pointing along `angle` degrees (0 = up)."""
        with self.rotated(angle, x, y):
            s = size
            self.part(
                curve(
                    [
                        (x, y - s),
                        (x + s * 0.55, y - s * 0.1),
                        (x + s * 0.35, y + s * 0.45),
                        (x, y + s * 0.6),
                        (x - s * 0.35, y + s * 0.45),
                        (x - s * 0.55, y - s * 0.1),
                    ]
                ),
                (255, 120, 30),
                shine=False,
                width=LINE * 0.8,
            )
            self.part(
                curve(
                    [
                        (x, y - s * 0.45),
                        (x + s * 0.3, y + s * 0.1),
                        (x, y + s * 0.45),
                        (x - s * 0.3, y + s * 0.1),
                    ]
                ),
                (255, 225, 90),
                outline=False,
                shine=False,
            )

    def spark(self, x: float, y: float, r: float, color: Color = (255, 235, 120)) -> None:
        self.part(star(x, y, r, r * 0.4, 4, 0), color, shine=False, width=LINE * 0.6)

    def save(self, name: str) -> None:
        final = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
        ctx = cairo.Context(final)
        ctx.set_source_rgba(0, 0, 0, 0.35)  # drop shadow
        ctx.mask_surface(self.surface, 3, 5)
        ctx.set_source_surface(self.surface, 0, 0)
        ctx.paint()
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        final.write_to_png(str(OUT_DIR / f"{name}.png"))


# ------------------------------------------------------------- building blocks
OLIVE, STEEL, GUNMETAL, WOOD = (112, 136, 70), (170, 178, 192), (70, 76, 90), (150, 96, 52)
RED, YELLOW, PINK, WHITE = (220, 52, 52), (250, 205, 40), (255, 160, 180), (245, 245, 240)
GREEN, BLUE, PURPLE, ORANGE = (70, 160, 70), (60, 130, 220), (140, 80, 210), (245, 140, 40)
BLACK = (40, 42, 50)


def bomb(i: Icon, x: float, y: float, r: float, color: Color = BLACK, fuse: bool = True) -> None:
    if fuse:
        i.line(
            [(x + r * 0.5, y - r * 0.8), (x + r * 0.9, y - r * 1.25), (x + r * 1.25, y - r * 1.2)],
            (210, 180, 120),
            4,
        )
        i.spark(x + r * 1.3, y - r * 1.25, r * 0.45)
    i.part(rrect(x - r * 0.3, y - r * 1.05, r * 0.6, r * 0.4, 3), GUNMETAL, shine=False)
    i.part(circle(x, y, r), color)


def sheep_body(i: Icon, x: float, y: float, s: float = 1.0) -> None:
    for dx, dy in ((-14, 10), (10, 10), (-2, 14)):
        i.line([(x + dx * s, y + dy * s), (x + dx * s, y + (dy + 14) * s)], BLACK, 6 * s)
    i.part(
        curve(
            [
                (x - 30 * s, y),
                (x - 22 * s, y - 18 * s),
                (x - 4 * s, y - 24 * s),
                (x + 14 * s, y - 20 * s),
                (x + 24 * s, y - 4 * s),
                (x + 18 * s, y + 14 * s),
                (x - 2 * s, y + 18 * s),
                (x - 22 * s, y + 14 * s),
            ]
        ),
        WHITE,
    )
    i.part(ellipse(x + 28 * s, y - 8 * s, 12 * s, 10 * s), BLACK)
    i.dot(x + 33 * s, y - 11 * s, 3.2 * s, (255, 255, 255))
    i.dot(x + 34 * s, y - 11 * s, 1.5 * s, (0, 0, 0))
    i.part(
        ellipse(x + 20 * s, y - 16 * s, 6 * s, 4 * s), (60, 60, 66), shine=False, width=LINE * 0.7
    )


# ------------------------------------------------------------------ the icons
def bazooka(i: Icon) -> None:
    with i.rotated(-28):
        i.part(poly((10, 54), (24, 58), (24, 70), (10, 74)), dark(OLIVE, 0.2))
        i.part(rrect(20, 52, 86, 24, 6), OLIVE)
        i.part(rrect(98, 49, 16, 30, 4), dark(OLIVE, 0.35))
        i.part(rrect(52, 74, 12, 20, 3), WOOD)
        i.part(rrect(40, 52, 8, 24, 0), YELLOW, shine=False)
    i.spark(112, 34, 7)


def homing(i: Icon) -> None:
    i.arc_line(38, 88, 22, 0, 2 * math.pi, RED, 3)
    i.line([(38, 60), (38, 116)], RED, 2)
    i.line([(10, 88), (66, 88)], RED, 2)
    with i.rotated(-35):
        i.part(poly((30, 50), (18, 40), (24, 64)), RED)
        i.part(poly((30, 78), (18, 88), (24, 64)), RED)
        i.part(rrect(26, 52, 64, 24, 10), STEEL)
        i.part(poly((88, 52), (114, 64), (88, 76)), RED)
        i.part(rrect(54, 52, 8, 24, 0), BLUE, shine=False)
    i.flame(26, 96, 12, angle=-125)


def mortar(i: Icon) -> None:
    i.part(rrect(18, 96, 92, 16, 6), GUNMETAL)
    i.part(poly((40, 98), (52, 80), (64, 80), (74, 98)), dark(GUNMETAL, 0.1))
    with i.rotated(-50, 60, 78):
        i.part(rrect(34, 66, 84, 26, 8), dark(OLIVE, 0.1))
        i.part(rrect(108, 62, 12, 34, 4), dark(OLIVE, 0.4))
    i.part(circle(57, 86, 8), STEEL)


def grenade(i: Icon) -> None:
    i.line([(82, 26), (100, 18)], STEEL, 5)
    i.arc_line(96, 36, 10, 0, 2 * math.pi, STEEL, 4)
    i.part(rrect(52, 22, 30, 18, 4), STEEL)
    i.part(ellipse(64, 74, 36, 40), GREEN)
    for dy in (-16, 0, 16):
        i.line([(36, 74 + dy), (92, 74 + dy)], dark(GREEN, 0.45), 3, outline=False)
    i.line([(64, 38), (64, 112)], dark(GREEN, 0.45), 3, outline=False)
    i.outline(ellipse(64, 74, 36, 40))  # grooves stay inside the outline


def cluster(i: Icon) -> None:
    for x, y in ((28, 98), (100, 96), (92, 34)):
        i.part(circle(x, y, 11), ORANGE)
    i.part(circle(60, 66, 32), RED)
    i.part(rrect(48, 26, 24, 12, 3), GUNMETAL, shine=False)
    for a in range(0, 360, 60):
        x, y = 60 + math.cos(math.radians(a)) * 18, 66 + math.sin(math.radians(a)) * 18
        i.dot(x, y, 4, dark(RED, 0.4))


def banana(i: Icon) -> None:
    i.part(
        curve([(14, 34), (26, 84), (70, 112), (116, 100), (110, 84), (74, 86), (44, 64), (36, 30)]),
        YELLOW,
    )
    i.part(rrect(16, 18, 20, 18, 4), (110, 80, 40))
    i.part(circle(115, 92, 7), (110, 80, 40), shine=False)
    i.line([(38, 70), (76, 96)], dark(YELLOW, 0.25), 4, outline=False)


def shotgun(i: Icon) -> None:
    with i.rotated(-22):
        i.part(poly((8, 70), (40, 62), (44, 80), (14, 90)), WOOD)
        i.part(rrect(36, 58, 80, 10, 4), GUNMETAL)
        i.part(rrect(36, 68, 72, 9, 4), dark(GUNMETAL, 0.2))
        i.part(rrect(60, 74, 26, 12, 4), WOOD)
        i.part(rrect(40, 64, 16, 22, 3), dark(GUNMETAL, 0.3), shine=False)


def uzi(i: Icon) -> None:
    with i.rotated(-12):
        i.part(rrect(50, 78, 16, 40, 4), dark(GUNMETAL, 0.25))
        i.part(rrect(26, 74, 18, 34, 5), BLACK)
        i.part(rrect(16, 48, 84, 32, 8), GUNMETAL)
        i.part(rrect(96, 56, 22, 12, 3), dark(GUNMETAL, 0.3))
        i.part(rrect(28, 52, 40, 8, 3), STEEL, shine=False)
    i.spark(116, 46, 8)


def firepunch(i: Icon) -> None:
    i.flame(64, 34, 30)
    i.flame(30, 50, 18, -35)
    i.flame(98, 50, 18, 35)
    i.part(rrect(40, 92, 48, 26, 8), (240, 240, 235))
    i.part(curve([(30, 70), (40, 44), (64, 38), (92, 46), (100, 70), (90, 96), (40, 96)]), RED)
    i.part(curve([(28, 66), (36, 60), (46, 66), (44, 80), (32, 80)]), RED, shine=False)


def baseball(i: Icon) -> None:
    with i.rotated(-40):
        i.part(
            curve(
                [(6, 64), (14, 59), (70, 56), (122, 52), (124, 64), (122, 76), (70, 72), (14, 69)]
            ),
            WOOD,
        )
        i.part(rrect(4, 57, 18, 14, 5), dark(WOOD, 0.4))
    i.part(circle(96, 98, 18), WHITE)
    i.arc_line(84, 98, 12, -0.9, 0.9, RED, 2)
    i.arc_line(108, 98, 12, math.pi - 0.9, math.pi + 0.9, RED, 2)


def dynamite(i: Icon) -> None:
    for x in (28, 52, 76):
        i.part(rrect(x, 46, 24, 66, 8), RED)
    i.part(rrect(22, 70, 84, 14, 3), BLACK, shine=False)
    i.line([(64, 46), (70, 26), (88, 18)], (210, 180, 120), 4)
    i.spark(94, 16, 11)


def mine(i: Icon) -> None:
    for a in (-150, -110, -70, -30):
        x, y = 64 + math.cos(math.radians(a)) * 44, 92 + math.sin(math.radians(a)) * 44
        i.line([(64, 92), (x, y)], GUNMETAL, 6)
    i.part(
        curve([(18, 98), (26, 70), (64, 56), (102, 70), (110, 98)], closed=True),
        dark(GUNMETAL, 0.2),
    )
    i.part(rrect(12, 94, 104, 16, 6), BLACK)
    i.part(circle(64, 70, 7), RED, shine=False)
    i.dot(64, 70, 14, (255, 80, 80), 0.25)


def airstrike(i: Icon) -> None:
    i.part(poly((20, 40), (104, 30), (116, 38), (104, 44), (20, 46)), STEEL)
    i.part(poly((56, 40), (40, 10), (52, 10), (78, 38)), dark(STEEL, 0.15))
    i.part(poly((24, 42), (12, 26), (22, 26), (34, 40)), dark(STEEL, 0.15))
    i.part(poly((56, 44), (44, 64), (56, 64), (76, 44)), dark(STEEL, 0.25))
    for x, y in ((46, 84), (74, 100), (100, 82)):
        i.part(ellipse(x, y, 8, 12), BLACK)
        i.part(
            poly((x - 7, y - 12), (x + 7, y - 12), (x, y - 20)),
            GUNMETAL,
            shine=False,
            width=LINE * 0.7,
        )


def teleport(i: Icon) -> None:
    for r, c in ((46, PURPLE), (32, light(PURPLE, 0.25)), (18, light(PURPLE, 0.55))):
        i.part(ellipse(64, 70, r, r * 0.62), c)
    i.part(ellipse(64, 70, 8, 5), WHITE, shine=False)
    for x, y, r in ((24, 30, 9), (100, 26, 11), (106, 100, 7), (30, 104, 6)):
        i.spark(x, y, r, (220, 200, 255))


def girder(i: Icon) -> None:
    with i.rotated(-22):
        i.part(rrect(6, 48, 116, 32, 4), (210, 90, 40))
        i.part(rrect(6, 58, 116, 12, 0), dark((210, 90, 40), 0.2), shine=False)
        for x in (24, 50, 76, 102):
            i.part(circle(x, 64, 5), (240, 230, 210), shine=False, width=3)


def rope(i: Icon) -> None:
    for r in (34, 24, 14):
        i.arc_line(54, 76, r, 0, 2 * math.pi, (196, 152, 90), 7)
    i.line([(84, 62), (104, 30)], (196, 152, 90), 7)
    i.part(rrect(98, 14, 10, 24, 3), STEEL)
    for side in (-1, 1):
        i.arc_line(
            103 + side * 10,
            16,
            10,
            (0.2 if side > 0 else math.pi - 1.6),
            (1.6 if side > 0 else math.pi - 0.2),
            STEEL,
            5,
        )


def bungee(i: Icon) -> None:
    pts = [(64 + (14 if k % 2 else -14), 14 + k * 11) for k in range(8)]
    i.line(pts, (240, 90, 180), 7)
    i.part(rrect(40, 96, 48, 22, 8), (60, 70, 160))
    i.arc_line(64, 10, 8, 0, 2 * math.pi, STEEL, 4)


def jetpack(i: Icon) -> None:
    i.flame(46, 106, 16, 180)
    i.flame(82, 106, 16, 180)
    for x in (34, 70):
        i.part(rrect(x, 20, 24, 72, 11), STEEL)
        i.part(rrect(x + 2, 86, 20, 10, 3), GUNMETAL, shine=False)
    i.part(rrect(52, 34, 24, 40, 5), RED)


def blowtorch(i: Icon) -> None:
    with i.rotated(-20):
        i.part(rrect(8, 54, 50, 34, 12), (230, 120, 40))
        i.part(rrect(54, 62, 40, 14, 4), STEEL)
        i.part(rrect(90, 58, 10, 22, 3), GUNMETAL)
        i.part(
            curve([(100, 60), (122, 68), (100, 78)]), (90, 160, 255), shine=False, width=LINE * 0.7
        )
    i.flame(116, 48, 12, 70)


def jackhammer(i: Icon) -> None:
    i.part(rrect(16, 14, 96, 16, 7), BLACK)
    i.part(rrect(40, 24, 48, 56, 8), YELLOW)
    i.part(rrect(52, 34, 24, 10, 3), BLACK, shine=False)
    i.part(rrect(56, 78, 16, 22, 3), STEEL)
    i.part(poly((56, 98), (72, 98), (64, 122)), dark(STEEL, 0.2))
    for x, y in ((34, 110), (96, 112), (88, 98)):
        i.part(
            poly((x - 6, y + 4), (x, y - 6), (x + 6, y + 4)), (150, 110, 70), shine=False, width=3
        )


def drill(i: Icon) -> None:
    with i.rotated(-25):
        i.part(rrect(6, 46, 46, 36, 10), BLUE)
        i.part(rrect(20, 78, 16, 30, 5), dark(BLUE, 0.3))
        i.part(poly((50, 48), (122, 64), (50, 80)), STEEL)
        for x in (62, 78, 94):
            i.line(
                [(x, 52 + (x - 50) * 0.22), (x + 10, 76 - (x - 50) * 0.22)],
                dark(STEEL, 0.45),
                3,
                outline=False,
            )


def lowgravity(i: Icon) -> None:
    i.part(circle(56, 72, 42), (200, 200, 190))
    for x, y, r in ((44, 58, 10), (72, 88, 8), (40, 92, 6), (78, 56, 5)):
        i.part(circle(x, y, r), (160, 160, 150), shine=False, width=3)
    i.line([(106, 104), (106, 30)], WHITE, 7)
    i.part(poly((92, 40), (106, 14), (120, 40)), WHITE, shine=False)


def doubledamage(i: Icon) -> None:
    i.part(star(64, 64, 58, 44, 12), RED)
    i.text(64, 66, "x2", 46, WHITE)


def fastwalk(i: Icon) -> None:
    for y, x in ((38, 8), (64, 2), (90, 12)):
        i.line([(x, y), (x + 26, y)], (200, 220, 255), 6)
    i.part(poly((76, 8), (40, 70), (64, 70), (48, 120), (100, 50), (74, 50), (92, 8)), YELLOW)


def lasersight(i: Icon) -> None:
    i.line([(8, 102), (120, 26)], (255, 60, 60), 5)
    i.arc_line(64, 64, 30, 0, 2 * math.pi, RED, 5)
    for a in range(4):
        ang = a * math.pi / 2
        i.line(
            [
                (64 + math.cos(ang) * 20, 64 + math.sin(ang) * 20),
                (64 + math.cos(ang) * 40, 64 + math.sin(ang) * 40),
            ],
            RED,
            4,
        )
    i.dot(64, 64, 6, (255, 220, 220))


def selectworm(i: Icon) -> None:
    i.part(curve([(30, 118), (34, 80), (50, 58), (78, 58), (92, 80), (96, 118)]), PINK)
    i.dot(56, 80, 8, (255, 255, 255))
    i.dot(76, 80, 8, (255, 255, 255))
    i.dot(58, 81, 4, (0, 0, 0))
    i.dot(78, 81, 4, (0, 0, 0))
    i.part(poly((44, 8), (84, 8), (64, 40)), WHITE, shine=False)


def skipgo(i: Icon) -> None:
    i.part(rrect(26, 12, 76, 12, 4), WOOD)
    i.part(rrect(26, 104, 76, 12, 4), WOOD)
    i.part(poly((34, 24), (94, 24), (64, 64), (94, 104), (34, 104), (64, 64)), (200, 230, 255))
    i.part(poly((46, 104), (82, 104), (64, 82)), (240, 200, 110), shine=False, width=3)
    i.part(poly((50, 34), (78, 34), (64, 52)), (240, 200, 110), shine=False, width=3)


def surrender(i: Icon) -> None:
    i.line([(30, 120), (30, 10)], WOOD, 8)
    i.part(
        curve([(34, 14), (66, 8), (90, 20), (116, 12), (116, 58), (90, 66), (66, 54), (34, 60)]),
        WHITE,
    )


def parachute(i: Icon) -> None:
    for x in (20, 50, 78, 108):
        i.line([(x, 52), (64, 104)], (220, 220, 220), 2)
    i.part(
        curve([(12, 54), (20, 26), (64, 8), (108, 26), (116, 54), (90, 46), (64, 52), (38, 46)]),
        RED,
    )
    i.part(curve([(46, 16), (64, 9), (82, 16), (76, 48), (64, 52), (52, 48)]), WHITE, shine=False)
    i.part(rrect(52, 98, 24, 22, 4), (170, 120, 70))


def sheep(i: Icon) -> None:
    sheep_body(i, 50, 62, 1.45)


def cake(i: Icon) -> None:
    i.part(rrect(16, 60, 96, 52, 10), (150, 92, 54))
    i.part(
        curve(
            [
                (16, 66),
                (16, 54),
                (112, 54),
                (112, 66),
                (100, 78),
                (88, 66),
                (76, 80),
                (62, 66),
                (48, 80),
                (34, 66),
                (24, 76),
            ]
        ),
        (255, 190, 215),
    )
    i.part(rrect(58, 22, 12, 32, 3), (120, 190, 255))
    i.flame(64, 16, 10)
    for x in (32, 96):
        i.part(circle(x, 52, 7), RED, width=3)


def bunny(i: Icon) -> None:
    for x, tilt in ((46, -12), (80, 12)):
        with i.rotated(tilt, x, 40):
            i.part(ellipse(x, 36, 12, 32), WHITE)
            i.part(ellipse(x, 38, 5, 22), PINK, outline=False, shine=False)
    i.part(ellipse(64, 86, 38, 32), WHITE)
    i.dot(50, 80, 5, (0, 0, 0))
    i.dot(78, 80, 5, (0, 0, 0))
    i.part(poly((58, 92), (70, 92), (64, 99)), PINK, shine=False, width=3)


def rocketsheep(i: Icon) -> None:
    i.flame(12, 86, 16, -90)
    i.part(rrect(12, 72, 50, 24, 10), RED)
    i.part(poly((22, 72), (14, 56), (30, 72)), dark(RED, 0.2), shine=False, width=4)
    sheep_body(i, 62, 58, 1.2)


def mole(i: Icon) -> None:
    i.part(ellipse(64, 108, 56, 16), (140, 100, 60))
    i.part(ellipse(64, 72, 38, 36), (100, 72, 56))
    i.part(ellipse(64, 84, 18, 12), (180, 140, 120), shine=False)
    i.part(circle(64, 76, 7), PINK, width=4)
    i.line([(48, 62), (54, 62)], (0, 0, 0), 4, outline=False)
    i.line([(74, 62), (80, 62)], (0, 0, 0), 4, outline=False)
    for x in (32, 96):
        i.part(ellipse(x, 98, 12, 8), PINK)


def bees(i: Icon) -> None:
    for x, y, s in ((38, 36, 0.75), (92, 54, 0.85), (50, 94, 1.0)):
        i.part(ellipse(x - 2 * s, y - 14 * s, 10 * s, 8 * s), (220, 240, 255), shine=False, width=3)
        i.part(ellipse(x + 8 * s, y - 14 * s, 10 * s, 8 * s), (220, 240, 255), shine=False, width=3)
        i.part(ellipse(x, y, 20 * s, 14 * s), YELLOW)
        for dx in (-6, 4):
            i.line(
                [(x + dx * s, y - 12 * s), (x + dx * s, y + 12 * s)], BLACK, 5 * s, outline=False
            )
        i.dot(x + 14 * s, y - 3 * s, 3 * s, (0, 0, 0))


def kamikaze(i: Icon) -> None:
    for y in (40, 64, 88):
        i.line([(6, y + 8), (32, y + 8)], (200, 220, 255), 5)
    i.part(curve([(36, 112), (40, 64), (60, 34), (92, 34), (110, 64), (106, 112)]), PINK)
    i.part(rrect(40, 44, 72, 14, 4), WHITE, shine=False)
    i.dot(76, 51, 6, RED)
    i.line([(42, 50), (22, 36)], WHITE, 5)
    i.dot(66, 72, 7, (255, 255, 255))
    i.dot(90, 72, 7, (255, 255, 255))
    i.line([(60, 66), (72, 70)], (0, 0, 0), 4, outline=False)
    i.line([(96, 66), (84, 70)], (0, 0, 0), 4, outline=False)


def duck(i: Icon) -> None:
    i.part(
        curve([(14, 74), (30, 64), (80, 66), (110, 60), (112, 84), (90, 110), (40, 110), (18, 96)]),
        YELLOW,
    )
    i.part(circle(72, 44, 24), YELLOW)
    i.part(curve([(92, 44), (120, 46), (118, 56), (94, 56)]), ORANGE)
    i.dot(76, 38, 5, (0, 0, 0))
    i.part(curve([(32, 80), (56, 72), (66, 86), (48, 96)]), dark(YELLOW, 0.1), shine=False, width=3)


def blackhole(i: Icon) -> None:
    i.part(ellipse(64, 64, 58, 22), PURPLE)
    i.part(ellipse(64, 64, 44, 14), (230, 130, 255), shine=False, width=3)
    i.part(circle(64, 64, 30), (12, 8, 20), shine=False)
    i.ctx.new_path()
    i.dot(56, 56, 6, (90, 60, 130), 0.6)


def swap(i: Icon) -> None:
    i.part(circle(64, 64, 22), GREEN)
    i.arc_line(64, 64, 44, math.pi * 1.1, math.pi * 1.9, BLUE, 8)
    i.part(poly((96, 18), (116, 36), (90, 44)), BLUE, shine=False)
    i.arc_line(64, 64, 44, math.pi * 0.1, math.pi * 0.9, ORANGE, 8)
    i.part(poly((32, 110), (12, 92), (38, 84)), ORANGE, shine=False)


def disco(i: Icon) -> None:
    for a, c in (
        (-150, (255, 80, 80)),
        (-110, (90, 230, 120)),
        (-70, (90, 150, 255)),
        (-30, (255, 220, 60)),
    ):
        i.line(
            [(64, 72), (64 + math.cos(math.radians(a)) * 66, 72 + math.sin(math.radians(a)) * 66)],
            c,
            4,
        )
    i.line([(64, 8), (64, 30)], GUNMETAL, 3)
    i.part(circle(64, 72, 38), (180, 190, 205))
    for k in range(-3, 4):
        i.line([(30, 72 + k * 10), (98, 72 + k * 10)], (120, 130, 150), 2, outline=False)
        i.line([(64 + k * 10, 38), (64 + k * 10, 106)], (120, 130, 150), 2, outline=False)
    i.outline(circle(64, 72, 38))
    i.spark(46, 54, 9, WHITE)


def gravity(i: Icon) -> None:
    i.part(ellipse(64, 104, 52, 14), (90, 160, 100))
    i.part(circle(64, 56, 20), RED)
    i.line([(64, 36), (68, 26)], WOOD, 4)
    i.part(ellipse(76, 28, 9, 5), GREEN, shine=False, width=3)
    for x in (24, 104):
        i.line([(x, 92), (x, 34)], (200, 220, 255), 6)
        i.part(poly((x - 12, 40), (x, 18), (x + 12, 40)), (200, 220, 255), shine=False)


def balloon(i: Icon) -> None:
    i.line([(60, 66), (66, 82), (60, 92)], (230, 230, 230), 3)
    i.part(curve([(60, 6), (92, 18), (96, 46), (66, 70), (54, 70), (26, 46), (30, 18)]), RED)
    bomb(i, 62, 106, 15, fuse=False)


def magnet(i: Icon) -> None:
    ctx = i.ctx
    path = lambda c: (
        c.new_sub_path(),
        c.arc(64, 60, 44, math.pi, 2 * math.pi),
        c.line_to(108, 92),
        c.line_to(84, 92),
        c.line_to(84, 60),
        c.arc_negative(64, 60, 20, 0, math.pi),
        c.line_to(44, 92),
        c.line_to(20, 92),
        c.close_path(),
    )
    i.part(path, RED)
    i.part(rrect(20, 88, 24, 22, 2), STEEL)
    i.part(rrect(84, 88, 24, 22, 2), STEEL)
    del ctx


def wand(i: Icon) -> None:
    i.line([(20, 112), (80, 46)], (90, 60, 40), 10)
    i.line([(20, 112), (34, 96)], WHITE, 10, outline=False)
    i.part(star(90, 36, 30, 13), YELLOW)
    for x, y in ((40, 30), (112, 82), (62, 18)):
        i.spark(x, y, 7, (200, 240, 255))


def confetti(i: Icon) -> None:
    i.part(poly((10, 118), (46, 44), (84, 82)), (90, 160, 230))
    i.line([(22, 102), (52, 64)], YELLOW, 5, outline=False)
    i.line([(30, 108), (66, 76)], RED, 5, outline=False)
    for x, y, c in (
        (80, 22, RED),
        (104, 40, YELLOW),
        (96, 70, GREEN),
        (66, 30, PURPLE),
        (116, 18, BLUE),
        (110, 92, PINK),
    ):
        with i.rotated(x * 3, x, y):
            i.part(rrect(x - 7, y - 4, 14, 8, 2), c, shine=False, width=3)


def molotov(i: Icon) -> None:
    i.part(
        curve([(40, 120), (38, 74), (52, 58), (54, 40), (74, 40), (76, 58), (90, 74), (88, 120)]),
        (90, 150, 80),
    )
    i.part(rrect(36, 80, 56, 22, 3), (230, 220, 190), shine=False)
    i.part(curve([(52, 42), (56, 24), (72, 26), (76, 42)]), (240, 240, 230), shine=False)
    i.flame(64, 18, 15)


def gasgrenade(i: Icon) -> None:
    for x, y, r in ((92, 30, 18), (110, 52, 14), (76, 16, 12)):
        i.part(circle(x, y, r), (160, 210, 90), shine=False, width=3)
    i.part(rrect(28, 46, 56, 72, 12), (90, 120, 70))
    i.part(rrect(40, 34, 32, 14, 4), STEEL)
    i.dot(56, 80, 12, (230, 230, 200))
    i.dot(51, 78, 3, (0, 0, 0))
    i.dot(61, 78, 3, (0, 0, 0))


def minigun(i: Icon) -> None:
    with i.rotated(-15):
        for dy in (-10, 0, 10):
            i.part(rrect(54, 58 + dy, 70, 8, 3), STEEL, shine=False, width=4)
        i.part(rrect(14, 44, 50, 40, 10), GUNMETAL)
        i.part(rrect(40, 80, 14, 26, 4), BLACK)
        i.part(rrect(92, 46, 10, 36, 3), dark(GUNMETAL, 0.2))
    i.spark(120, 44, 8)


def sniper(i: Icon) -> None:
    with i.rotated(-18):
        i.part(poly((4, 66), (32, 60), (34, 80), (8, 86)), WOOD)
        i.part(rrect(30, 62, 94, 10, 3), dark(GUNMETAL, 0.2))
        i.part(rrect(40, 64, 40, 16, 5), WOOD)
        i.part(rrect(44, 44, 44, 14, 6), BLACK)
        i.part(circle(88, 51, 8), (120, 200, 255), width=4)


def bow(i: Icon) -> None:
    i.ctx.new_path()
    i.arc_line(28, 64, 56, -1.1, 1.1, WOOD, 9)
    i.line([(55, 15), (55, 113)], (230, 230, 230), 2)
    i.line([(18, 64), (112, 64)], (190, 150, 100), 5)
    i.part(poly((106, 54), (124, 64), (106, 74)), STEEL, shine=False)
    i.part(poly((18, 64), (8, 54), (14, 64), (8, 74)), RED, shine=False)


def stickymine(i: Icon) -> None:
    mine(i)
    for x in (34, 64, 92):
        i.part(
            curve([(x - 6, 108), (x + 6, 108), (x + 4, 122), (x, 126), (x - 4, 122)]),
            (120, 220, 80),
            width=3,
        )


def fridges(i: Icon) -> None:
    for x in (12, 26, 40):
        i.line([(x, 8), (x, 28)], (200, 220, 255), 4)
    i.part(rrect(40, 10, 62, 108, 8), (235, 240, 245))
    i.line([(40, 50), (102, 50)], OUTLINE, 4, outline=False)
    i.part(rrect(88, 24, 6, 18, 3), STEEL, width=3)
    i.part(rrect(88, 60, 6, 28, 3), STEEL, width=3)


def napalm(i: Icon) -> None:
    i.flame(30, 98, 22)
    i.flame(98, 100, 20)
    i.flame(64, 106, 16)
    with i.rotated(20, 64, 50):
        i.part(ellipse(64, 50, 18, 34), GUNMETAL)
        i.part(poly((50, 16), (78, 16), (64, 30)), BLACK)
        i.part(rrect(46, 50, 36, 8, 2), ORANGE, shine=False)


def piano(i: Icon) -> None:
    i.part(curve([(10, 54), (20, 22), (70, 14), (118, 30), (118, 70), (10, 70)]), BLACK)
    i.part(rrect(10, 66, 108, 22, 3), WHITE)
    for k in range(1, 9):
        x = 10 + k * 12
        i.line([(x, 68), (x, 86)], (120, 120, 120), 1.5, outline=False)
    for k in (1, 2, 4, 5, 6):
        i.part(rrect(6 + k * 12 + 4, 66, 7, 12, 1), BLACK, shine=False, width=2)
    for x in (18, 110):
        i.part(rrect(x - 4, 86, 8, 30, 2), dark(BLACK, 0.1))


ICONS = {
    f.__name__: f
    for f in (
        bazooka,
        homing,
        mortar,
        grenade,
        cluster,
        banana,
        shotgun,
        uzi,
        firepunch,
        baseball,
        dynamite,
        mine,
        airstrike,
        teleport,
        girder,
        rope,
        bungee,
        jetpack,
        blowtorch,
        jackhammer,
        drill,
        lowgravity,
        doubledamage,
        fastwalk,
        lasersight,
        selectworm,
        skipgo,
        surrender,
        parachute,
        sheep,
        cake,
        bunny,
        rocketsheep,
        mole,
        bees,
        kamikaze,
        duck,
        blackhole,
        swap,
        disco,
        gravity,
        balloon,
        magnet,
        wand,
        confetti,
        molotov,
        gasgrenade,
        minigun,
        sniper,
        bow,
        stickymine,
        fridges,
        napalm,
        piano,
    )
}


def main() -> None:
    names = sys.argv[1:] or list(ICONS)
    for name in names:
        icon = Icon()
        ICONS[name](icon)
        icon.save(name)
    print(f"{len(names)} Icons nach {OUT_DIR}")


if __name__ == "__main__":
    main()
