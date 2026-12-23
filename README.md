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
- **Kampagne** mit 4 Kapiteln (Grüne Insel, Eisige Küste, Mondbasis, Lavagrube) zu je 5
  Missionen und einem Bosskampf: Medaillen (Bronze/Silber/Gold), Freischaltungen von Waffen, Hüten
  und Grabsteinen. Dazu **8 Tutorials** mit Hinweisen Schritt für Schritt
- **Karten-Editor** (siehe „Eigene Karten“)
- **Spielmodi** König des Hügels, Kopfgeld und Schatzsuche (im Schema-Editor unter Regeln) und
  eine **tägliche Herausforderung** mit Tagesbestwert
- **Kill-Kamera** mit Zeitlupe, **Wiederholung** der letzten Runde (R) und **GIF-Export** (G, braucht
  Pillow) im Pausen- und Spielende-Bildschirm, **prozeduraler Sound** ohne Audiodateien
- **Gamepad** (Xbox-Layout: A Sprung, B Hochsprung, X Feuer, Y Waffenmenü, Start Pause),
  **Zuschauermodus** hinter dem Hauptmenü (Logo aus Erde und Gras, Fadenkreuz als Auswahl), **Barrierefreiheit**: Farbenblind-Paletten,
  Team-Muster, größeres HUD, Ziellinie
- **54 Waffen und Werkzeuge** in acht Kategorien:
  - Artillerie: **Bazooka** (windabhängig), **Lenkrakete** (Ziel per Klick, steuert nach 0,5 s),
    **Mörser** (zerplatzt beim Aufschlag), **Granate**, **Splittergranate**, **Fruchtbombe**
  - Gewehre: **Schrotflinte** (2 Schüsse pro Zug), **Uzi** (Feuerstoß aus 10 Kugeln)
  - Nahkampf: **Feuerfaust** (schleudert nach oben), **Baseballschläger** (in Zielrichtung)
  - Gelegt: **Dynamit** (5-s-Zünder), **Mine** (scharf nach 1,5 s)
  - Luft: **Luftschlag**
  - Werkzeuge: **Teleporter**, **Brückenteil** (drehbar, unzerstörbar), **Fallschirm** (beendet den
    Zug nicht), **Enterseil** (pendeln, ein-/ausholen, neu anheften, am Seil schießen),
    **Bungee**, **Jetpack** (Treibstoff), **Lötlampe**, **Presslufthammer**, **Bohrer**
  - Tiere: **Sprengschaf**, **Wanderkuchen**, **Hüpf-Häschen** (laufen los, Feuertaste zündet),
    **Raketen-Schaf** (mit Links/Rechts lenkbar), **Maulwurfbombe**, **Bienenschwarm**
  - Verrückt: **Kamikaze**, **Gummiente**, **Schwarzes Loch**, **Tauschgranate**, **Diskokugel**,
    **Gravitationsumkehr**, **Ballonbombe**, **Magnet**, **Verwandlungsstab**, **Konfetti-Bombe**,
    dazu **Molotow**, **Gasgranate**, **Minigun**, **Präzisionsgewehr**, **Bogen**, **Haftmine**,
    **Kühlschrank-Regen**, **Napalmschlag** und **Klavier**. Im Standard-Schema kommen sie aus
    Kisten, im Chaos-Schema gibt es sie von Anfang an. Superwaffen lassen sich im Schema
    abschalten oder auf Kisten beschränken
  - Zug-Modifikatoren: **Wenig Schwerkraft**, **Doppelschaden**, **Schnell laufen**,
    **Lasersicht**, **Wurm wählen**, **Zug aussetzen**, **Kapitulieren**
