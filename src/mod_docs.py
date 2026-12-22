"""Writes docs/mods.md from the parameter rules (plan 2, phase 14.6).

    uv run mod-docs

The parameter tables are generated from `src/core/weapons/params.py`, so the guide always
matches what the game accepts. A test fails when docs/mods.md is out of date.
"""

from pathlib import Path

from src.core import mods
from src.core.weapons import AIKind, AimMode, Category
from src.core.weapons.params import ParamSpec, behaviors_for_mods, param_specs

DOC_PATH = Path(__file__).resolve().parents[1] / "docs" / "mods.md"

INTRO = f"""# Mods: eigene Waffen ohne Programmieren

<!-- Erzeugt mit: uv run mod-docs. Nicht von Hand bearbeiten, die Tabellen kommen aus
     src/core/weapons/params.py. -->

Ein Mod ist ein Ordner mit einer Datei `mod.json` und optional PNG-Icons (128 × 128). Mods
kombinieren nur vorhandene Verhalten mit geprüften Werten. Programmcode wird nie geladen.

## Wo liegen Mods?

- Eigene Mods: im Nutzerordner unter `mods/<mod-id>/mod.json`. In der Werkstatt öffnet
  „Mods → Mod-Ordner öffnen“ den Ordner.
- Beispiel zum Abschauen: `assets/mods/beispiel-feuerwerk/` (im Spiel zunächst aus).
- In der Werkstatt unter „Mods“ schaltest du Mods an und aus. Fehler stehen dort pro Waffe.

## Wichtig für gemeinsame Partien

Wiederholungen, Zugdateien und LAN-Partien speichern einen Fingerabdruck der aktiven Mods.
Eine Partie startet nur, wenn bei allen genau dieselben Mods in genau derselben Version aktiv
sind. Sonst erscheint eine Meldung mit den nötigen Mods.

## Aufbau von mod.json

```json
{{
  "format": {mods.MOD_FORMAT},
  "id": "feuerwerk",
  "name": "Feuerwerk-Paket",
  "version": "1.0.0",
  "author": "Dein Name",
  "weapons": [
    {{
      "key": "rakete",
      "name": "Silvesterrakete",
      "category": "Verrückt",
      "aim": "charged",
      "behavior": "cluster",
      "params": {{"radius": 24, "damage": 20, "children": 6, "child_damage": 10}},
      "ai": {{"kind": "simulate"}},
      "icon": "rakete.png",
      "ammo": 2,
      "delay": 1,
      "crate_weight": 2
    }}
  ]
}}
```

| Feld | Bedeutung |
| --- | --- |
| `format` | immer {mods.MOD_FORMAT} |
| `id` | Mod-Kennung: a-z, 0-9 und `-`, höchstens 32 Zeichen |
| `name`, `version`, `author` | Anzeige in der Werkstatt |
| `weapons[].key` | Waffen-Kennung im Mod: a-z, 0-9, `_` und `-`. Im Spiel heißt die Waffe `mod.<id>.<key>`, eingebaute Waffen kann ein Mod nicht ersetzen |
| `weapons[].name` | Anzeigename im Waffenmenü |
| `weapons[].category` | {", ".join(c.value for c in Category)} |
| `weapons[].aim` | {", ".join(f"`{a.value}`" for a in AimMode)} |
| `weapons[].behavior` | eines der Verhalten unten |
| `weapons[].params` | Werte des Verhaltens (Tabellen unten) |
| `weapons[].ai` | optional: `{{"kind": "…", "reserve": false}}`, kind eins von {", ".join(f"`{k.value}`" for k in AIKind if k != AIKind.SPECIAL)}. Ohne `ai` nutzt die KI die Waffe nie |
| `weapons[].icon` | optional: PNG-Datei im Mod-Ordner |
| `weapons[].ammo` | Munition -1 (unbegrenzt) bis {mods.MAX_AMMO} |
| `weapons[].delay` | verfügbar ab Runde 0 bis {mods.MAX_DELAY} |
| `weapons[].crate_weight` | Häufigkeit in Kisten 0 bis {mods.MAX_CRATE_WEIGHT} |
| `weapons[].description` | optional: ein Satz fürs Waffenmenü, höchstens {mods.MAX_DESCRIPTION} Zeichen |
| `weapons[].shots` | Schüsse pro Zug 1 bis 5 (Standard 1) |
| `weapons[].ends_turn` | beendet den Zug (Standard ja) |

## Verhalten und erlaubte Werte

Die Bereiche ergeben sich aus den eingebauten Waffen: von 0 bis zum Dreifachen des größten
eingebauten Werts. Texte müssen einer der eingebauten Werte sein.
"""


def _rows(specs: dict[str, ParamSpec], prefix: str = "") -> list[str]:
    rows = []
    nested = []
    for key, spec in specs.items():
        rows.append(f"| `{prefix}{key}` | {spec.describe()} |")
        if spec.kind is dict:
            nested.append((key, spec))
    for key, spec in nested:
        rows += _rows(spec.nested, f"{prefix}{key}.")
    return rows


def render() -> str:
    parts = [INTRO]
    for behavior in behaviors_for_mods():
        parts.append(f"\n### `{behavior}`\n\n| Parameter | Erlaubt |\n| --- | --- |")
        parts.append("\n".join(_rows(param_specs(behavior))))
    return "\n".join(parts).rstrip() + "\n"


def main() -> None:
    DOC_PATH.write_text(render(), encoding="utf-8")
    print(f"Geschrieben: {DOC_PATH}")


if __name__ == "__main__":
    main()
