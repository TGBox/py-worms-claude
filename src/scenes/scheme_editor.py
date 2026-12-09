"""Scheme editor (plan 4.2): every option of a game scheme on tabs, generated from metadata."""

from collections.abc import Callable

import pygame

from src.core.scheme import (
    GameScheme,
    WeaponOptions,
    bundled_schemes_dir,
    list_schemes,
    load_scheme_by_name,
    save_scheme,
)
from src.core.weapons import all_weapons
from src.scenes.base import Scene
from src.scenes.ui import MenuItem, TabbedMenuScene, field_items, format_value, step_value
from src.settings import COLOR_MUTED, COLOR_PRIMARY

TABS = (
    ("Allgemein", None),
    ("Runden", "turn"),
    ("Würmer", "worms"),
    ("Waffen", None),
    ("Kisten", "crates"),
    ("Objekte", "objects"),
    ("Terrain", "terrain"),
    ("Umwelt", "environment"),
    ("Sudden Death", "sudden_death"),
    ("Regeln", "rules"),
)
WEAPON_COLUMNS = (
    ("ammo", "Munition"),
    ("delay", "ab Runde"),
    ("crate_weight", "Kiste"),
    ("power", "Stärke"),
)


class SchemeEditorScene(TabbedMenuScene):
    title = "Schema-Editor"
    tabs = tuple(name for name, _ in TABS)
    footer = ("Tab: Reiter  ·  Pfeile: wählen/ändern  ·  Q/E: Waffen-Spalte  ·  ESC: zurück",)
    font_size = 30

    def __init__(
        self, scheme_name: str = "Standard", on_close: Callable[[str], Scene] | None = None
    ):
        super().__init__()
        self.scheme = load_scheme_by_name(scheme_name)
        self.on_close = on_close
        self.column = 0
        self.dirty = False

    def back(self) -> None:
        if self.on_close is not None:
            self.next_scene = self.on_close(self.scheme.name)
        else:
            from src.scenes.menu import MainMenuScene

            self.next_scene = MainMenuScene()

    def _changed(self) -> None:
        self.dirty = True

    def items(self) -> list[MenuItem]:
        name, group = TABS[self.tab]
        if name == "Allgemein":
            return self._general_items()
        if name == "Waffen":
            return self._weapon_items()
        assert group is not None
        return field_items(getattr(self.scheme, group), self._changed)

    # -------------------------------------------------------------- general
    def _general_items(self) -> list[MenuItem]:
        names = list(list_schemes())

        def load(direction: int) -> None:
            current = names.index(self.scheme.name) if self.scheme.name in names else 0
            self.scheme = load_scheme_by_name(names[(current + direction) % len(names)])
            self.dirty = False

        def rename(value: str) -> None:
            if value:
                self.scheme.name = value
                self.dirty = True

        return [
            MenuItem(
                lambda: f"Schema: {self.scheme.name}{' *' if self.dirty else ''}",
                load,
                hint="Links/Rechts: anderes Schema laden",
            ),
            MenuItem(
                lambda: f"Name: {self.scheme.name}",
                lambda _d: None,
                text=rename,
                current_text=lambda: self.scheme.name,
                hint="Enter: Namen eingeben",
            ),
            MenuItem(lambda: "Speichern", lambda _d: self._save(), COLOR_PRIMARY),
            MenuItem(lambda: "Duplizieren", lambda _d: self._duplicate()),
            MenuItem(lambda: "Zurücksetzen auf Standard", lambda _d: self._reset()),
            MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED),
        ]

    def _save(self) -> None:
        bundled = list_schemes().get(self.scheme.name)
        if bundled is not None and bundled.parent.resolve() == bundled_schemes_dir().resolve():
            self.scheme.name += " (eigen)"  # never overwrite a bundled scheme
        path = save_scheme(self.scheme)
        self.dirty = False
        self.notify(f"Gespeichert: {path.name}")

    def _duplicate(self) -> None:
        self.scheme = self.scheme.copy()
        self.scheme.name += " Kopie"
        self.dirty = True
        self.notify("Kopie angelegt (noch nicht gespeichert)")

    def _reset(self) -> None:
        self.scheme = GameScheme(name=self.scheme.name)
        self.dirty = True
        self.notify("Alle Werte auf Standard zurückgesetzt")

    # --------------------------------------------------------------- weapons
    def _weapon_items(self) -> list[MenuItem]:
        import dataclasses

        meta = {f.name: dict(f.metadata) for f in dataclasses.fields(WeaponOptions)}
        items = []
        for weapon in all_weapons():
            options = self.scheme.weapon(weapon.key)

            def label(options: WeaponOptions = options, name: str = weapon.name) -> str:
                cells = []
                for index, (key, title) in enumerate(WEAPON_COLUMNS):
                    value = getattr(options, key)
                    text = (
                        "unbegr." if key == "ammo" and value < 0 else format_value(value, meta[key])
                    )
                    cell = f"{title} {text}"
                    cells.append(f"[{cell}]" if index == self.column else cell)
                return f"{name}:  " + "  ·  ".join(cells)

            def change(direction: int, options: WeaponOptions = options) -> None:
                key = WEAPON_COLUMNS[self.column][0]
                setattr(options, key, step_value(getattr(options, key), meta[key], direction))
                self.dirty = True

            items.append(MenuItem(label, change, hint="Q/E: Spalte wechseln"))
        return items

    def extra_key(self, key: int) -> None:
        if TABS[self.tab][0] == "Waffen" and key in (pygame.K_q, pygame.K_e):
            step = -1 if key == pygame.K_q else 1
            self.column = (self.column + step) % len(WEAPON_COLUMNS)
            return
        super().extra_key(key)