- Granaten-Zünder 1–5 s und Abprallstärke wählbar
- **Waffenmenü** als Raster nach Kategorien mit gemalten Icons (`assets/icons/`, erzeugt mit
  `scripts/make_icons.py`), Munition und Verfügbarkeit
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
- Kamera folgt Würmern und Geschossen, Leinwand 720 Pixel hoch und so breit wie das Bildformat
- **Drei Sprungarten**: Vorwärtssprung, Hochsprung und Rückwärtssalto
- **Lebendige Würmer**: prozedurale Kriech-Animation aus Körpersegmenten, Blinzeln, Atmen,
  Umschauen, Quetschen und Dehnen bei Sprung und Landung, Staubwölkchen, Schreck beim Fallen,
  weißer Treffer-Blitz und Sterne nach Fallschaden, Gesichtsausdrücke (ängstlich, verletzt,
  jubelnd), Langeweile mit Gähnen und Sonnenbrille nach 8 s ohne Eingabe
- **Waffe in der Hand**: gemaltes Icon, das dem Zielwinkel folgt, Ziehen und Wegstecken,
  Rückstoß und Mündungsfeuer. Ertrinkende Würmer strampeln mit Luftblasen, Tote verschwinden
  in einer Rauchwolke, bevor der Grabstein fällt
- **Explosionen mit Wucht**: Feuerball, Druckwelle, Rauch, der mit dem Wind treibt, Funken,
  Brandspuren am Kraterrand. Flugspuren je Geschoss (Rauch, Funken, Glitzer, Feuer), Staub beim
  Abprallen. Wackeln und kurzes Einfrieren nach Explosionsgröße, gedämpft bei „Effekte
  reduziert“
- **Menüs aus einem Guss**: Battle einrichten mit Teamkarten, Detail-Dialog und Kartenvorschau
  (neu würfeln, Seed festhalten, Karten-Code), Teams als Karten mit Vorschau, Schema-Editor
  mit Waffentabelle, Kampagne als Kapitelpfade mit Medaillen, Tastenbelegung mit markierten
  Doppelbelegungen. Alle Bildschirme gehen mit Tastatur, Maus und Gamepad
- **Breitbild**: Bildformat (automatisch, 16:9, 16:10, 21:9, 32:9), Fenstergröße und Vollbild in
  den Optionen. Auf breiten Bildschirmen zeigt das Spiel mehr Schlachtfeld statt schwarzer Ränder
- **HUD, Pause und Ergebnis**: Zugzeit-Ring, Teamleisten mit einem Punkt je Wurm, Wind mit
  treibenden Partikeln, Pausen-Panel mit Schnelloptionen, Ergebniskarten je Team mit „Wurm der
  Partie“ und Revanche (im LAN durch den Gastgeber)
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
- **LAN-Spiel:** bis zu 4 Rechner im selben Netzwerk, KI-Teams füllen auf. Spiele werden im
  Netzwerk gefunden; wer die Verbindung verliert, kommt wieder rein
- **Spielgefühl:** Bildschirmwackeln, Trefferstopp, Erdbrocken, Wellen; Zug-Bilanz nach jedem Zug;
  Optionen für Effekte, HUD und Tastenbelegung
- **Kamera-Zoom** (Standard 1,5×): Strg+Mausrad oder Bild↑/Bild↓, Z zeigt die ganze Karte. Namen
  und Lebenspunkte bleiben scharf
- **Zielen mit der Maus**, gut sichtbares Fadenkreuz mit Ladering, **Schnellleiste** mit
  angehefteten und zuletzt benutzten Waffen, Waffenmenü mit Beschreibung jeder Waffe
- **Menüs im Stil des Hauptmenüs** mit gleitendem Fadenkreuz, weichen Übergängen und der KI-Partie
  im Hintergrund; Optionen mit Reitern, Schaltern und Reglern
