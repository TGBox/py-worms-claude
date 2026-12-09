"""Options screen: effects, sound, HUD size, colours and other comfort settings."""

from src.options import get_options, save_options
from src.scenes.ui import ListMenuScene, MenuItem, field_items
from src.settings import COLOR_MUTED


class OptionsScene(ListMenuScene):
    title = "Optionen"
    footer = ("Links/Rechts: ändern  ·  Änderungen werden sofort gespeichert  ·  ESC: zurück",)

    def __init__(self) -> None:
        super().__init__()
        self.options = get_options()

    def back(self) -> None:
        from src.scenes.menu import MainMenuScene

        self.next_scene = MainMenuScene()

    def items(self) -> list[MenuItem]:
        items = field_items(self.options, lambda: save_options(self.options))
        keys = MenuItem(lambda: "Tastenbelegung", lambda _d: self._keys())
        return [*items, keys, MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED)]

    def _keys(self) -> None:
        from src.scenes.keybind_scene import KeyBindScene

        self.next_scene = KeyBindScene()
