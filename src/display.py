"""Window and canvas size (plan 3, phase 21): resolution and aspect ratio for wide screens.

The game draws into a canvas that is always 720 pixels high. Its width follows the chosen
aspect ratio, or the window's own ratio ("automatisch"), so a 21:9 screen shows more of the
battlefield instead of black bars. The canvas is then scaled to the window as before.
"""

HEIGHT = 720
MIN_WIDTH = 960  # 4:3
MAX_WIDTH = 2560  # 32:9
ASPECTS: dict[str, float | None] = {
    "auto": None,
    "16:9": 16 / 9,
    "16:10": 16 / 10,
    "21:9": 64 / 27,
    "32:9": 32 / 9,
}
ASPECT_NAMES = {
    "auto": "automatisch (wie Fenster)",
    "16:9": "16:9",
    "16:10": "16:10",
    "21:9": "21:9 (Ultrawide)",
    "32:9": "32:9 (Super-Ultrawide)",
}
WINDOW_SIZES = {
    "1280x720": "1280 × 720",
    "1600x900": "1600 × 900",
    "1920x1080": "1920 × 1080",
    "2560x1080": "2560 × 1080 (21:9)",
    "2560x1440": "2560 × 1440",
    "3440x1440": "3440 × 1440 (21:9)",
    "3840x2160": "3840 × 2160",
}

_size = [1280, HEIGHT]
dirty = False  # the options changed: the game applies the new window and canvas


def parse_window(key: str) -> tuple[int, int]:
    width, _, height = key.partition("x")
    try:
        return (max(640, int(width)), max(360, int(height)))
    except ValueError:
        return (1280, 720)


def canvas_size(window: tuple[int, int], aspect: str) -> tuple[int, int]:
    """Canvas for a window: 720 high, as wide as the aspect ratio (even number of pixels)."""
    ratio = ASPECTS.get(aspect)
    if ratio is None:
        ratio = window[0] / max(1, window[1])
        for preset in (r for r in ASPECTS.values() if r is not None):
            if abs(ratio - preset) / preset < 0.005:  # a scaled-down window keeps its format
                ratio = preset
    width = round(HEIGHT * ratio / 2) * 2
    return (max(MIN_WIDTH, min(MAX_WIDTH, width)), HEIGHT)


def size() -> tuple[int, int]:
    return (_size[0], _size[1])


def width() -> int:
    return _size[0]


def set_size(new: tuple[int, int]) -> None:
    _size[0], _size[1] = new


def request_apply() -> None:
    """Called by the options screen after changing the resolution or aspect ratio."""
    global dirty
    dirty = True