- **Balance-Labor:** `uv run tournament` spielt KI-Partien ohne Grafik (Stufe „schwer“, alle Kerne)
  und wertet jede Waffe aus. Der Stand zu 1.0 steht in `docs/balance/turnier-1.0.md`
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
| Tab oder Rechtsklick | Waffenmenü öffnen/schließen (Pfeile + Enter oder Mausklick). Im Menü: 0 zeigt alle Waffen, F oder Mittelklick heftet an |
| F1–F8 | Waffe der Kategorie wählen, erneut drücken für die nächste |
| 1–5 | Zünder in Sekunden (Granaten) |
| + / − | Abprallen hoch / niedrig |
| Maus bewegen | Zielen (Option „Mit der Maus zielen“, Pfeiltasten gehen weiterhin) |
| Linke Maustaste halten | Laden, loslassen zum Werfen · sonst: schießen/benutzen |
| Mausrad / X | Waffe aus der Schnellleiste wechseln / vorige Waffe |
| Q / E oder Mausrad | Brückenteil drehen |
| Am Seil / mit Jetpack | Links/Rechts schaukeln bzw. steuern, Hoch/Runter Seil ein-/ausholen bzw. Schub, Springen lässt das Seil los |
| C | Wurm wählen (wenn das Schema freie Wahl erlaubt) |
| F9 | Partie speichern (zum Nachspielen und für Fehlerberichte) |
| R / G (in der Pause) | Letzte Runde wiederholen / als GIF speichern (Abkürzungen im Pausenmenü) |
| Leertaste | Artillerie: halten zum Laden, loslassen zum Werfen · sonst: schießen/benutzen |
| Linksklick | Ziel wählen (Luftschlag, Teleporter, Brückenteil, Ziel der Lenkrakete) |
| Rechte Maustaste ziehen | Kamera verschieben |
| Strg+Mausrad / Bild↑ Bild↓ | Kamera heran- und herauszoomen |
| Z | Ganze Karte zeigen und zurück |
| H | Tastenhilfe oben links ein/aus |
| ESC / P | Pause und wieder weiter. Im Pausenmenü: Wiederholung, GIF, Spiel verlassen |
| ESC (in Menüs) | Zurück (im Hauptmenü: Beenden) |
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

Komfortabler geht es im **Karten-Editor** (Hauptmenü). Dort zeichnest du mit Pinsel, Radierer,
Rechteck, Ellipse, Polygon, Füllen und einem Pinsel für unzerstörbares Material. Du setzt
Startpunkte (pro Team oder frei), Minen, Fässer, Kisten und Missionsziele und wählst Thema und
Wasserspiegel. Bis zu 50 Schritte lassen sich mit Strg+Z/Strg+Y rückgängig machen und wiederholen.
„Neue Insel“ (G) startet vom Generator, „Bild importieren“ übernimmt eine eigene Zeichnung.
Strg+S speichert die Karte als Ordner `maps/<name>/` im Nutzerdatenordner (`terrain.png`,
`indestructible.png`, `map.json`, siehe ADR-0005), F5 startet direkt ein Testspiel.

## Im LAN spielen

1. Ein Rechner wählt **LAN-Spiel → Spiel eröffnen**. Teams, Karte und Schema kommen aus
   „Battle einrichten“. Oben steht die eigene Adresse (z. B. `192.168.178.20`).
2. Die anderen wählen **LAN-Spiel**. Das Spiel erscheint nach ein bis zwei Sekunden in der Liste,
   sonst die Adresse unter „Adresse eingeben“ eintippen.
3. Jeder Mitspieler wählt ein freies Team und meldet sich **bereit**. Der Gastgeber kann Teams auch
   selbst verteilen (Links/Rechts). KI-Teams rechnet der Gastgeber.
4. Der Gastgeber startet. Wer am Zug ist, steuert ohne Verzögerung, die anderen schauen live zu.

Gut zu wissen:

- Alle Rechner brauchen dieselbe Spielversion und dieselben Mods. Eigene Karten müssen überall
  liegen, sonst gibt es vor dem Start eine Meldung.
- Windows fragt beim ersten Eröffnen nach der Firewall: „Zugriff zulassen“ für private
  Netzwerke. Benutzt werden TCP 47820 (Spiel) und UDP 47821 (Suche).
- Fällt ein Mitspieler raus, spielt die KI sein Team weiter. Mit demselben Namen kommt er über
  die Liste zurück und steuert ab dem nächsten Zug wieder selbst.
