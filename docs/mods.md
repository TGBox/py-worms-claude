# Mods: eigene Waffen ohne Programmieren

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
{
  "format": 1,
  "id": "feuerwerk",
  "name": "Feuerwerk-Paket",
  "version": "1.0.0",
  "author": "Dein Name",
  "weapons": [
    {
      "key": "rakete",
      "name": "Silvesterrakete",
      "category": "Verrückt",
      "aim": "charged",
      "behavior": "cluster",
      "params": {"radius": 24, "damage": 20, "children": 6, "child_damage": 10},
      "ai": {"kind": "simulate"},
      "icon": "rakete.png",
      "ammo": 2,
      "delay": 1,
      "crate_weight": 2
    }
  ]
}
```

| Feld | Bedeutung |
| --- | --- |
| `format` | immer 1 |
| `id` | Mod-Kennung: a-z, 0-9 und `-`, höchstens 32 Zeichen |
| `name`, `version`, `author` | Anzeige in der Werkstatt |
| `weapons[].key` | Waffen-Kennung im Mod: a-z, 0-9, `_` und `-`. Im Spiel heißt die Waffe `mod.<id>.<key>`, eingebaute Waffen kann ein Mod nicht ersetzen |
| `weapons[].name` | Anzeigename im Waffenmenü |
| `weapons[].category` | Artillerie, Gewehre, Nahkampf, Gelegt, Luft, Tiere, Verrückt, Werkzeuge |
| `weapons[].aim` | `charged`, `angle`, `target_point`, `none` |
| `weapons[].behavior` | eines der Verhalten unten |
| `weapons[].params` | Werte des Verhaltens (Tabellen unten) |
| `weapons[].ai` | optional: `{"kind": "…", "reserve": false}`, kind eins von `simulate`, `direct`, `target_point`, `melee`, `placed`, `homing`, `walker`, `reposition`, `modifier`. Ohne `ai` nutzt die KI die Waffe nie |
| `weapons[].icon` | optional: PNG-Datei im Mod-Ordner |
| `weapons[].ammo` | Munition -1 (unbegrenzt) bis 9 |
| `weapons[].delay` | verfügbar ab Runde 0 bis 20 |
| `weapons[].crate_weight` | Häufigkeit in Kisten 0 bis 20 |
| `weapons[].description` | optional: ein Satz fürs Waffenmenü, höchstens 160 Zeichen |
| `weapons[].shots` | Schüsse pro Zug 1 bis 5 (Standard 1) |
| `weapons[].ends_turn` | beendet den Zug (Standard ja) |

## Verhalten und erlaubte Werte

Die Bereiche ergeben sich aus den eingebauten Waffen: von 0 bis zum Dreifachen des größten
eingebauten Werts. Texte müssen einer der eingebauten Werte sein.


### `actor`

| Parameter | Erlaubt |
| --- | --- |
| `actor` | Objekt (siehe unten) |
| `ai_damage` | Ganzzahl 0 bis 180 |
| `ai_radius` | Ganzzahl 0 bis 36 |
| `damage` | Ganzzahl 0 bis 225 |
| `radius` | Ganzzahl 0 bis 210 |
| `range` | Ganzzahl 0 bis 2700 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |
| `actor.blast` | Ganzzahl 0 bis 210 |
| `actor.blasts` | Ganzzahl 0 bis 15 |
| `actor.controllable` | ja/nein |
| `actor.count` | Ganzzahl 0 bis 24 |
| `actor.damage` | Ganzzahl 0 bis 225 |
| `actor.factor` | Zahl 0 bis 1,8 |
| `actor.fuel` | Zahl 0 bis 15 |
| `actor.hop` | ja/nein |
| `actor.jump` | Ganzzahl 0 bis 990 |
| `actor.kind` | eins von: `balloon`, `bee`, `flier`, `gravity`, `kamikaze`, `mole`, `piano`, `walker` |
| `actor.life` | Zahl 0 bis 36 |
| `actor.pass_damage` | Ganzzahl 0 bis 60 |
| `actor.radius` | Ganzzahl 0 bis 30 |
| `actor.rise` | Ganzzahl 0 bis 420 |
| `actor.speed` | Ganzzahl 0 bis 1260 |
| `actor.spread` | Zahl 0 bis 0,36 |
| `actor.steerable` | ja/nein |
| `actor.turn` | Zahl 0 bis 13,5 |

### `airstrike`

| Parameter | Erlaubt |
| --- | --- |
| `ai_damage` | Ganzzahl 0 bis 90 |
| `ai_radius` | Ganzzahl 0 bis 108 |
| `damage` | Ganzzahl 0 bis 90 |
| `effect` | eins von: `fire` |
| `fire_speed` | Ganzzahl 0 bis 270 |
| `fires` | Ganzzahl 0 bis 9 |
| `missiles` | Ganzzahl 0 bis 15 |
| `radius` | Ganzzahl 0 bis 102 |
| `spacing` | Ganzzahl 0 bis 90 |
| `wind` | Zahl 0 bis 1,2 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `ballistic`

| Parameter | Erlaubt |
| --- | --- |
| `actor` | Objekt (siehe unten) |
| `adjustable` | ja/nein |
| `ai_damage` | Ganzzahl 0 bis 135 |
| `ai_radius` | Ganzzahl 0 bis 450 |
| `arm` | Zahl 0 bis 3 |
| `bounce` | Zahl 0 bis 2,55 |
| `damage` | Ganzzahl 0 bis 150 |
| `effect` | eins von: `actor`, `arrow`, `confetti`, `fire`, `stick_mine`, `swap` |
| `fires` | Ganzzahl 0 bis 9 |
| `fun` | ja/nein |
| `fuse` | Zahl 0 bis 15 |
| `knockback` | Zahl 0 bis 6,6 |
| `radius` | Ganzzahl 0 bis 210 |
| `wind` | Zahl 0 bis 3 |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |
| `actor.beam_damage` | Ganzzahl 0 bis 12 |
| `actor.blast` | Ganzzahl 0 bis 120 |
| `actor.damage` | Ganzzahl 0 bis 120 |
| `actor.kind` | eins von: `blackhole`, `disco`, `gas`, `magnet` |
| `actor.life` | Zahl 0 bis 15 |
| `actor.pull` | Ganzzahl 0 bis 2700 |
| `actor.radius` | Ganzzahl 0 bis 180 |
| `actor.reach` | Ganzzahl 0 bis 720 |
| `actor.tick_damage` | Ganzzahl 0 bis 12 |

### `bungee`

| Parameter | Erlaubt |
| --- | --- |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `cluster`

| Parameter | Erlaubt |
| --- | --- |
| `adjustable` | ja/nein |
| `ai_damage` | Ganzzahl 0 bis 330 |
| `ai_radius` | Ganzzahl 0 bis 240 |
| `bounce` | Zahl 0 bis 1,5 |
| `child_damage` | Ganzzahl 0 bis 165 |
| `child_radius` | Ganzzahl 0 bis 144 |
| `child_speed` | Ganzzahl 0 bis 840 |
| `child_spread` | Zahl 0 bis 4,8 |
| `children` | Ganzzahl 0 bis 15 |
| `damage` | Ganzzahl 0 bis 210 |
| `fuse` | Zahl 0 bis 9 |
| `radius` | Ganzzahl 0 bis 165 |
| `wind` | Zahl 0 bis 3 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `dig`

| Parameter | Erlaubt |
| --- | --- |
| `tool` | eins von: `bohrer`, `loetlampe`, `presslufthammer` |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `girder`

| Parameter | Erlaubt |
| --- | --- |
| `length` | Ganzzahl 0 bis 210 |
| `thickness` | Ganzzahl 0 bis 21 |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `hitscan`

| Parameter | Erlaubt |
| --- | --- |
| `ai_damage` | Ganzzahl 0 bis 120 |
| `damage` | Ganzzahl 0 bis 132 |
| `radius` | Ganzzahl 0 bis 42 |
| `range` | Ganzzahl 0 bis 4200 |
| `ai_radius` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `homing`

| Parameter | Erlaubt |
| --- | --- |
| `damage` | Ganzzahl 0 bis 120 |
| `radius` | Ganzzahl 0 bis 108 |
| `wind` | Zahl 0 bis 3 |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `jetpack`

| Parameter | Erlaubt |
| --- | --- |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `melee`

| Parameter | Erlaubt |
| --- | --- |
| `angle` | Zahl 0 bis 3,75 |
| `damage` | Ganzzahl 0 bis 90 |
| `impulse` | Ganzzahl 0 bis 1920 |
| `lift` | Ganzzahl 0 bis 900 |
| `reach` | Ganzzahl 0 bis 72 |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `modifier`

| Parameter | Erlaubt |
| --- | --- |
| `mod` | eins von: `doubledamage`, `fastwalk`, `lasersight`, `lowgravity`, `selectworm`, `skip`, `surrender` |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `multi_shot`

| Parameter | Erlaubt |
| --- | --- |
| `ai_damage` | Ganzzahl 0 bis 135 |
| `ai_radius` | Ganzzahl 0 bis 36 |
| `bullets` | Ganzzahl 0 bis 60 |
| `damage` | Ganzzahl 0 bis 18 |
| `knockback` | Zahl 0 bis 0,45 |
| `radius` | Ganzzahl 0 bis 15 |
| `range` | Ganzzahl 0 bis 1800 |
| `spread` | Zahl 0 bis 0,66 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `parachute`

| Parameter | Erlaubt |
| --- | --- |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `placed`

| Parameter | Erlaubt |
| --- | --- |
| `bounce` | Zahl 0 bis 0,3 |
| `damage` | Ganzzahl 0 bis 165 |
| `fuse` | Zahl 0 bis 15 |
| `object` | eins von: `mine` |
| `radius` | Ganzzahl 0 bis 186 |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `rope`

| Parameter | Erlaubt |
| --- | --- |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `teleport`

| Parameter | Erlaubt |
| --- | --- |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |

### `wand`

| Parameter | Erlaubt |
| --- | --- |
| `range` | Ganzzahl 0 bis 900 |
| `ai_radius` | Zahl 0 bis 200 |
| `ai_damage` | Zahl 0 bis 200 |
| `fun` | ja/nein |
| `trail` | eins von: `fire`, `glitter`, `none`, `smoke`, `spark` |
