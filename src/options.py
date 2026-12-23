"""Player options stored in settings.json next to the key bindings (see plan B.6)."""

from dataclasses import asdict, dataclass, fields
from typing import Any

from src.core.persistence import data_dir, load_json, save_json
from src.core.scheme import option
from src.display import ASPECT_NAMES, WINDOW_SIZES

EFFECT_LEVELS = ("voll", "reduziert", "aus")
PALETTES = ("standard", "farbenblind-a", "farbenblind-b")
HUD_SCALES = (100, 125, 150)


@dataclass
class Options:
    effects: str = option(
        "voll", "Effekte", choices={"voll": "voll", "reduziert": "reduziert", "aus": "aus"}
    )  # screen shake, hit stop, debris (presentation only)
    volume: float = option(0.7, "Lautstärke", min=0.0, max=1.0, step=0.1)
    hud_scale: int = option(
        100, "HUD-Größe (%)", choices={100: "100 %", 125: "125 %", 150: "150 %"}
    )
    palette: str = option(
        "standard",
        "Teamfarben",
        choices={
            "standard": "Standard",
            "farbenblind-a": "Farbenblind (Rot/Grün)",
            "farbenblind-b": "Farbenblind (Blau/Gelb)",
        },
    )
    team_patterns: bool = option(False, "Team-Muster (Streifen/Punkte)")
    aim_line: bool = option(False, "Ziellinie")
    summary: bool = option(True, "Zug-Bilanz anzeigen")
    spectator_menu: bool = option(True, "KI-Partie im Hauptmenü")
    zoom: float = option(
        1.5, "Kamera-Zoom", choices={1.0: "1,0×", 1.25: "1,25×", 1.5: "1,5×", 2.0: "2,0×"}
    )  # plan 3, 16.3
    mouse_aim: bool = option(True, "Mit der Maus zielen")  # plan 3, 17.1 (C.3.4)
    edge_scroll: bool = option(True, "Kamera am Bildrand verschieben")
    aspect: str = option("auto", "Bildformat", choices=ASPECT_NAMES)  # plan 3, phase 21
    window: str = option("1280x720", "Fenstergröße", choices=WINDOW_SIZES)
    fullscreen: bool = option(False, "Vollbild")

    @property
    def effect_factor(self) -> float:
        return {"voll": 1.0, "reduziert": 0.4, "aus": 0.0}.get(self.effects, 1.0)


_options: Options | None = None


def _path() -> Any:
    return data_dir() / "settings.json"


def get_options() -> Options:
    global _options
    if _options is None:
        _options = Options()
        path = _path()
        if path.is_file():
            try:
                stored = load_json(path).get("options", {})
            except (OSError, ValueError, TypeError):
                stored = {}
            for f in fields(Options):
                if f.name in stored:
                    default = getattr(_options, f.name)
                    try:
                        setattr(_options, f.name, type(default)(stored[f.name]))
                    except (TypeError, ValueError):
                        pass
            _sanitize(_options)
    return _options


def _sanitize(options: Options) -> None:
    if options.effects not in EFFECT_LEVELS:
        options.effects = "voll"
    if options.palette not in PALETTES:
        options.palette = "standard"
    if options.hud_scale not in HUD_SCALES:
        options.hud_scale = 100
    options.volume = max(0.0, min(1.0, options.volume))
    if options.aspect not in ASPECT_NAMES:
        options.aspect = "auto"
    if options.window not in WINDOW_SIZES:
        options.window = "1280x720"


def save_options(options: Options) -> None:
    path = _path()
    data: dict[str, Any] = {"version": 1}
    if path.is_file():
        try:
            data = load_json(path)
        except (OSError, ValueError, TypeError):
            pass
    data["options"] = asdict(options)
    save_json(path, data)


def reset_cache() -> None:
    """Forget the loaded options (tests switch the data folder)."""
    global _options
    _options = None
