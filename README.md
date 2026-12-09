# py-worms-claude

Ein Worms-Klon in Python: rundenbasierte Artillerie-Schlachten auf zerstörbarem Pixel-Terrain.

## Framework

Entwickelt mit **Pygame-ce (Community Edition)**. Die komplette Spiellogik (`src/core/`) ist reines
Python ohne pygame und dadurch headless testbar.

Die rechenintensiven Physikschleifen gibt es zusätzlich als optionalen **Rust-Kernel** (`native/`,
ADR-0008). Er ist bitgleich zur Python-Fassung und macht Frames im Schnitt etwa 9× schneller, die
KI-Planung 8–10×. Ohne Rust läuft alles unverändert in Python. Welches Backend aktiv ist, zeigt das
Hauptmenü („Physik: Rust“ / „Physik: Python“).

## Features

- 2–4 Teams mit je 1–6 Würmern, jedes Team wahlweise **Mensch** (Hotseat) oder **KI**
- Zerstörbares Terrain: **zufällig generierte Inseln** (mit Höhlen und schwebenden Plattformen) oder
  **PNG-Karten** aus `assets/maps/`
- **29 Waffen und Werkzeuge** in acht Kategorien:
  - Artillerie: **Bazooka** (windabhängig), **Lenkrakete** (Ziel per Klick, steuert nach 0,5 s),
    **Mörser** (zerplatzt beim Aufschlag), **Granate**, **Splittergranate**, **Fruchtbombe**
  - Gewehre: **Schrotflinte** (2 Schüsse pro Zug), **Uzi** (Feuerstoß aus 10 Kugeln)
  - Nahkampf: **Feuerfaust** (schleudert nach oben), **Baseballschläger** (in Zielrichtung)
  - Gelegt: **Dynamit** (5-s-Zünder), **Mine** (scharf nach 1,5 s)
  - Luft: **Luftschlag**
  - Werkzeuge: **Teleporter**, **Brückenteil** (drehbar, unzerstörbar), **Fallschirm** (beendet den
    Zug nicht), **Enterseil** (pendeln, ein-/ausholen, neu anheften, am Seil schießen),
    **Bungee**, **Jetpack** (Treibstoff), **Lötlampe**, **Presslufthammer**, **Bohrer**
  - Zug-Modifikatoren: **Wenig Schwerkraft**, **Doppelschaden**, **Schnell laufen**,
    **Lasersicht**, **Wurm wählen**, **Zug aussetzen**, **Kapitulieren**
- Granaten-Zünder 1–5 s und Abprallstärke wählbar
- **Waffenmenü** als Raster nach Kategorien mit gezeichneten Icons, Munition und Verfügbarkeit
  („ab R2“), bedienbar mit Maus, Pfeiltasten und F1–F8
- **Objekte auf der Karte:** Minen (Zünder, Blindgänger möglich) und Ölfässer, die explodieren und
  brennende Flächen hinterlassen. Fässer und Minen lösen sich gegenseitig aus (**Kettenreaktionen**,
  Anzeige „3er-Kette!“)
- **Kisten** fallen am Fallschirm zwischen den Zügen: Waffen, Werkzeuge, Gesundheit oder eine Falle.
  Einsammeln durch Berührung, Anzeige „+1 Mörser“
- Wind, Fallschaden, Tod im Wasser, Rückstoß durch Explosionen, Rundentimer (45 s) und Rückzugszeit (3 s)
- KI simuliert Flugbahnen mit derselben Physik wie das Spiel und wählt den Schuss mit dem besten
  Schaden-Nutzen-Verhältnis (inkl. Wind, Abprallen, Eigenschaden und Fässern in der Nähe). Sie nutzt
  alle Waffen außer den Werkzeugen, läuft für Nahkampf und Dynamit an Gegner heran und flieht danach.
  Die Stufe Experte teleportiert sich auf Kisten oder fliegt mit dem Jetpack heran, wenn kein Schuss
  lohnt
- Kamera folgt Würmern und Geschossen, virtuelle Auflösung 1280×720 mit Letterboxing
- **Drei Sprungarten**: Vorwärtssprung, Hochsprung und Rückwärtssalto
- **Lebendige Würmer**: prozedurale Kriech-Animation aus Körpersegmenten, Blinzeln, Atmen,
  Gesichtsausdrücke (ängstlich bei naher Gefahr, verletzt, jubelnd), Waffe in der Hand beim Zielen
- **Wurm-Kollision** (im Schema): Würmer gehen durcheinander hindurch, blockieren sich oder werden
  überkrochen (Standard). Wer auf einem Wurm landet, rutscht ab