- Laufen die Rechner auseinander („Abweichung“) oder ist der Gastgeber weg, speichert **S** die
  Partie als Zugdatei. Dann geht es unter „Fernpartien“ weiter.
- Ohne zweiten Rechner testen: `uv run net-sim --games 20` spielt Partien mit Gastgeber und zwei
  Mitspielern in einem Prozess (Latenz einstellbar, `--rejoin`, `--tcp`).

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

# Start-Check eines Builds: Menü, dann 20 s KI-Partie, Exit-Code 0 = in Ordnung
uv run main --smoke 20

# Bildergalerie fester Szenen (Menüs, Zielen, Explosion, Waffenmenü …) nach build/screens/
uv run screens --label nachher --sheet
```

## Leistung

`uv run bench` misst ohne Fenster, wie lange ein Bild dauert (Simulation und Grafik getrennt),
und wie lange die KI pro Zug nachdenkt. Szenarien: `standard`, `gedraenge` (8 × 8 Würmer),
`luftschlag` (viele Explosionen) und `ki`. Mit `--out bench.json` entsteht eine JSON-Datei.

```bash
uv run bench --scenario standard --teams 4 --worms 4 --seconds 60 --render
```

Referenzmaschine: Arbeitsrechner mit AMD Ryzen 7 7700X, gemessen am 2026-12-21 in einer Linux-VM
auf diesem Rechner (4 Kerne, Python 3.11, Grafik in eine Fläche ohne Bildschirmausgabe).
Ziel: 95 % der Bilder unter 16,7 ms (60 FPS).

| Szenario | Physik | Bild p50 / p95 (ms) | Simulation p95 (ms) | Grafik p95 (ms) | KI-Zug p50 / max (s) |
| --- | --- | --- | --- | --- | --- |
| standard, 4 × 4 | Rust | 0,76 / 1,81 | 0,99 | 0,94 | – |
| standard, 4 × 4 | Python | 0,77 / 9,23 | 8,14 | 0,97 | – |
| gedraenge, 8 × 8 | Rust | 1,15 / 2,92 | 1,75 | 1,42 | – |
| luftschlag, 4 × 4 | Rust | 1,57 / 2,16 | 0,47 | 1,77 | – |
| ki, 4 × 4 | Rust | – | – | – | 0,079 / 0,156 |
| ki, 4 × 4 | Python | – | – | – | 0,562 / 0,999 |

Das Ziel ist in allen Szenarien erreicht, auch ohne Rust-Kernel. Ohne Kernel denkt die KI etwa
siebenmal länger, das bleibt aber unter einer Sekunde pro Zug.

## Projektstruktur

```text
py-worms-claude/
├── assets/
│   ├── audio/          # Sound-Effekte und Musik (derzeit ungenutzt)
│   ├── fonts/          # Archivo Black (Logo) und Fira Sans (Hauptmenü), beide SIL OFL
│   ├── icons/          # Waffen-Icons (128 × 128 PNG)
│   ├── maps/           # PNG-Karten (Doppelinsel, Canyon) und Karten-Ordner aus dem Editor
│   ├── missions/       # Tutorials (8) und Kampagne (4 Kapitel × 5 Missionen + Boss) als JSON
│   ├── schemes/        # Spielschemata (Standard, Schnell)
│   └── sprites/        # Texturen, Sprites und Grafiken
├── docs/               # Implementierungsplan und Architekturentscheidungen (ADRs)
├── native/             # Rust-Kernel für die Physik (C-ABI, über ctypes geladen)
├── scripts/            # make_icons.py: zeichnet die Waffen-Icons neu (braucht cairocffi)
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
│   │   ├── tools.py       # Enterseil, Bungee, Jetpack, Grabwerkzeuge
│   │   ├── actors.py      # Läufer, Flieger, Bienen, Flächeneffekte (Phase 7)
│   │   ├── impacts.py     # Sonderwirkungen beim Aufschlag (Feuer, Tausch, Haftmine …)
│   │   ├── png.py         # Kleiner PNG-Codec ohne pygame (Kartenformat)
│   │   ├── mapfile.py     # Karten-Ordner: terrain.png, indestructible.png, map.json
│   │   ├── editor.py      # Editor-Dokument: Werkzeuge, Objekte, Rückgängig (50 Schritte)
│   │   ├── missions.py    # Missionen: Ziele, Trigger, Aktionen, Medaillen, Kampagne
│   │   ├── mission_bot.py # Test-Bot, der jede Mission headless löst
│   │   ├── modes.py       # Spielmodi: König des Hügels, Kopfgeld, Schatzsuche
│   │   ├── daily.py       # Tägliche Herausforderung
│   │   ├── world.py       # Bewegung, Explosionen, Kettenreaktionen, Objekte, Feuer
│   │   ├── match.py       # Rundenablauf, Teams, Sieg, Eingabeprotokoll, Replay
│   │   └── ai.py          # KI-Gegner
│   ├── net/            # LAN: Protokoll, Verbindungen, Lockstep, Gastgeber, Client, Suche, net-sim
│   ├── render/         # pygame-Darstellung (Terrain, Welt, Wurm-Animation, Waffen-Icons, Waffenmenü, HUD, Effekte, Kamera)
│   ├── scenes/         # Menüs, Spielszene, Editor, Kampagne, Wiederholung, Zuschauermodus, LAN
│   ├── ui/             # UI-Baukasten: Theme, Widgets, Hintergrund, Übergänge (ADR-0017)
│   ├── audio/          # Klang-Synthesizer und Sound-Player
│   ├── gamepad.py      # Gamepad → Tastenbelegung
│   ├── maps.py         # Karten laden (Zufall oder PNG)
│   ├── controls.py     # Aktions-Mapping und Tastenbelegung
│   ├── jump_input.py   # Doppeltipp-Erkennung für den Rückwärtssalto
│   ├── main.py         # Game-Loop, Fenster, Bildformat (display.py)
│   ├── settings.py     # Darstellung: Auflösung, Farben, Team-Vorgaben
│   ├── tools.py        # Format & Lint Helfer
│   └── build.py        # PyInstaller Build-Skript
└── tests/
    ├── test_core.py        # Logik-Tests (Terrain, Physik, Waffen, Runden, KI)
    ├── test_foundation.py  # Schema, Ereignisse, Register, Persistenz, Determinismus
    ├── test_performance.py # Leistungsbudget der Simulation
    ├── test_movement.py    # Sprünge, Wurm-Zustände, Kollisionsmodi, KI-Bewegung
    ├── test_native.py      # Parität Rust-Kernel ↔ Python (bitgenau)
    ├── test_net.py         # LAN: Protokoll, Sockets, Lobby, Lockstep, Abweichung, Wiederbeitritt
    ├── test_lan_scenes.py  # LAN-Menü, Lobbys und Spielszene ohne Fenster
    ├── test_look.py        # Galerie, Kamera-Zoom, UI-Baukasten, Optionen, Übergänge
    ├── test_weapons.py     # Waffen-Welle 1: ein Logiktest pro Waffe, Zünder, Werkzeuge
    ├── test_ai_weapons.py  # KI mit den neuen Waffen, Rückzug, Waffenvielfalt
    ├── test_objects.py     # Minen, Fässer, Feuer, Kisten, Kettenreaktionen, Platzierung
    ├── test_tools.py       # Enterseil, Bungee, Jetpack, Graben, Zug-Modifikatoren, KI-Werkzeuge
    ├── test_crazy.py       # Tiere, Flieger, verrückte Waffen, Superwaffen-Regeln, Budget
    ├── test_editor.py      # PNG-Codec, Kartenformat (pixelgenau), Editor-Werkzeuge, Rückgängig
    ├── test_missions.py    # Missionen lösbar und verlierbar, Trigger, Medaillen, Freischaltungen
    ├── test_polish.py      # Spielmodi, Tageschallenge, Synth, Gamepad, Paletten
    ├── test_smoke.py   # Headless-Tests der kompletten pygame-Anwendung
    └── test_game.py    # Einstellungen
```
