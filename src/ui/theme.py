"""Colours, typefaces and timings shared by every screen (plan 3, B.2)."""

from dataclasses import dataclass

from src.settings import COLOR_ACCENT, COLOR_PRIMARY

Color = tuple[int, int, int]

CHALK: Color = (238, 241, 245)  # selected text
STONE: Color = (204, 210, 222)  # normal text
MUTED: Color = (141, 151, 171)  # hints, sublines
MUTED_ITEM: Color = (176, 184, 200)  # small entries
HEADING: Color = (150, 196, 108)  # the grass green of the logo, toned down
DISABLED: Color = (110, 116, 130)
PANEL: Color = (14, 19, 33)  # the dark side panel


@dataclass(frozen=True)
class Theme:
    panel: Color = PANEL
    field: Color = (30, 38, 58)  # background of focused rows, switches, sliders
    field_edge: Color = (62, 76, 108)
    text: Color = STONE
    focus: Color = CHALK
    muted: Color = MUTED
    disabled: Color = DISABLED
    heading: Color = HEADING
    accent: Color = COLOR_PRIMARY
    danger: Color = COLOR_ACCENT
    title_face: str = "logo"
    item_face: str = "menu"
    body_face: str = "body"
    left: int = 92  # x of the text column; the reticle cursor sits left of it
    top: int = 150  # y where the content starts below the title
    column: int = 560  # width of the content column
    row: int = 40  # height of one row
    radius: int = 8
    anim: float = 0.18  # seconds for hover, gliding and transitions


THEME = Theme()