- KI läuft und springt zu besseren Schusspositionen
- **Hauptmenü** mit „Schnelles Spiel“ (Mensch gegen KI) und „Battle einrichten“ (Teams, Karte, Schema)
- **Spielschemata** (JSON): Zugzeit, Rückzug, Würmer, Gesundheit, Fallschaden, Wasserspiegel, Wind,
  Schwerkraft, Sprungkraft, Wurm-Kollision, Minen und Fässer beim Start (Zünder,
  Blindgänger-Chance), Kisten (Chance, Höchstzahl, Gewichte, Gesundheit, Fallen) sowie Munition,
  Verzögerung, Stärke und Kisten-Gewicht pro Waffe. Mitgeliefert: „Standard“, „Schnell“
- **Schema-Editor** mit allen Optionen auf Reitern; Vorlagen Standard, Schnell, Profi, Chaos,
  Festung, Nur Werkzeuge
- **Sudden Death** (Wasser steigt, alle auf 1 HP, beides, Unentschieden), **Umweltgefahren**
  (Wasseranstieg, Blitze, Meteore, Windböen), **Party-Regeln** (z. B. „Nur Nahkampf“,
  „Kistenregen“, „Glatteis“), **Bauphase**
- **Terrain-Themen** Erde, Eis (rutschig), Mond (wenig Schwerkraft), Lava, Süßigkeiten;
  Generator-Regler (Inseln, Höhlen, Plattformen, Rauheit), Kartenstil Festung, unzerstörbares
  Terrain
- **Karten-Codes** wie `INSEL-4821-SCHNELL-K`: Karte + Schema teilen ohne Datei
- **Hotseat-Übergabe** („Team Blau ist dran – Bereit?“) und freie Wurmwahl (Taste C)
- **Teams** mit Namen, Farbe, Fahne, Hüten, Grabstein, Lieblings-Superwaffe, Sprachpaket
  (Sprechblasen), Siegestanz und Statistik; sechs Beispielteams
- **KI-Stufen** Anfänger bis Experte und **Persönlichkeiten** (Pyromane, Feigling, Rächer,
  Draufgänger, Sammler); Würmer merken sich, wer sie verletzt hat
- **Handicap** pro Team (Gesundheit, Zugzeit, Bonus-Superwaffe) und **12 Erfolge**
- **Fernpartien per Datei:** Zug machen, `.wurmzug`-Datei verschicken, der Gegner spielt weiter –
  ohne Server
- **Spielgefühl:** Bildschirmwackeln, Trefferstopp, Erdbrocken, Wellen; Zug-Bilanz nach jedem Zug;
  Optionen für Effekte, HUD und Tastenbelegung
- **Balance-Labor:** `uv run tournament` spielt KI-Partien ohne Grafik und wertet jede Waffe aus
- Deterministische Simulation mit festen Zeitschritten, plattformunabhängiger Mathematik und
  Eingabeprotokoll. **F9** speichert die laufende Partie zum Nachspielen

## Steuerung

| Taste | Aktion |
| --- | --- |
| ← / → (A / D) | Laufen |
| ↑ / ↓ (W / S) | Zielen |
| Enter | Vorwärtssprung |
| Rücktaste | Hochsprung |
| Enter oder Rücktaste 2× schnell | Rückwärtssalto |
| Tab oder Rechtsklick | Waffenmenü öffnen/schließen (Pfeile + Enter oder Mausklick) |
| F1–F8 | Waffe der Kategorie wählen, erneut drücken für die nächste |
| 1–5 | Zünder in Sekunden (Granaten) |
| + / − | Abprallen hoch / niedrig |
| Q / E oder Mausrad | Brückenteil drehen |
| Am Seil / mit Jetpack | Links/Rechts schaukeln bzw. steuern, Hoch/Runter Seil ein-/ausholen bzw. Schub, Springen lässt das Seil los |
| C | Wurm wählen (wenn das Schema freie Wahl erlaubt) |
| F9 | Partie speichern (zum Nachspielen und für Fehlerberichte) |
| Leertaste | Artillerie: halten zum Laden, loslassen zum Werfen · sonst: schießen/benutzen |
| Linksklick | Ziel wählen (Luftschlag, Teleporter, Brückenteil, Ziel der Lenkrakete) |
| Rechte Maustaste ziehen | Kamera verschieben |
| P | Pause |
| ESC | Zurück zum Menü (im Menü: Beenden) |
| F11 | Vollbild umschalten |

## Eigene Spielschemata

