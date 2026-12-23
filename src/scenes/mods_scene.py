"""Workshop screen "Mods" (plan 2, phase 14.5): switch mods on and off, see their problems."""

import os
import subprocess
import sys
from pathlib import Path

from src.core import mods
from src.scenes.ui import MenuItem
from src.settings import COLOR_ACCENT, COLOR_MUTED, COLOR_TEXT
from src.ui.items import ItemsScene
from src.ui.widgets import Button, Note, Toggle, Widget


def open_folder(path: Path) -> bool:
    """Show a folder in the system file manager; False if that is not possible here."""
    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except (OSError, AttributeError):
        return False
    return True


class ModsScene(ItemsScene):
    title = "Mods"
    footer = (
        "Enter/Links/Rechts: an/aus  ·  Mods sind nur Daten, kein Programmcode  ·  ESC: zurück",
        "Partien, Wiederholungen und Fernpartien laufen nur mit genau denselben Mods.",
    )

    def __init__(self) -> None:
        super().__init__()
        self.available = mods.discover()
        self.active = set(mods.load_active_ids())

    @property
    def subtitle(self) -> str:  # type: ignore[override]
        count = len(self.active & {m.id for m in self.available})
        fingerprint = mods.fingerprint() or "–"
        return f"{count} aktiv · Fingerabdruck {fingerprint} · Ordner: {mods.user_mods_dir()}"

    def back(self) -> None:
        from src.scenes.menu import MainMenuScene

        self.next_scene = MainMenuScene()

    def build(self) -> list[Widget]:
        """A switch per mod, its weapons or problems below it."""
        widgets: list[Widget] = []
        for mod in self.available:
            origin = "  ·  Beispiel" if mod.bundled else ""
            widgets.append(
                Toggle(
                    mod.label,
                    "  ·  ".join(mod.errors[:2]) if mod.errors else "Enter: an/aus",
                    f"mod.{mod.id}",
                    enabled=bool(mod.weapons),
                    get=lambda mod=mod: mod.id in self.active,
                    set=lambda _on, mod=mod: self.toggle(mod),
                )
            )
            detail = ", ".join(w.name for w in mod.weapons) or "keine Waffen"
            problems = f"  ·  {len(mod.errors)} Fehler" if mod.errors else ""
            widgets.append(Note(f"{detail}{problems}{origin}"))
        if not self.available:
            widgets.append(Note("Noch keine Mods gefunden. Lege sie in den Mod-Ordner."))
        widgets += [
            Button("Mod-Ordner öffnen", str(mods.user_mods_dir()), "open", action=self._open),
            Button("Zurück", "", "back", action=self.back),
        ]
        return widgets

    def items(self) -> list[MenuItem]:
        items = [self._item(mod) for mod in self.available]
        if not items:
            items.append(MenuItem(lambda: "Noch keine Mods gefunden", lambda _d: None, COLOR_MUTED))
        items.append(MenuItem(lambda: "Mod-Ordner öffnen", lambda _d: self._open()))
        items.append(MenuItem(lambda: "Zurück", lambda _d: self.back(), COLOR_MUTED))
        return items

    def _item(self, mod: mods.Mod) -> MenuItem:
        def label() -> str:
            state = "An " if mod.id in self.active else "Aus"
            weapons = f"{len(mod.weapons)} Waffen"
            problems = f" · {len(mod.errors)} Fehler" if mod.errors else ""
            origin = " · Beispiel" if mod.bundled else ""
            return f"{state} · {mod.label} · {weapons}{problems}{origin}"

        color = COLOR_ACCENT if mod.errors else (COLOR_TEXT if mod.weapons else COLOR_MUTED)
        hint = (
            "  ·  ".join(mod.errors[:2]) if mod.errors else ", ".join(w.name for w in mod.weapons)
        )
        return MenuItem(
            label, lambda _d: self.toggle(mod), color, enabled=bool(mod.weapons), hint=hint
        )

    def toggle(self, mod: mods.Mod) -> None:
        if mod.id in self.active:
            self.active.discard(mod.id)
        else:
            self.active.add(mod.id)
        mods.save_active_ids(sorted(self.active))
        mods.activate(sorted(self.active), self.available)
        state = "aktiviert" if mod.id in self.active else "deaktiviert"
        self.notify(f"{mod.name} {state}")

    def _open(self) -> None:
        if not open_folder(mods.user_mods_dir()):
            self.notify(f"Ordner: {mods.user_mods_dir()}")
