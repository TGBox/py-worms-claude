"""Options screen (plan 3, 16.7): tabs for graphics, sound, controls and accessibility."""

from src import display
from src.options import get_options, save_options
from src.ui.fields import field_widget
from src.ui.scene import UiScene
from src.ui.widgets import Button, Heading, Note, Slider, Widget

TABS = ("Grafik", "Ton", "Steuerung", "Barrierefreiheit")
HINTS = {
    "effects": "Bildschirmwackeln, Trefferstopp, Partikel und Übergänge",
    "zoom": "Wie nah die Kamera im Spiel ist. Im Spiel: Strg+Mausrad, Bild↑/↓, Z = Übersicht",
    "summary": "Kurze Bilanz nach jedem Zug („Boggy −45 · Kurt ertrunken“)",
    "spectator_menu": "Hinter dem Hauptmenü läuft eine KI-Partie",
    "palette": "Teamfarben, die auch bei Farbenblindheit unterscheidbar sind",
    "team_patterns": "Streifen und Punkte unter Namen und Lebenspunkten",
    "hud_scale": "Größe der Anzeigen im Spiel",
    "aim_line": "Gepunktete Linie in Zielrichtung",
    "mouse_aim": "Maus bewegen zielt, linke Maustaste halten lädt. Die Tasten gehen weiterhin",
    "edge_scroll": "Steht die Maus am Bildrand, schiebt sich die Kamera dorthin",
    "aspect": "Breitbild: „automatisch“ nutzt das ganze Fenster, ohne schwarze Ränder",
    "window": "Größe des Fensters (ohne Vollbild); höchstens so groß wie der Bildschirm",
    "fullscreen": "Auch im Spiel mit F11 umschaltbar",
}


class OptionsScene(UiScene):
    title = "Optionen"
    subtitle = "Änderungen werden sofort gespeichert"
    tabs = TABS
    footer = ("Tab: Reiter  ·  Pfeile: wählen und ändern  ·  ESC: zurück",)

    def __init__(self, tab: str = "Grafik") -> None:
        self.options = get_options()
        super().__init__()
        self.tab = TABS.index(tab) if tab in TABS else 0

    def back(self) -> None:
        from src.scenes.menu import MainMenuScene

        self.next_scene = MainMenuScene()

    def _field(self, name: str) -> Widget:
        return field_widget(self.options, name, self._save, HINTS.get(name, ""))

    def _save(self) -> None:
        save_options(self.options)

    def _display(self) -> None:
        self._save()
        display.request_apply()  # the game applies window and canvas before the next frame

    def _canvas_note(self) -> str:
        width, height = display.size()
        return f"Spielfläche jetzt: {width} × {height} (Höhe immer 720, wird aufs Fenster skaliert)"

    def after_change(self) -> None:
        self.rebuild()  # the note shows the new size

    def build(self) -> list[Widget]:
        tab = TABS[self.tab]
        widgets: list[Widget] = []
        if tab == "Grafik":
            widgets += [Heading("Anzeige")]
            widgets += [
                field_widget(self.options, name, self._display, HINTS[name])
                for name in ("aspect", "window", "fullscreen")
            ]
            widgets += [Note(self._canvas_note())]
            widgets += [Heading("Darstellung")]
            widgets += [self._field(n) for n in ("effects", "zoom", "summary", "spectator_menu")]
        elif tab == "Ton":
            volume = self._field("volume")
            if isinstance(volume, Slider):
                volume.fmt = lambda value: f"{round(value * 100)} %"
            widgets += [Heading("Lautstärke"), volume]
        elif tab == "Steuerung":
            widgets += [
                Heading("Maus"),
                self._field("mouse_aim"),
                self._field("edge_scroll"),
                Heading("Tastatur"),
                Button(
                    "Tastenbelegung",
                    "Jede Aktion auf eine andere Taste legen",
                    "keys",
                    action=self._keys,
                ),
                Heading("Im Spiel"),
                Note("Strg+Mausrad oder Bild↑/Bild↓: zoomen  ·  Z: ganze Karte"),
                Note("Rechtsklick: Waffenmenü  ·  rechte Maustaste ziehen: Kamera"),
            ]
        else:
            widgets += [Heading("Sehen")]
            widgets += [self._field(n) for n in ("palette", "team_patterns", "hud_scale")]
            widgets += [self._field("aim_line")]
        widgets.append(Button("Zurück", "", "back", action=self.back))
        return widgets

    def _keys(self) -> None:
        from src.scenes.keybind_scene import KeyBindScene

        self.next_scene = KeyBindScene()