Schemata liegen als JSON-Dateien in `assets/schemes/` (mitgeliefert) und im Nutzerdatenordner
(`%APPDATA%\py-worms-claude\schemes\` unter Windows, sonst `~/.local/share/py-worms-claude/schemes/`).
Am einfachsten kopierst du `assets/schemes/standard.json` dorthin, änderst `name` und die Werte.
Das Schema erscheint dann unter „Battle einrichten“. Fehlende Felder bekommen Standardwerte.

Die Tastenbelegung lässt sich in `settings.json` im selben Ordner anpassen
(`{"version": 1, "controls": {"jump": ["return"], ...}}`, Tastennamen wie in pygame).

## Eigene Karten

Lege eine PNG-Datei in `assets/maps/`. Nicht-transparente Pixel sind fester Boden, transparente Pixel
sind Luft. Die Karte wird auf 2000×1000 Pixel skaliert, das Wasser beginnt bei y = 930. Die Farben
des Bildes werden als Terrain-Textur verwendet. Die Karte erscheint automatisch im Menü.

## Schnellstart

Voraussetzung: [uv](https://docs.astral.sh/uv/)

```bash
# Abhängigkeiten synchronisieren
uv sync

# Optional: Rust-Physik-Kernel bauen (braucht Rust, unter Windows plus „Build Tools for Visual Studio“)
uv run build-native

# Spiel starten
uv run main

# Tests ausführen
uv run test

# Code formatieren & prüfen
uv run format
uv run lint

# Standalone-Executable bauen (PyInstaller)
uv run build
```

## Projektstruktur

```text
py-worms-claude/
├── assets/
│   ├── audio/          # Sound-Effekte und Musik (derzeit ungenutzt)
│   ├── maps/           # PNG-Karten (Doppelinsel, Canyon)
│   ├── schemes/        # Spielschemata (Standard, Schnell)
│   └── sprites/        # Texturen, Sprites und Grafiken
├── docs/               # Implementierungsplan und Architekturentscheidungen (ADRs)
├── native/             # Rust-Kernel für die Physik (C-ABI, über ctypes geladen)
├── src/
│   ├── core/           # Reine Spiellogik ohne pygame
│   │   ├── constants.py   # Feste Simulationskonstanten
│   │   ├── scheme.py      # Spielschema (alle einstellbaren Regeln)
│   │   ├── rng.py         # Benannte, deterministische Zufallsströme
│   │   ├── events.py      # Typisierte Ereignisse + Ereignisbus
│   │   ├── persistence.py # Datenordner, versioniertes JSON, Migrationen
│   │   ├── physics.py     # Körper-Basis, Raster-Abfragen
│   │   ├── native.py      # Lädt den Rust-Kernel, Fallback auf Python
│   │   ├── geometry.py    # Gemeinsame Geometrietabellen (Python und Rust)
│   │   ├── terrain.py     # Zerstörbares Pixel-Terrain
│   │   ├── mapgen.py      # Prozeduraler Insel-Generator
│   │   ├── entities.py    # Würmer, Geschosse, Minen/Fässer/Kisten, Feuer
│   │   ├── crates.py      # Kisteninhalte (gewichtete Ziehung)
│   │   ├── weapons/       # Waffen-Register, Verhaltensbausteine, Katalog
│   │   ├── world.py       # Bewegung, Explosionen, Kettenreaktionen, Objekte, Feuer
│   │   ├── match.py       # Rundenablauf, Teams, Sieg, Eingabeprotokoll, Replay
│   │   └── ai.py          # KI-Gegner
│   ├── render/         # pygame-Darstellung (Terrain, Welt, Wurm-Animation, Waffen-Icons, Waffenmenü, HUD, Effekte, Kamera)
│   ├── scenes/         # Hauptmenü, Battle-Setup und Spielszene
│   ├── maps.py         # Karten laden (Zufall oder PNG)
│   ├── controls.py     # Aktions-Mapping und Tastenbelegung
│   ├── jump_input.py   # Doppeltipp-Erkennung für den Rückwärtssalto
│   ├── main.py         # Game-Loop, Fenster, Letterboxing
│   ├── settings.py     # Darstellung: Auflösung, Farben, Team-Vorgaben
│   ├── tools.py        # Format & Lint Helfer
│   └── build.py        # PyInstaller Build-Skript
└── tests/
    ├── test_core.py        # Logik-Tests (Terrain, Physik, Waffen, Runden, KI)
    ├── test_foundation.py  # Schema, Ereignisse, Register, Persistenz, Determinismus
    ├── test_performance.py # Leistungsbudget der Simulation
    ├── test_movement.py    # Sprünge, Wurm-Zustände, Kollisionsmodi, KI-Bewegung
    ├── test_native.py      # Parität Rust-Kernel ↔ Python (bitgenau)
    ├── test_weapons.py     # Waffen-Welle 1: ein Logiktest pro Waffe, Zünder, Werkzeuge
    ├── test_ai_weapons.py  # KI mit den neuen Waffen, Rückzug, Waffenvielfalt
    ├── test_objects.py     # Minen, Fässer, Feuer, Kisten, Kettenreaktionen, Platzierung
    ├── test_tools.py       # Enterseil, Bungee, Jetpack, Graben, Zug-Modifikatoren, KI-Werkzeuge
    ├── test_smoke.py   # Headless-Tests der kompletten pygame-Anwendung
    └── test_game.py    # Einstellungen
```
