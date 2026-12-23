"""Scheme editor (plan 4.2): every option of a game scheme on tabs, generated from metadata."""

import dataclasses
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
from src.scenes.ui import format_value, step_value
from src.ui.fields import field_widget
from src.ui.scene import UiScene
from src.ui.widgets import Button, Choice, Heading, Stepper, TextInput, Toggle, Value, Widget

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
NAME_WIDTH = 236
CELL_WIDTH = 90
WEAPON_COLUMNS = (
    ("ammo", "Munition"),
    ("delay", "ab Runde"),
    ("crate_weight", "Kiste"),
    ("power", "Stärke"),
)


class SchemeEditorScene(UiScene):
    """Every option of a game scheme on tabs; weapons as a table (plan 3, 20.3)."""

    title = "Schema-Editor"
    tabs = tuple(name for name, _ in TABS)
    footer = ("Tab: Reiter  ·  Pfeile: wählen und ändern  ·  Q/E: Spalte  ·  ESC: zurück",)

    def __init__(
        self, scheme_name: str = "Standard", on_close: Callable[[str], Scene] | None = None
    ):
        super().__init__()
        self.scheme = load_scheme_by_name(scheme_name)
        self.on_close = on_close
        self.dirty = False

    @property
    def subtitle(self) -> str:  # type: ignore[override]
        return f"{self.scheme.name}{'  (geändert, noch nicht gespeichert)' if self.dirty else ''}"

    def back(self) -> None:
        if self.on_close is not None:
            self.next_scene = self.on_close(self.scheme.name)
        else:
            from src.scenes.menu import MainMenuScene

            self.next_scene = MainMenuScene()

    def _changed(self) -> None:
        self.dirty = True

    def build(self) -> list[Widget]:
        name, group = TABS[self.tab]
        if name == "Allgemein":
            return self._general()
        if name == "Waffen":
            return self._weapons()
        assert group is not None
        return group_widgets(getattr(self.scheme, group), self._changed)

    # -------------------------------------------------------------- general
    def _general(self) -> list[Widget]:
        names = list(list_schemes())

        def load(name: str) -> None:
            self.scheme = load_scheme_by_name(name)
            self.dirty = False

        def rename(value: str) -> None:
            if value:
                self.scheme.name = value
                self.dirty = True

        return [
            Choice(
                "Schema laden",
                "Links/Rechts: anderes Schema laden (ungespeicherte Änderungen gehen verloren)",
                "load",
                options=[(n, n) for n in names]
                + ([] if self.scheme.name in names else [(self.scheme.name, self.scheme.name)]),
                get=lambda: self.scheme.name,
                set=load,
            ),
            TextInput(
                "Name",
                "Enter: Namen eingeben",
                "name",
                get=lambda: self.scheme.name,
                set=rename,
                max_length=32,
            ),
            Button("Speichern", "", "save", span=200, primary=True, action=self._save),
            Button("Duplizieren", "", "duplicate", span=200, action=self._duplicate),
            Button(
                "Auf Standard", "Alle Werte zurücksetzen", "reset", span=200, action=self._reset
            ),
            Button("Zurück", "", "back", action=self.back),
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
    def _weapons(self) -> list[Widget]:
        meta = {f.name: dict(f.metadata) for f in dataclasses.fields(WeaponOptions)}
        widgets: list[Widget] = [Value("Waffe", span=NAME_WIDTH, height=30, center=True)]
        widgets += [
            Value(title, span=CELL_WIDTH, height=30, center=True) for _key, title in WEAPON_COLUMNS
        ]
        for weapon in all_weapons():
            options = self.scheme.weapon(weapon.key)
            widgets.append(Value(weapon.name, span=NAME_WIDTH, height=32))
            for key, title in WEAPON_COLUMNS:

                def step(direction: int, options: WeaponOptions = options, key: str = key) -> None:
                    setattr(options, key, step_value(getattr(options, key), meta[key], direction))
                    self.dirty = True

                def fmt(value: object, key: str = key) -> str:
                    if key == "ammo" and isinstance(value, int) and value < 0:
                        return "unbegr."
                    return format_value(value, meta[key])

                widgets.append(
                    Stepper(
                        "",
                        f"{weapon.name}: {title}  ·  Links/Rechts ändern, Q/E Spalte",
                        f"{weapon.key}.{key}",
                        get=lambda options=options, key=key: getattr(options, key),
                        step=step,
                        fmt=fmt,
                    )
                )
        return widgets

    def extra_key(self, key: int) -> None:
        if TABS[self.tab][0] == "Waffen" and key in (pygame.K_q, pygame.K_e):
            self.form.move("left" if key == pygame.K_q else "right")


def group_widgets(group: object, on_change: Callable[[], None]) -> list[Widget]:
    """Widgets for one option group of the scheme: lists of keys become switches."""
    widgets: list[Widget] = []
    for f in dataclasses.fields(group):  # type: ignore[arg-type]
        meta = dict(f.metadata)
        multi = meta.get("multi")
        if not multi:
            widgets.append(field_widget(group, f.name, on_change, meta.get("hint", "")))
            continue
        widgets.append(Heading(meta.get("label", f.name)))
        for key, name in multi.items():

            def toggle(on: bool, f: dataclasses.Field = f, key: str = key) -> None:  # type: ignore[type-arg]
                values = [v for v in getattr(group, f.name) if v != key]
                setattr(group, f.name, values + [key] if on else values)
                on_change()

            widgets.append(
                Toggle(
                    name,
                    "",
                    f"{f.name}.{key}",
                    get=lambda f=f, key=key: key in getattr(group, f.name),
                    set=toggle,
                )
            )
    return widgets
