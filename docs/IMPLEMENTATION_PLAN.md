# Implementierungsplan: py-worms-claude 0.2 → 1.0

Stand: 2026-12-09 · Ausgangsbasis: v0.2.0 (Commit `3245615`, „feat: add first draft“) ·
**Umgesetzt: Phase 0, 1, 1b, 2, 3** · Nächster Schritt: **Phase 3b** (Spielgefühl und Balance)

Überarbeitung 2026-12-09: Ergebnisse der zweiten Ideenrunde eingearbeitet (A.3b). Neu sind
Phase 3b (Spielgefühl und Balance) und Phase 5b (Partien per Datei), Erweiterungen der Phasen 4, 5
und 10, die Spezifikation B.7 (Turnier, Karten-Codes, Zugdateien) und Teil D (nach 1.0).

Dieses Dokument hat vier Teile:

- **Teil A – Ideen (Ideate):** Was das Spiel zusätzlich spaßig machen kann, bewertet und gefiltert.
- **Teil B – Spezifikation (Spec):** Zielarchitektur, Datenformate und Verträge zwischen den Modulen.
- **Teil C – Umsetzungsreihenfolge:** Phasen mit Aufgaben, Abnahmekriterien und Tests.
- **Teil D – Nach 1.0:** Bewusst verschobene Themen mit erstem Schritt.

Architekturentscheidungen stehen als ADRs in [`docs/adr/`](adr/).

---

## Teil A – Ideen

### A.1 Problemstellung (How Might We)

> Wie machen wir aus dem spielbaren Prototyp ein Spiel, das man stundenlang mit Freunden oder
> allein spielt? Ziel: viel Abwechslung bei Waffen, Einstellungen, Teams und Inhalten, aber eine
> Codebasis, in der jede neue Waffe, Option oder Mission Konfiguration ist und kein Umbau.

**Der wichtigste Hebel:** Fast alle Wünsche (viele Waffen, feine Einstellungen, eigene Teams,
Editor, Kampagne, Tutorials) sind **Inhalte auf einem gemeinsamen Fundament**. Wenn das Fundament
datengetrieben ist (Waffen-Baukasten, Spielschema, Objektsystem, Speichern/Laden), wird jede
weitere Funktion billig. Fehlt es, kostet jede weitere Waffe einen Eingriff in `world.py`.

### A.2 Gewünschte Punkte (aus deiner Anfrage)

| # | Wunsch | Kern |
| --- | --- | --- |
| W1 | Zwei weitere Sprungarten | Hochsprung, Rückwärtssalto |
| W2 | Kriech-Animationen | Prozedurale Wurm-Animation mit Zuständen |
| W3 | Kollision zwischen Würmern | Blockieren oder Überkriechen, im Schema einstellbar |
| W4 | Welt-Editor | Terrain malen, Objekte und Startpunkte setzen, speichern |
| W5 | Viel mehr Waffen, auch verrückte | Waffen-Baukasten + Katalog mit ca. 45 Waffen/Werkzeugen |
| W6 | KI-Schwierigkeitsgrade | 5 Stufen über ein KI-Profil |
| W7 | Feingranulare Battle-Einstellungen | Spielschema (JSON) + Editor + Vorlagen |
| W8 | Teams erstellen, speichern, personalisieren | Team-Editor, Grabsteine, Superwaffe, Statistiken |
| W9 | Kampagne | Missionssystem + Missionskette mit Fortschritt |
| W10 | Tutorial-Level | Missionen mit Hinweis- und Trigger-System |

### A.3 Zusätzliche Spaß-Ideen

Gesammelt aus mehreren Blickwinkeln: Was passiert, wenn Grenzen wegfallen? Was ist das Gegenteil?
Was steckt im Kleinen? Was skaliert?

| Idee | Warum es Spaß macht | Aufwand | Empfehlung |
| --- | --- | --- | --- |
| **Kettenreaktionen**: Ölfässer, Minen, Kisten mit Sprengstoff | Ein Schuss, fünf Explosionen: die Momente, über die man lacht | M | ✅ Phase 3 |
| **Zeitlupe und Kill-Kamera** bei Volltreffern, Ertrinken, Ketten | Macht große Momente sichtbar | S | ✅ Phase 9 |
| **Kommentator-Sprüche und Sprechblasen** („Selbsttor!“, „Bis später, Fischfutter!“) | Persönlichkeit ohne Audio-Assets | S | ✅ Phase 5 (Team-Sprachpaket) |
| **Gesichtsausdrücke**: Würmer schauen ängstlich zur tickenden Granate | Sehr viel Charme für wenig Code | S | ✅ Phase 1 |
| **Terrain-Themen** mit Physik: Eis (rutschig), Mond (wenig Gravitation), Lava statt Wasser, Süßigkeiten | Jede Karte spielt sich anders | M | ✅ Phase 4 |
| **Wetter**: Böen, Gewitter mit Blitzeinschlägen, Meteoritenschauer | Umweltgefahren, die du dir gewünscht hast | M | ✅ Phase 4 |
| **Spielmodi**: Festung (Burgen + Bauzeit), König des Hügels, Kopfgeld, Schatzsuche | Langzeitmotivation ohne neue Engine | M | ✅ Phase 9 (Festung früher, da nur Schema + Karte) |
| **Prozeduraler Sound-Synth** (Explosion, Platschen, Wurm-Quietschen aus Rauschen/Oszillatoren) | Keine Assets nötig, große Wirkung | M | ✅ Phase 9 |
| **Replays** über deterministische Simulation + Eingabeprotokoll | Wiederholung, Teilen, Bug-Reproduktion | M | ✅ Grundlage in Phase 0, UI in Phase 9 |
| **Tägliche Herausforderung** (fester Seed + festes Schema, Bestenliste lokal) | Grund, morgen wiederzukommen | S | ✅ Phase 9 |
| **Hüte und Accessoires** pro Wurm | Teil der Team-Personalisierung | S | ✅ Phase 5 |
| **Erfolge und Statistiken** („10 Würmer mit dem Baseballschläger ertränkt“) | Fortschritt außerhalb der Kampagne | S | ✅ Phase 5 |
| **Waffen-Basteln** (Teile aus Kisten zu Spezialwaffen kombinieren, wie in neueren Teilen) | Taktische Tiefe | L | ⏸ nach 1.0 |
| **Fahrzeuge und Geschütze** (Panzer, Hubschrauber, Geschützturm) | Spektakulär | L | ⏸ nach 1.0 |
| **Online/LAN-Mehrspieler** (Lockstep auf der deterministischen Simulation) | Freunde ohne Hotseat | XL | ⏸ nach 1.0, Determinismus ab Phase 0 vorhalten |
| **Gamepad-Steuerung** | Couch-Spiel | S | ✅ Phase 9 (Aktions-Mapping ab Phase 0) |

### A.3b Zweite Ideenrunde (2026-12-09, nach Phase 3)

Leitfrage: *Wie machen wir aus einem funktionierenden Worms-Klon eines, das man **wieder spielen
und anderen zeigen** will?* Aufgenommen wurde nur, was der Plan noch nicht enthielt.

| Idee | Warum | Aufwand | Einordnung |
| --- | --- | --- | --- |
| **Spieltest + Balance-Labor** (KI-Turniere ohne Grafik, Statistik pro Waffe) | Phase 2/3 sind ungespielt; Balance nach Zahlen statt Gefühl | S–M | ✅ Phase 3b |
| **Spielgefühl**: Bildschirmwackeln, Trefferstopp, Erdbrocken, Glut, Wellen, Flugspur | Treffer fühlen sich wuchtig an | S | ✅ Phase 3b |
| **Zug-Zusammenfassung** („Boggy −45 · Kurt ertrunken · 3er-Kette!“) | Man versteht, was passiert ist | S | ✅ Phase 3b |
| **Determinismus zwischen Rechnern** (Windows ↔ Linux) | Voraussetzung für Partien per Datei und geteilte Replays | S–M | ✅ Phase 3b |
| **Karten-Codes** (`INSEL-4821-SCHNELL`) | Karten teilen ohne Datei | S | ✅ Phase 4 |
| **Party-Regeln** (zufällige Regel pro Runde) | Chaos als Spielmodus, fast nur Schema | S–M | ✅ Phase 4 |
| **KI-Persönlichkeiten** (Pyromane, Feigling, Rächer) | Gegner mit Charakter | M | ✅ Phase 5 |
| **Rache-Gedächtnis** der Würmer | Kleine Geschichten im Spiel | S | ✅ Phase 5 |
| **Handicap pro Team** | Faire Hotseat-Partien mit Kindern/Neulingen | S | ✅ Phase 5 |
| **Partien per Datei** (Play-by-Mail über das Eingabeprotokoll) | Mehrspieler über Distanz ohne Server | M | ✅ Phase 5b |
| **Zuschauermodus** (KI gegen KI im Hauptmenü) | Lebendiger erster Eindruck | S | ✅ Phase 10 |
| **GIF-Export** der letzten Runde | Große Momente teilen | M | ✅ Phase 10 |
| **Barrierefreiheit** (Farbenblind-Paletten + Muster, HUD-Größe, Effekte reduzieren) | Mehr Menschen können mitspielen | S | ✅ Phase 10 |
| **Browser-Version** (pygbag) | Link statt Installation | M–L | ⏸ Teil D: Rust fehlt dort, Leistung unbewiesen |
| **Nachrutschendes Terrain** (lose Brocken fallen) | Spektakulär | L | ⏸ Teil D: Leistungs- und Determinismus-Risiko |

### A.4 Stresstest und versteckte Annahmen

**Worauf wir wetten:**

1. **Pure-Python-Physik bleibt schnell genug.** Mit Seil, Schafen, Clustern, 30 Minen und 8 Teams
   steigt die Last. Gegenmaßnahmen: Ruhende Objekte schlafen lassen, Kollisionen über ein Raster
   vorfiltern, ein Leistungsbudget-Test pro Phase (siehe C.0). Fällt die Wette, verschieben wir
   Hotspots in `numpy` oder Cython. Das ist wegen der Kapselung in `src/core/` lokal begrenzt.
   *Stand 2026-12-09:* durch den Rust-Kernel (ADR-0008) entschärft. Kritisch bleiben viele aktive
   Objekte in Phase 7 (Läufer, Schwärme).
2. **Prozedurale Grafik reicht für Charme.** Dazu gehören Animation, Gesichter und Hüte. Ohne Sprites
   hängt viel an Bewegung und Effekten, deshalb kommen Animationen früh (Phase 1).
3. **Daten statt Code.** Eine Waffe muss sich aus wenigen Verhaltensbausteinen zusammensetzen lassen.
   Für die ca. 10 % Sonderfälle (gesteuertes Raketen-Schaf, Seil) gibt es Python-Klassen im selben
   Register.
4. **Determinismus gilt auch zwischen Rechnern.** Rust und Python sind auf *einem* Rechner bitgleich.
   `math.atan2`, `sin` und `cos` (Lenkrakete, Explosionen) kommen aber aus der C-Bibliothek des
   Betriebssystems und können zwischen Windows und Linux im letzten Bit abweichen. Partien per Datei
   (Phase 5b) und geteilte Replays hängen daran. Prüfung in Phase 3b.6.
5. **Die KI taugt als Balance-Messgerät.** Nur bedingt: Sie kommt selten nah an Gegner heran, ihre
   Statistik unterschätzt Nahkampf und Minen. Das Turnier weist deshalb Einsätze pro Waffe aus und
   bewertet Schaden *pro Einsatz*, nicht Gesamtschaden.

**Was das Projekt gefährden kann:**

- **Feature-Breite vor Fundament:** Ohne Phase 0 wird jede Waffe teurer. Deshalb gilt: **erst das
  Fundament, dann Inhalte.**
- **Das Seil (Enterseil)** ist physikalisch das schwierigste Werkzeug. Es bekommt einen eigenen
  Prototyp mit Abbruchkriterium.
- **Markenrechte:** Originalnamen und -figuren (z. B. „Holy Hand Grenade“, „Super Sheep“, „Concrete
  Donkey“) übernehmen wir nicht. Alle Waffen bekommen eigene Namen und eigene Optik.

### A.5 Empfohlene Richtung

**„Systemische Sandbox“:** Ein kleines Set an Systemen (Körper/Physik, Waffenbausteine, Schema,
Ereignisbus, Missionstrigger) trägt alle Inhalte. Die Reihenfolge folgt drei Regeln:

1. Was du am direktesten spürst und was wenig Abhängigkeiten hat, kommt zuerst (Sprünge, Animation,
   Kollision).
2. Systeme vor Inhalten.
3. Kampagne und Tutorials ganz am Ende, weil sie fast alles andere benutzen.

### A.6 Nicht im Umfang bis 1.0 (bewusste Abgrenzung)

- Live-Online/LAN-Mehrspieler, Fahrzeuge, Waffen-Basteln (Partien per Datei sind dagegen Teil von
  Phase 5b)
- Browser-Version und nachrutschendes Terrain (siehe Teil D)
- Weitere Waffen über den Katalog in B.3 hinaus: Tiefe vor Breite
- Bild-Sprites und Sprachaufnahmen von außen (alles bleibt prozedural; eigene PNGs sind optional möglich)
- 3D, Mod-Skriptsprache, Steam-/Store-Integration
- Mehr als 8 Teams oder mehr als 8 Würmer pro Team

---

## Teil B – Spezifikation

### B.1 Zielarchitektur

```text
src/
├── core/                      # weiterhin ohne pygame, vollständig headless testbar
│   ├── scheme.py              # GameScheme: alle Spieloptionen, JSON, Vorlagen
│   ├── rng.py                 # benannte, deterministische Zufallsströme
│   ├── events.py              # typisierte Ereignisse + Bus (Effekte, Statistik, Missionen)
│   ├── physics.py             # Body, Integration, Terrain- und Körper-Kollision, Schlafzustand
│   ├── terrain.py             # + unzerstörbare Ebene, Materialien (Eis, Beton)
│   ├── mapgen.py              # + Generator-Parameter, Themen
│   ├── objects/               # Wurm, Geschoss, Mine, Fass, Kiste, Läufer (Schaf, …)
│   ├── weapons/
│   │   ├── registry.py        # WeaponDef-Register, Laden aus Katalog
│   │   ├── behaviors.py       # Bausteine: ballistic, cluster, hitscan, melee, placed, …
│   │   ├── specials/          # Sonderklassen: rope.py, steerable.py, jetpack.py, …
│   │   └── catalog.py         # alle Waffen als Daten
│   ├── match.py               # Rundenmaschine (+ Sudden Death, Kisten, Gefahren, Siegbedingungen)
│   ├── hazards.py             # Wasseranstieg, Blitz, Meteore, Gas
│   ├── teams.py               # TeamProfile (persistentes Team) ↔ Team (im Match)
│   ├── persistence.py         # Pfade, versionierte JSON-Dateien, Migration
│   ├── ai/
│   │   ├── profiles.py        # 5 Schwierigkeitsgrade
│   │   ├── planner.py         # Schuss-Suche über Waffen-KI-Hinweise
│   │   └── movement.py        # erreichbare Standpunkte, Sprünge, Werkzeuge
│   └── missions/
│       ├── model.py           # Mission, Ziel, Trigger, Aktion
│       ├── objectives.py      # Ziel-Register
│       └── runner.py          # wertet Trigger über Ereignisse aus
├── render/                    # + worm_animator.py, weapon_icons.py, themes.py, hats.py
├── ui/                        # pygame_gui-Thema + kleine Helfer (ADR-0004)
└── scenes/                    # Hauptmenü, Battle-Setup, Schema-Editor, Team-Editor,
                               # Karten-Editor, Kampagnenkarte, Briefing, Match, Ergebnis
assets/
├── schemes/  teams/  maps/<name>/{terrain.png,map.json}  campaign/  tutorials/  themes/
```

**Grundregeln (Erweiterung von `.agents/rules/`):**

- `src/core` importiert nie pygame. Die Darstellung liest den Zustand und konsumiert Ereignisse.
- Spiellogik schreibt keine Konstanten fest: Alles Einstellbare kommt aus `GameScheme`.
- Jede Zufallsentscheidung der Simulation läuft über `rng.py`, damit Replays und Tests
  deterministisch sind. Kosmetischer Zufall (Partikel) darf frei sein.
- Neue Inhalte (Waffe, Mission, Vorlage) sollen in der Regel ohne Änderung an `match.py`/`world.py`
  auskommen.

### B.2 Verträge (Kern-Schnittstellen)

**Körper und Physik** (ADR-0003):

```python
class Body:                       # Basis für Wurm, Geschoss, Mine, Fass, Kiste, Schaf
    x: float; y: float; vx: float; vy: float
    radius: float
    mass: float                   # Rückstoß-Skalierung
    collides_with_bodies: bool    # Würmer/Fässer/Kisten ja, Partikel-Geschosse nein
    asleep: bool                  # ruhende Körper werden nicht integriert

class PhysicsWorld:
    def step(self, dt: float) -> None
    def body_collides(self, body: Body, x: float, y: float) -> bool   # Terrain + andere Körper
    def bodies_in_radius(self, x: float, y: float, r: float) -> list[Body]
```

**Waffen** (ADR-0001):

```python
@dataclass(frozen=True)
class WeaponDef:
    key: str  # "bazooka"
    name: str  # "Bazooka" (UI, deutsch)
    category: Category  # ARTILLERIE, GEWEHR, NAHKAMPF, GELEGT, LUFT, TIER, VERRÜCKT, WERKZEUG
    aim: AimMode  # CHARGED, ANGLE_ONLY, TARGET_POINT, NONE
    behavior: str  # Baustein- oder Sonderklassen-Key im Register
    params: Mapping[str, Any]  # z. B. {"radius": 40, "damage": 50, "wind": 1.0, "fuse": 3}
    shots_per_turn: int = 1
    ends_turn: bool = True  # Werkzeuge wie Fallschirm/Seil: False
    ai: AIHint | None = (
        None  # wie die KI die Waffe simulieren/bewerten kann; None = KI nutzt sie nicht
    )
    icon: str = ""  # Schlüssel für prozedurales Icon
```

Ein Baustein implementiert `fire(ctx: FireContext) -> list[Body]` und bei Bedarf `update(body, dt)`.
Die Schema-Werte pro Waffe (Munition, Verzögerung, Kistenhäufigkeit, Stärke ±) liegen in
`GameScheme.weapons[key]`, nicht in der Definition.

**Spielschema** (ADR-0002), gekürzt:

```jsonc
{
  "version": 1,
  "name": "Standard",
  "turn":   { "turn_time": 45, "retreat_time": 3, "hotseat_time": 5, "worm_select": "reihum",
              "round_time_min": 15, "sudden_death": { "mode": "wasser", "water_rise": 20, "hp_to_one": false } },
  "worms":  { "count": 4, "hp": 100, "fall_damage": true, "fall_damage_factor": 1.0,
              "collision": "ueberkriechen", "start_placement": "zufaellig" },
  "terrain":{ "source": "generator", "map": null, "theme": "erde", "indestructible": false,
              "generator": { "islands": 1, "caves": 0.5, "floating": 0.4, "roughness": 0.5 },
              "water_level": 930 },
  "objects":{ "mines": 8, "mine_fuse": [0, 5], "mine_dud_chance": 0.1, "barrels": 5 },
  "crates": { "chance": 0.4, "max_on_map": 5, "weights": { "waffe": 60, "gesundheit": 25, "werkzeug": 15 },
              "health_amount": 25, "trap_chance": 0.05 },
  "environment": { "wind_max": 1.0, "wind_changes": "pro_runde", "gravity": 1.0,
                   "hazards": { "lightning": 0, "meteors": 0, "rising_water_per_turn": 0 } },
  "weapons": { "bazooka": { "ammo": -1, "delay": 0, "crate_weight": 0, "power": 1.0 },
               "luftschlag": { "ammo": 1, "delay": 2, "crate_weight": 10, "power": 1.0 } },
  "rules":  { "win": "letztes_team", "allow_superweapons": true, "stockpile": "nein" }
}
```

**Team-Profil** (persistent, ADR-0006):

```jsonc
{
  "version": 1, "id": "c3a2…", "name": "Die Regenwürmer", "color": [244, 63, 94],
  "controller": { "type": "ki", "difficulty": "schwer" },     // oder {"type":"mensch"}
  "worms": [ { "name": "Kurt", "hat": "zylinder" }, { "name": "Lotte", "hat": null } ],
  "gravestone": "kreuz", "flag": "streifen", "superweapon": "gummiente",
  "voice": "frech",          // Sprachpaket für Sprechblasen
  "victory_dance": "salto",
  "stats": { "games": 12, "wins": 5, "kills": 31, "deaths": 27, "best_shot": 87 }
}
```

**Karte** (ADR-0005): `assets/maps/<name>/terrain.png` (Alpha = fest) + optional `indestructible.png`

- `map.json`:

```jsonc
{ "version": 1, "name": "Doppelinsel", "theme": "erde", "water_level": 930,
  "spawns": [[210, 400], [1720, 380]], "objects": [{ "type": "fass", "x": 990, "y": 250 }],
  "author": "", "recommended_teams": [2, 4] }
```

Die bisherigen einzelnen PNG-Dateien in `assets/maps/` werden weiter geladen (Abwärtskompatibilität).

**Mission** (ADR-0007):

```jsonc
{ "version": 1, "id": "kampagne-03", "title": "Brücke über den Abgrund",
  "briefing": "Erreiche die Kiste auf der anderen Seite, bevor die Flut kommt.",
  "map": "brueckenland", "scheme": "kampagne-standard", "scheme_overrides": { "turn": { "turn_time": 30 } },
  "teams": [ { "ref": "spieler" }, { "profile": "kampagne/piraten", "difficulty": "leicht" } ],
  "inventory": { "spieler": { "teleporter": 1, "brueckenteil": 3 } },
  "objectives": [ { "type": "kiste_einsammeln", "crate": "ziel" },
                  { "type": "ueberleben", "turns": 10, "optional": true, "reward": "medaille" } ],
  "triggers": [ { "when": { "event": "runde_beginnt", "turn": 5 },
                  "do": [ { "action": "nachricht", "text": "Das Wasser steigt!" },
                          { "action": "wasser_steigen", "amount": 60 } ] } ],
  "unlocks": ["waffe:raketen-schaf"] }
```

### B.3 Waffen-Katalog (Ziel 1.0)

Eigene Namen, Verhalten in Klammern. **Fett** = Teil von Welle 1.

| Kategorie | Waffen |
| --- | --- |
| Artillerie | Bazooka ✔, **Lenkrakete** (homing auf Zielpunkt), **Mörser** (Cluster beim Aufprall), Granate ✔, **Splittergranate** (Cluster nach Zünder), **Fruchtbombe** (springende Riesen-Cluster), Molotow-Cocktail (Feuer), Gasgranate (Gift über Zeit) |
| Gewehre | Schrotflinte ✔ (2 Schüsse), **Uzi** (Streufeuer), Minigun, Präzisionsgewehr (Zoom, Durchschlag), Bogen (Pfeil bleibt stecken, kann als Stufe dienen) |
| Nahkampf | **Feuerfaust** (Aufwärtshaken), **Baseballschläger** (Weitschlag), Schubser, Kamikaze (Flug + Explosion), Kettenhieb |
| Gelegt | **Dynamit**, **Mine**, Haftmine, Ölfass platzieren |
| Luft | Luftschlag ✔, Napalmschlag, Minenabwurf, Kühlschrank-Regen (springende Kühlschränke) |
| Tiere/Läufer | **Sprengschaf** (läuft, springt, Zündung auf Taste), Raketen-Schaf (fliegt, lenkbar), Maulwurfbombe (gräbt), Hüpf-Häschen (Riesensprünge), Bienenschwarm (verfolgen Würmer) |
| Verrückt | Gummiente (riesige Explosion, quietscht), Schwarzes Loch (zieht alles für 3 s an), Tauschgranate (vertauscht zwei Würmer), Diskokugel (Gegner tanzen eine Runde lang statt zu handeln), Klavier (fällt, springt, explodiert mehrfach), Gravitationsumkehr (eine Runde), Wanderkuchen (läuft auf Gegner zu), Ballonbombe (steigt mit dem Wind), Magnet (zieht Geschosse/Minen), Verwandlungsstab (Wurm wird eine Runde lang zum Schaf), Konfetti-Bombe (Sudden-Death-Superwaffe: alle Würmer −50 %, Wasser steigt) |
| Werkzeuge | **Teleporter**, **Brückenteil**, **Fallschirm**, Enterseil, Bungee, Jetpack, Lötlampe, Presslufthammer, Bohrer, Zug aussetzen, Kapitulieren, Wurm wählen, Wenig Gravitation, Doppelschaden, Schnelles Laufen, Lasersicht |

Superwaffen (Kategorie „Verrückt“) können pro Schema abgeschaltet werden. Jedes Team-Profil hat eine
**Lieblings-Superwaffe**, die mit erhöhter Chance in Kisten dieses Teams auftaucht und mit
`superweapon_bonus` einmal pro Spiel im Inventar liegen kann.

### B.4 Wurm-Bewegung, Animation und Kollision (W1–W3)

**Sprünge** (Belegung wie im Klassiker):

| Eingabe | Sprung | Startgeschwindigkeit (Basis) |
| --- | --- | --- |
| Enter | Vorwärtssprung | (130·Blickrichtung, −230) wie bisher |
| Rücktaste | Hochsprung | (25·Blickrichtung, −330) |
| Enter, Enter oder Rücktaste, Rücktaste (innerhalb 0,25 s) | Rückwärtssalto | (−90·Blickrichtung, −380) + Salto-Animation |

Ein Eingabepuffer wartet bis zu 0,25 s auf den zweiten Tastendruck. Die KI nutzt die Sprünge über
`movement.py`.

**Zustandsmaschine** im Kern (`WormState`: IDLE, WALK, JUMP, BACKFLIP, FALL, SLIDE, AIM, HURT,
DROWN, DEAD, ROPE, PARACHUTE, JETPACK, VICTORY). Die Darstellung leitet daraus die Animation ab,
der Kern kennt keine Animationsdaten.

**Kriech-Animation** (`render/worm_animator.py`): Der Wurmkörper ist eine Kette aus 6 Segmenten
entlang einer Wirbelsäule. Beim Laufen wandert eine Stauchwelle von hinten nach vorn
(Raupenbewegung, Phase an zurückgelegte Strecke gekoppelt, damit sie beim Stehen stoppt). Dazu kommen
Blinzeln und Atmen im Leerlauf, gestreckter Körper im Sprung, Rotation beim Salto, Zappeln im Fall,
Kopf folgt dem Zielwinkel, Waffen-Icon in der „Hand“, Gesichtsausdruck (normal, ängstlich bei naher
Gefahr, verletzt, jubelnd), Hut.

**Wurm-Wurm-Kollision** (Schema `worms.collision`):

- `aus`: wie bisher, Würmer gehen durcheinander hindurch.
- `blockieren`: Andere Würmer sind feste Kreise. Wer vorbeiwill, muss springen.
- `ueberkriechen` (Standard): Läuft ein Wurm gegen einen stehenden Wurm, klettert er langsam über
  ihn. Erlaubte Steighöhe ist dann Wurmhöhe + 2 px bei halber Geschwindigkeit. Steht der andere Wurm
  an einer Wand, die höher als die normale Steighöhe ist, blockiert er.

Landende Würmer rutschen von einem anderen Wurm seitlich ab, damit sich keine Türme bilden.
Explosionen übertragen Impuls zwischen sich berührenden Würmern nicht doppelt.

### B.5 KI-Schwierigkeitsgrade (W6)

| Parameter | Anfänger | Leicht | Mittel | Schwer | Experte |
| --- | --- | --- | --- | --- | --- |
| Zielstreuung Winkel σ (rad) | 0,15 | 0,09 | 0,05 | 0,025 | 0,01 |
| Kraftstreuung σ | 0,15 | 0,09 | 0,05 | 0,025 | 0,01 |
| Berücksichtigt Wind | 30 % | 60 % | 100 % | 100 % | 100 % |
| Suchauflösung (Winkel × Kraft) | 8×4 | 14×6 | 26×8 | 36×10 | 48×12 |
| Waffenwissen | Bazooka, Granate | + Gewehre | + Gelegt, Luft | + Tiere, Nahkampf | alles inkl. Verrückt |
| Bewegung vor dem Schuss | nein | nein | kurz laufen | laufen + springen | laufen, springen, Teleport/Seil |
| Eigenschaden-Vermeidung | schwach | mittel | stark | stark | stark |
| Zielwahl | nächster | nächster | bester Schaden | Kill-Chance + Wasser | Kill-Chance + Kombos + Kistenwert |
| Denkzeit-Budget pro Zug | 0,2 s | 0,3 s | 0,5 s | 1,0 s | 1,5 s |

Umsetzung über `AIProfile` (Datenklasse) und `AIHint` in der Waffendefinition (`simulate`,
`direct`, `target_point`, `placement`, `melee`, `utility`). Der Planer wird generisch: Er fragt pro
Waffe nach Kandidaten und bewertet sie mit derselben Schadensfunktion wie bisher, erweitert um
Wasser-Kills (Rückstoß ins Wasser) und Kettenreaktionen.

**Persönlichkeiten (ab Phase 5, unabhängig von der Stufe):** Ein `AIProfile` hat zusätzlich
`personality` mit Gewichten, die in die Bewertung eingehen.

| Persönlichkeit | Wirkung auf die Bewertung |
| --- | --- |
| Ausgewogen (Standard) | keine Änderung |
| Pyromane | +40 % für Explosionen nahe Fässern/Minen, bevorzugt Cluster und Feuer |
| Feigling | Eigenschaden ×3, bevorzugt Abstand > 300 px, flieht weiter |
| Rächer | +50 % gegen den Wurm, der ihn zuletzt verletzt hat (Rache-Gedächtnis) |
| Draufgänger | +30 % für Nahkampf und gelegte Waffen, läuft weiter auf Gegner zu |
| Sammler | Kisten in Reichweite zählen wie 25 Schadenspunkte |

### B.6 Persistenz

- Nutzerdaten: Windows `%APPDATA%\py-worms-claude\`, sonst `~/.local/share/py-worms-claude/`. Darin
  `teams/`, `schemes/`, `maps/`, `progress.json` (Kampagne, Tutorials, Erfolge), `settings.json`
  (Tastenbelegung, Vollbild, Lautstärke).
- Mitgelieferte Inhalte unter `assets/` sind schreibgeschützt. Nutzerdateien mit gleichem Namen
  überschreiben sie in der Auswahl.
- Jede Datei hat `"version"`. `persistence.load()` migriert Schritt für Schritt und lehnt unbekannte
  Felder nicht ab (Vorwärtskompatibilität).
- Schreiben atomar (temporäre Datei + Umbenennen), damit ein Absturz nichts beschädigt.

### B.7 Statistik, Turnier, Karten-Codes und Zugdateien (ab Phase 3b)

**Statistik (`src/core/stats.py`, rein):** `MatchStats` abonniert den Ereignisbus und zählt pro
Waffe und Team: Einsätze, Schaden an Gegnern, Eigen- und Teamschaden, Kills, Ertrunkene,
Kettenreaktionen, eingesammelte Kisten. Dieselbe Klasse speist die Zug-Zusammenfassung (3b.5), das
Turnier (3b.2), die Team-Statistik (5.3) und die Erfolge (5.6). Damit Schaden einer Waffe
zugeordnet werden kann, tragen `Damage`, `WormDied` und `WormDrowned` künftig `source` (Schlüssel der
auslösenden Waffe oder `"fall"`, `"fire"`, `"mine"`, `"barrel"`, `"water"`).

**Turnier (`uv run tournament`):**

```text
uv run tournament --games 200 --seed 1 --scheme Standard --teams 2 --worms 3 --out turnier
```

Ausgabe: `turnier.csv` (eine Zeile pro Waffe: Einsätze, Schaden/Einsatz, Eigenschaden-Quote,
Kill-Quote) und `turnier.md` (Zusammenfassung, Partielängen, Siegquote pro Startposition). Läuft
ohne pygame, mit Fortschrittsanzeige. Jede Partie bricht nach 60 Zügen als Unentschieden ab.

**Karten-Code (Phase 4):** `THEMA-SEED-SCHEMA[-PRÜFZEICHEN]`, z. B. `INSEL-4821-SCHNELL-K`.

- Das Thema benennt den Generator bzw. eine mitgelieferte PNG-Karte (`INSEL`, `CANYON`, …).
- Der Seed ist eine Zahl bis 999999.
- Das Schema ist der Name eines mitgelieferten Schemas *oder* `X` + Base32 eines komprimierten
  Schema-Diffs zum Standard.
- Das Prüfzeichen (CRC mod 32) fängt Tippfehler ab.
- Groß- und Kleinschreibung ist egal.
- Eigene PNG-Karten lassen sich nicht kodieren. Für sie gibt es die Kartendatei.

**Zugdatei (Phase 5b), `*.wurmzug` (JSON, versioniert wie B.6):**

```json
{
  "version": 1,
  "kind": "turn",
  "game_id": "b3f1…",
  "game_version": "0.8.2",
  "kernel": "rust-5",
  "setup": {"map_code": "INSEL-4821-STANDARD-K", "seed": 4821,
            "scheme": {"…": "vollständiges Schema"}, "teams": [{"name": "…", "player": "fern"}]},
  "turns": [{"number": 7, "team": 1, "commands": [[0, "aim", [0.05]], [12, "fire_direct", []]],
             "checksum_after": "9a41c0de"}],
  "next_team": 0
}
```

- Jede Datei enthält die *ganze* Partie (alle Züge). Ein Spieler kann jederzeit neu einsteigen,
  und eine verlorene Datei kostet nur einen Zug.
- `checksum_after` ist ein CRC über den Weltzustand (Terrain, Würmer, Objekte, Munition, Phase)
  nach dem Zug. Weicht er beim Nachspielen ab, meldet das Spiel „Abweichung in Zug 7“ samt
  Versionen und Backends, statt falsch weiterzuspielen.
- `tick` in Befehlen ist relativ zum Zugbeginn, damit Wartezeiten keine Rolle spielen.

---

## Teil C – Umsetzungsreihenfolge

### C.0 Arbeitsweise für alle Phasen

- **Pro Phase eine Minor-Version** (0.3, 0.4, …), CHANGELOG-Eintrag, atomare Commits.
- **Definition of Done jeder Phase:** `uv run pytest` grün, `uv run lint` und
  `ruff format --check` sauber, Smoke-Test der neuen Szenen headless, kurzer manueller Spieltest,
  README aktualisiert.
- **Leistungsbudget-Test** (`tests/test_performance.py`, ab Phase 0): Ein Referenz-Szenario mit
  8 Würmern, 10 Minen, 5 Fässern und einem Cluster-Wurf muss für 600 Simulationsschritte unter
  einer festen Zeit bleiben. Der Grenzwert wird in Phase 0 gemessen, dann gilt +20 % als Obergrenze.
- **Determinismus-Test:** Gleicher Seed + gleiches Eingabeprotokoll ⇒ identischer Endzustand (Hash).
- **Paritätstest (ab Phase 1b):** Neue Physik läuft in Rust und Python bitgleich
  (`tests/test_native.py`). Logik, die nur in Python lebt, wird in beiden Modi getestet.
- **Turnier-Lauf (ab Phase 3b):** Nach jeder Waffen- oder KI-Änderung läuft ein kleines Turnier
  (50 Partien). Ausreißer gegenüber den Korridoren aus 3b.3 kommen ins Entscheidungslog.
- Größen: **S** ≈ 1 Arbeitssitzung, **M** ≈ 2–3, **L** ≈ 4–6.

### C.1 Abhängigkeiten auf einen Blick

```text
Phase 0 Fundament ──┬─► Phase 1 Bewegung/Animation/Kollision ──► Phase 1b Rust-Kernel
                    ├─► Phase 2 Waffen-Welle 1 ──► Phase 3 Objekte & Kisten ──► Phase 3b Spielgefühl & Balance
                    │                                        (✔ bis hier umgesetzt)
Phase 3b ──┬─► Phase 4 Battle-Optionen, Umwelt, Karten-Codes, Party-Regeln
           ├─► Phase 5 Teams, KI-Stufen & Persönlichkeiten (nutzt Statistik aus 3b)
           └─► Phase 6 Werkzeuge ──► Phase 7 Verrückte Waffen (Balance über das Turnier aus 3b)
Phase 3b.6 (Determinismus zwischen Rechnern) + Phase 4 (Karten-Codes) ──► Phase 5b Partien per Datei
Phase 3 + 4 ──► Phase 8 Karten-Editor
Phase 1–8 ──► Phase 9 Missionssystem ► Tutorials ► Kampagne ──► Phase 10 Spaß & Politur ──► 1.0 ──► Teil D
```

---

### Phase 0 – Fundament (v0.3) · L

**Ziel:** Alle späteren Funktionen werden zu Daten statt Umbauten. Für Spieler ändert sich fast nichts.

| # | Aufgabe | Ergebnis |
| --- | --- | --- |
| 0.1 | `GameScheme` mit Untergruppen (B.2), Laden/Speichern, Vorlage „Standard“ = heutiges Verhalten | `core/scheme.py`, `assets/schemes/standard.json` |
| 0.2 | `Match`, `World`, KI lesen alle Werte aus dem Schema statt aus `settings.py` | `settings.py` enthält nur noch Darstellung |
| 0.3 | `rng.py` mit benannten Strömen (`wind`, `crates`, `ai`, `spawn`), Eingabeprotokoll in `Match` | Grundlage für Replays/Determinismus |
| 0.4 | `events.py`: typisierte Ereignisse (`Explosion`, `Damage`, `WormDied`, `TurnStarted`, `CratePicked`, …) + Abonnements | ersetzt die lose `Event`-Liste |
| 0.5 | `physics.py`: `Body`-Basis, `PhysicsWorld` mit Schlafzustand und Raster-Vorfilter. Wurm und Geschoss werden Bodies (Verhalten unverändert) | ADR-0003 |
| 0.6 | Waffen-Register + Bausteine `ballistic`, `hitscan`, `airstrike`. Die vier bestehenden Waffen als Katalogeinträge. `FireMode`-Sonderwege in `World` entfallen | ADR-0001 |
| 0.7 | `persistence.py` (Pfade, versioniertes JSON, atomares Schreiben, Migration) | ADR-0006 |
| 0.8 | UI-Grundlage: `pygame_gui` einbinden, Thema im bisherigen Farbschema, Aktions-Mapping für Tastatur (später Gamepad) | ADR-0004 |
| 0.9 | Hauptmenü-Struktur: „Schnelles Spiel“, „Battle einrichten“ (vorerst nur Schema-Auswahl), „Teams“, „Editor“, „Kampagne“, „Tutorial“, „Optionen“ (noch leere Einträge ausgegraut) | Navigationsrahmen steht |

**Abnahme:**

- Alle bestehenden 35 Tests grün, ohne Verhaltensänderung (KI-gegen-KI-Partie mit festem Seed endet identisch wie vor dem Umbau oder die Abweichung ist begründet).
- `grep pygame src/core` leer. Kein Zugriff aus `src/core` auf Spielwerte in `settings.py`.
- Neue Waffe als reiner Katalogeintrag möglich (Test: Bazooka-Klon mit Radius 60 ohne Codeänderung außerhalb des Katalogs).
- Determinismus- und Leistungsbudget-Test vorhanden und grün.

**Status: umgesetzt (2026-10-31).** Entscheidungslog:

- **Verhaltensänderung, begründet:** Wind, Startpositionen und Namen ziehen jetzt aus eigenen
  Zufallsströmen (`rng.py`). Gleicher Seed ergibt deshalb andere Partien als vor dem Umbau. Physik,
  Waffenwerte und Regeln sind unverändert, alle 35 Alt-Tests laufen weiter.
- **KI-Denkbudget in Schritten statt Sekunden:** Pro Frame werden 40 Kandidaten geprüft
  (`AIController.think_steps`). Ein Zeitbudget hängt von der Rechnergeschwindigkeit ab und hätte
  die Determinismus-Tests gebrochen.
- **Feste Simulationsschritte:** Die Spielszene simuliert mit 1/60 s (Akkumulator, maximal 5
  Schritte pro Frame). Eingabeprotokoll und Replays (`match.replay`) setzen das voraus.
- **Schema enthält nur, was schon wirkt:** Zugzeit, Rückzug, Wurmanzahl, HP, Fallschaden,
  Wasserspiegel, Wind, Schwerkraft sowie Munition, Verzögerung und Stärke pro Waffe. Weitere Gruppen
  aus B.2 kommen mit den Phasen, die sie nutzen. Alte Dateien bleiben über Defaults ladbar.
- **0.8 `pygame_gui` verschoben:** In der Build-Umgebung ist PyPI nicht erreichbar, die Bibliothek
  wäre also ungetestet eingebunden worden. Umgesetzt ist das Aktions-Mapping (`src/controls.py`,
  Tasten in `settings.json`). Der Spike aus ADR-0004 läuft vor Phase 4, wo die ersten Formulare
  entstehen.
- **Körper-Kollision ist vorbereitet, aber aus:** `Body.collides_with_bodies` wirkt bereits in
  `PhysicsWorld.body_collides`. Die Schema-Option und das Überkriechen kommen in Phase 1.
- **Leistungsbudget:** Szenario/Kalibrierung ≈ 1,4 (CPython 3.13), Grenze 1,4 × 1,2. Auf einer
  anderen Python-Version kann der Wert abweichen. Dann wird `BASELINE_RATIO` dort einmalig neu
  gemessen.

---

### Phase 1 – Bewegung, Animation, Wurm-Kollision (v0.4) · M · *W1, W2, W3*

| # | Aufgabe |
| --- | --- |
| 1.1 | `WormState`-Zustandsmaschine im Kern, Übergänge getestet |
| 1.2 | Hochsprung und Rückwärtssalto inkl. Doppeltipp-Puffer (B.4), Werte im Schema (`worms.jump_*`) |
| 1.3 | Wurm-Wurm-Kollision mit den Modi `aus`/`blockieren`/`ueberkriechen`, Abrutschen beim Landen |
| 1.4 | `worm_animator.py`: Segmentkörper, Kriechwelle, Leerlauf, Sprung/Salto/Fall, Zielen, Treffer, Ertrinken, Sieg; Gesichtsausdrücke |
| 1.5 | Gefahren-Wahrnehmung für Gesichter (Ereignis „Gefahr nahe“: tickende Granate/Mine im Umkreis) |
| 1.6 | KI nutzt Laufen + Vorwärts-/Hochsprung, um eine bessere Schussposition zu erreichen (nur ab Stufe „Mittel“ aktiv, Stufen kommen in Phase 5) |

**Abnahme:**

- Tests: Hochsprung erreicht ≥ 1,4× die Höhe des Vorwärtssprungs. Ein Salto landet hinter dem Startpunkt. Im Modus `blockieren` kommt ein laufender Wurm nicht an einem stehenden Wurm vorbei, mit Sprung schon. Im Modus `ueberkriechen` gelingt das Überqueren auf flachem Boden in < 2 s. Würmer stapeln sich nach 10 zufälligen Landungen nicht.
- Animation reagiert auf Zustände (Smoke-Test prüft, dass jeder Zustand einmal gezeichnet wurde).
- Manuell: Laufen sieht nach Kriechen aus, nicht nach Gleiten.

**Status: umgesetzt (2026-10-31).** Entscheidungslog:

- **Belegung:** Enter = Vorwärtssprung, Rücktaste = Hochsprung, zweimal innerhalb 0,25 s =
  Rückwärtssalto (`src/jump_input.py`). Ein einzelner Sprung startet deshalb erst nach diesem
  Fenster, wie im Klassiker.
- **Schema:** statt einzelner `jump_*`-Vektoren ein Faktor `worms.jump_strength`. Die drei
  Sprungprofile stehen in `constants.py`. Neu ist auch `worms.collision` (Standard: `ueberkriechen`).
- **Stufenhöhe:** Eine Stufe gilt nur durch Terrain als Treppe. Ein anderer Wurm ist im Modus
  `blockieren` immer eine Wand und wird im Modus `ueberkriechen` mit halber Geschwindigkeit bis zu
  Wurmhöhe + 2 px überklettert. Voraussetzung ist, dass der Boden dahinter begehbar ist.
- **Berührende Körper:** Bewegungen, die den Abstand nicht verringern, sind immer erlaubt, damit
  sich verhakte Würmer trennen können. Seitlicher Kontakt in der Luft gleitet tangential statt
  abzuprallen. Wer auf einem Wurm landet, rutscht ab (höchstens 3 Versuche, dann bleibt er stehen).
- **Zustände:** Der Kern kennt Bewegungszustände (IDLE, WALK, JUMP, HIGH_JUMP, BACKFLIP, FALL,
  DROWNED, DEAD). Zielen, Treffer und Sieg sind reine Posen, die der Animator aus dem Match ableitet.
- **„Gefahr nahe“ als Abfrage statt Ereignis:** `World.danger_near()` wird pro Frame vom Animator
  gefragt. Ein Ereignis hätte bei jeder Geschossbewegung gefeuert.
- **KI-Bewegung:** Die KI erkundet erreichbare Positionen mit der echten Bewegungs-Physik
  (`World.look_ahead`, ohne Seiteneffekte). Mit Anlauf springt sie auch über Hindernisse. Jede
  Position bewertet sie mit einer groben Schusssuche und läuft nur bei klarem Gewinn los. Abschaltbar
  über `AIController(use_movement=..., use_jumps=...)`, die Schwierigkeitsstufen folgen in Phase 5.
- **Leistung:** Wurm-Kollision kostet Zeit. Die Engpässe `is_solid`, `circle_collides` und
  `step_projectile` (Broad-Phase für Treffer) wurden optimiert, das Budget hält (≈ 1,35–1,6 bei
  Grenze 1,68).

---

### Phase 1b – Rust-Kernel für die Physik (v0.4.x) · M · ADR-0008

**Ziel:** Die heißen Schleifen laufen in Rust, die Python-Fassung bleibt als bitgleiche Referenz und
Fallback erhalten. Für Spieler ändert sich nichts, außer dass genug Luft für die Objekte und Waffen
der folgenden Phasen entsteht.

| # | Aufgabe |
| --- | --- |
| 1b.1 | Crate `native/` ohne Abhängigkeiten, C-Schnittstelle: Terrain (`is_solid`, `circle_collides`, `normal_at`, `set_circle`), Körper-Kollision, Geschossschritt, Wurmflug-Frame, Batch-Flugbahnsimulation für die KI |
| 1b.2 | `src/core/native.py`: Laden über `ctypes`, Abschalten mit `PY_WORMS_NATIVE=0`, Umschalten zur Laufzeit für Tests |
| 1b.3 | Python-Referenz paritätsfest machen (gleiche Rechenreihenfolge, `sqrt` statt `hypot`, Produkte statt `**`), Aufrufe im Kern an den Kernel weiterleiten |
| 1b.4 | Build: `uv run build-native`, PyInstaller nimmt die Bibliothek mit, CI baut den Kernel vor den Tests |
| 1b.5 | Anzeige des aktiven Backends im Hauptmenü („Physik: Rust“ / „Physik: Python“) |

**Abnahme:**

- Paritätstests: Für zufällige Terrains, Geschosse und Wurmflüge liefern Rust und Python
  bitgleiche Ergebnisse.
- Eine komplette KI-Partie endet mit Rust und mit Python im identischen Zustand (Hash).
- Ohne gebaute Bibliothek laufen alle Tests weiter (Fallback). Die Kernel-Tests werden dann übersprungen.
- Leistungsbudget mit Rust: Das Verhältnis Szenario/Kalibrierung sinkt um mindestens Faktor 3. Der
  neue Ausgangswert wird für das Rust-Backend festgehalten.

**Status: umgesetzt (2026-11-01).** Entscheidungslog:

- **C-ABI + ctypes statt PyO3:** crates.io war in der Build-Umgebung nicht erreichbar. Die Crate hat
  keine Abhängigkeiten, gebaut wird nur mit `cargo`.
- **Grobkörnige Aufrufe:** Die erste Fassung mit vielen kleinen Aufrufen war langsamer als Python,
  weil jeder ctypes-Aufruf und jedes neue Array etwa 1–3 µs kostet. Jetzt gibt es einen Aufruf pro
  Wurm-Lauf-Frame, einen pro Flug-Frame, einen für alle Geschosse eines Frames (der Kernel hält bei
  der ersten Explosion an, damit die Reihenfolge wie in Python bleibt) und einen für alle
  Standprüfungen. Dazu kommen wiederverwendete Puffer und eine Wurmtabelle, die im Frame nur gepatcht
  wird.
- **Ergebnis Budget-Szenario:** etwa 1,0 statt 1,3–1,4, also nur Faktor ≈ 1,35. **Das Abnahmekriterium
  „Faktor 3“ ist für dieses Szenario nicht erreicht.** Es wird von der Python-Verwaltung pro Wurm und
  Frame dominiert (8 Würmer laufen ständig), nicht von der Physik. Neuer Ausgangswert
  `BASELINE_RATIO_NATIVE = 1.0`, beide Budgets werden getestet.
- **Ergebnis im Spiel (KI gegen KI, 1 Minute):** Durchschnitt pro Frame 1,06 ms → 0,12 ms (≈ 9×). Das
  99. Perzentil sinkt von 17,3 ms auf 1,0 ms, mit Python lag es also über dem 60-FPS-Budget von
  16,7 ms. Ein Frame, in dem die KI rechnet, sinkt von 5,1 ms auf 0,5 ms. Die Zugplanung der KI ist
  8–10× schneller. Dafür gibt es einen eigenen Test (mindestens Faktor 3).
- **Parität:** Elf Tests vergleichen Rust und Python bitgenau: Terrain, Krater, Geschosse mit
  Explosionen, KI-Probeläufe inklusive Luftschlag, Laufen/Springen/Fliegen in allen Kollisionsmodi und
  eine komplette KI-Partie. Ein Fehler (falsches Wurm-Tabellenformat in der KI-Batch-Simulation) wurde
  dadurch gefunden. Python-seitig wurden `hypot`/`**` durch `sqrt`/Produkte ersetzt.
- **Weiterer Schritt bei Bedarf:** Den ganzen Wurm-Update-Frame mit Kontaktauflösung in Rust zu
  rechnen, würde die restliche Verwaltung pro Wurm sparen. Sinnvoll wird das erst bei sehr vielen
  Objekten (Phase 3/7).

---

### Phase 2 – Waffen-Welle 1 (v0.5) · M · *W5 Teil 1*

| # | Aufgabe |
| --- | --- |
| 2.1 | Neue Bausteine: `cluster` (Kinder-Geschosse), `homing` (Zielpunkt per Klick, Steuerphase nach 0,5 s), `melee` (Kegel vor dem Wurm, Impuls), `placed` (mit Zünder oder Näherungszünder), `multi_shot` (Uzi/Schrotflinte 2 Schüsse) |
| 2.2 | Waffen: Lenkrakete, Mörser, Splittergranate, Fruchtbombe, Uzi, Feuerfaust, Baseballschläger, Dynamit, Mine, Teleporter, Brückenteil (drehbar, setzt unzerstörbares Material), Fallschirm (Werkzeug, beendet Zug nicht) |
| 2.3 | Waffenmenü: Raster nach Kategorien mit prozeduralen Icons, Maus und Tasten (F1–F12 je Kategorie wie im Klassiker), Munition und Verzögerung sichtbar |
| 2.4 | Granaten-Zünder 1–5 s und Abprall-Stärke wählbar (Tasten 1–5, `+`/`-`) |
| 2.5 | `AIHint` für alle Welle-1-Waffen außer Teleporter, Brückenteil und Fallschirm |

**Abnahme:**

- Für jede Waffe mindestens ein Logiktest mit messbarem Effekt (Schaden/Kratergröße/Impuls/Position).
- Die KI setzt in 20 Seed-Partien mindestens 6 verschiedene Waffen ein.
- Waffenmenü vollständig per Tastatur und per Maus bedienbar.

**Status: umgesetzt (2026-12-09).** Entscheidungslog:

- **Bausteine:** `cluster` und `homing` erben von `ballistic`. Kinder-Geschosse entstehen in
  `World._finish_projectile` und werden im selben Frame weitergerechnet (der Rust-Batch packt nach
  jeder Explosion neu). Ihr Fächer ist fest berechnet, es gibt keinen Zufall. Die Lenkrakete lenkt in
  Python *vor* dem Integrationsschritt (`steer_projectile`), für beide Backends gleich. Deshalb
  musste der Kernel dafür nicht erweitert werden. `melee`, `placed`, `multi_shot`, `teleport`,
  `girder` und `parachute` sind kurze Python-Bausteine.
- **Uzi statt „multi_shot“ für die Schrotflinte:** Die Schrotflinte nutzt `shots_per_turn = 2`
  (Waffe ist zwischen den Schüssen gesperrt). `multi_shot` ist der Feuerstoß der Uzi: zehn kleine
  Explosionen mit Rückstoßfaktor 0,12 (neuer Parameter `knockback` von `World.explode`).
- **Unzerstörbares Material:** Das Terrain kennt jetzt drei Werte (0 Luft, 1 Erde, 2 hart). Abfragen
  prüfen `!= 0`, Krater und Füllen lassen den Wert 2 stehen. **Der Kernel musste dafür angepasst
  werden (`KERNEL_VERSION = 5`)**, ein alter Kernel wird abgelehnt (Fallback auf Python), bis
  `uv run build-native` erneut läuft. Siehe ADR-0009.
- **Werkzeuge verbrauchen Munition**, auch wenn sie den Zug nicht beenden (Fallschirm). Ein
  ungültiges Ziel (Teleport in Fels, Brückenteil zu weit weg oder auf einem Wurm) verbraucht nichts,
  der Zug läuft weiter.
- **Ziel der Lenkrakete:** neuer Befehl `set_target(x, y)` per Linksklick, danach normal aufladen.
  Weitere neue Befehle (alle im Eingabeprotokoll): `set_fuse`, `set_bounce`, `rotate_tool`;
  `fire_at` nimmt jetzt `(x, y)`.
- **Tasten:** Die Zifferntasten wählen keine Waffen mehr, sondern den Zünder (1–5) wie im Klassiker.
  Waffen kommen über Tab oder Rechtsklick (Menü) und F1–F8 (Kategorie, mehrfach drücken). Ein
  Rechtsklick ohne Ziehen öffnet das Menü, Ziehen verschiebt weiter die Kamera.
- **KI:** neue Hinweis-Arten `HOMING`, `MELEE` und `PLACED`. Cluster-Waffen werden über den
  Einschlag des Hauptgeschosses mit geschätztem Radius/Schaden bewertet (`ai_radius`, `ai_damage`).
  Waffen mit gleicher Flugbahn teilen sich eine Simulation. Dynamit legt die KI nur, wenn sie in der
  Rückzugszeit weit genug weglaufen kann; im Rückzug läuft sie von Zündern weg und springt bei
  Hindernissen (Vorwärtssprung, dann Salto). Pro Zug gibt es eine kleine, deterministische Vorliebe je
  Waffe (±12 %) für Abwechslung. Ergebnis: 8–9 verschiedene Waffen in 20 Seed-Partien.
- **Nicht umgesetzt:** Die KI nutzt Uzi, Feuerfaust, Baseballschläger und Mine zwar (Tests), in den
  20 Testpartien kommen sie aber selten vor, weil sich Gegner auf Zufallskarten selten nahe kommen.

---

### Phase 3 – Objekte, Kettenreaktionen, Kisten (v0.6) · M

| # | Aufgabe |
| --- | --- |
| 3.1 | Objekte als Bodies: Mine (Zünder, Blindgänger-Chance), Ölfass (explodiert, hinterlässt Feuer), Kiste (Fallschirm, Treffer-Explosion) |
| 3.2 | Feuer-System (brennende Flächen, Schaden pro Tick, erlischt), wird von Molotow/Napalm später wiederverwendet |
| 3.3 | Kisten-System: Spawn-Chance pro Runde, Gewichte, Inhalte (Waffe, Gesundheit, Werkzeug, Falle), Einsammeln durch Berührung, Anzeige „+1 Mörser“ |
| 3.4 | Kartenstart: Minen/Fässer laut Schema platzieren (nicht in Startnähe) |
| 3.5 | Statistik-Ereignisse für Ketten („3er-Kette!“) |

**Abnahme:** Kettenreaktion Fass → Mine → Fass im Test deterministisch. Kisten-Gewichte statistisch
korrekt (10 000 Ziehungen, ±2 %). Minen spawnen nie im 40-px-Umkreis eines Wurms.

**Status: umgesetzt (2026-12-09).** Entscheidungslog:

- **Objekte bleiben in Python** (`MapObject` mit Art Mine/Fass/Kiste). Es sind wenige, sie schlafen
  meist, und ihre Terrain-Abfragen laufen ohnehin über den Kernel. Treffer durch Geschosse sind
  trotzdem exakt: Objekte stehen hinter den Würmern in der Zielliste des Geschossschritts
  (`World.hit_targets`). Ein Bazooka-Treffer auf ein Fass funktioniert damit in beiden Backends.
- **Kettenreaktionen** laufen über eine Warteschlange statt Rekursion: Eine Explosion setzt Objekte
  in ihrer Reihenfolge in der Liste ab, deren Explosionen kommen danach. Das ist deterministisch und
  kann nicht überlaufen. Das Ereignis `ChainReaction(count)` zählt die Objekte einer Kaskade (ab 2).
  Das Spiel zeigt „3er-Kette!“, `Match.stats` führt die längste Kette.
- **Minen:** Eine Mine, die von einer Explosion getroffen wird, explodiert sofort (keine Blindgänger
  in Ketten). Nur der Näherungszünder nutzt `mine_fuse` und `mine_dud_chance`. Der Zufall kommt aus
  dem Strom „objects“, Kisten nutzen „crates“.
- **Fässer** haben 25 Lebenspunkte (Explosionsschaden mit Abfall, Feuer). Sie explodieren mit Radius
  52 und werfen 6 Flammen. **Feuer** fällt, bleibt liegen, schadet alle 0,4 s mit 3 Punkten und
  brennt nach 3–5 s aus. Der Zug endet erst, wenn alles erloschen ist.
- **Kisten** fallen zwischen zwei Zügen (einmal pro Zugwechsel gewürfelt, nicht bei Spielende) rund
  220 px über dem Boden am Fallschirm. Der nächste Zug wartet, bis sie liegen. Inhalt: erst Falle
  (`trap_chance`), sonst Art nach Gewichten, dann Waffe/Werkzeug nach `crate_weight` je Waffe.
  Unbegrenzte Waffen haben Gewicht 0. Gesundheit wirkt sofort, Waffen gehen ans Team des Finders.
- **Platzierung:** Minen und Fässer halten mindestens 60 px (Test: 40 px) Abstand zu Würmern und
  18 px zueinander.
- **Ruhezustand:** Objekte schlafen auch, wenn sie langsam in einer Spalte oder an einem Steilhang
  klemmen. Vorher konnte eine Kiste in einer V-Spalte ewig zittern und den Zugwechsel blockieren
  (vom Smoke-Test gefunden).
- **Leistung:** Budget-Szenario Rust ≈ 1,03 (Grenze 1,2), Python ≈ 1,37 (Grenze 1,68). Neue
  Paritätstests decken Splitter, Lenkrakete, Dynamit, Objekte, Feuer, Kisten und hartes Material ab.

---

### Phase 3b – Spielgefühl und Balance (v0.6.x) · M · *aus A.3b*

**Ziel:** Bevor weitere Inhalte kommen, fühlen sich die vorhandenen 16 Waffen gut an und sind nach
Zahlen ausbalanciert. Außerdem ist geklärt, ob Partien auf verschiedenen Rechnern gleich ablaufen.

| # | Aufgabe |
| --- | --- |
| 3b.1 | **Spieltest:** 3 Partien mit echtem pygame (Mensch gegen KI, Hotseat zu zweit, KI gegen KI zuschauen). Notizen nach Vorlage `docs/playtest/VORLAGE.md` (Was nervt? Was ist zu stark/schwach? Was ist unklar?). Neu: **F9 speichert die laufende Partie** (Seed, Schema, Karte, Eingabeprotokoll) als JSON in den Nutzerordner, damit jeder Fehler nachspielbar ist |
| 3b.2 | **Statistik + Balance-Labor** (B.7): `MatchStats`, `source` an Schadensereignissen, CLI `uv run tournament` mit CSV- und Markdown-Ausgabe |
| 3b.3 | **Balance-Durchgang** mit Korridoren: Schaden pro Einsatz jeder normalen Waffe innerhalb 0,6–1,5 × Median (Reserve-/Superwaffen ausgenommen). Eigenschaden-Quote der KI < 15 %. Partien (2 Teams × 3 Würmer) dauern im Mittel 12–30 Züge. Startposition entscheidet nicht (Siegquote Team 1 zwischen 40 und 60 %). Änderungen im Entscheidungslog |
| 3b.4 | **Spielgefühl** (nur Darstellung): Bildschirmwackeln abhängig vom Schaden (abklingend), Trefferstopp 50 ms ab 30 Schaden, Erdbrocken-Partikel in Terrainfarbe aus der Textur, kurz glühender Kraterrand, Wellen auf dem Wasser beim Platschen (überlagerte Impulse), Rauchspur für weggeschleuderte Würmer. Optionen „Effekte: voll / reduziert / aus“ in `settings.json` |
| 3b.5 | **Zug-Zusammenfassung:** Nach jedem Zug 2,5 s ein Banner aus `MatchStats` (Schaden pro Wurm, Tode, Ketten, Kisten), mit beliebiger Taste überspringbar, nicht bei Zügen ohne Ereignis |
| 3b.6 | **Determinismus zwischen Rechnern:** `tests/test_crossplatform.py` spielt eine feste KI-Partie (3 Teams, alle Waffen, Objekte, 15 Züge) und vergleicht den Zustands-CRC mit einem eingecheckten Sollwert. CI-Matrix Windows + Ubuntu, beide Backends. Weichen die Werte ab: eigene deterministische `atan2`/`sin`/`cos` (Polynomnäherung, in Python und Rust gleich) für alle Kernpfade, dokumentiert in ADR-0010 |
| 3b.7 | Fehler und Ärgernisse aus 3b.1 beheben (Zeitbox: 1 Sitzung, Rest in den Rückstand) |

**Abnahme:**

- Ein Turnier mit 200 Partien läuft mit Rust in unter 5 Minuten und erzeugt CSV und Markdown.
  Ein Test prüft Format und Plausibilität an 4 Partien.
- Alle Korridore aus 3b.3 sind erfüllt oder begründet ausgenommen.
- Der Determinismus-Test liefert auf Windows und Linux, mit Rust und mit Python, denselben CRC.
- Die Effekte ändern die Simulation nicht: Dasselbe Eingabeprotokoll ergibt mit „Effekte voll“ und
  „aus“ denselben Endzustand.
- Smoke-Test zeichnet alle Effekte und die Zusammenfassung headless.
- Spieltest-Notizen liegen in `docs/playtest/`.

**Risiken:**

- Trefferstopp darf den festen Zeitschritt nicht verschieben. Er pausiert nur das Zeichnen-Update,
  die Simulation holt danach nicht auf (Akkumulator wird nicht gefüllt).
- Eigene Trigonometrie würde die Rust-Parität erneut berühren. Deshalb erst messen, dann
  entscheiden.

**Status: umgesetzt (2026-12-09).** Entscheidungslog:

- **Salto (Wunsch aus dem Spieltest):** Startgeschwindigkeit (−90, −380) → (−45, −400). Der Salto
  ist jetzt der höchste Sprung (Scheitel ≈ 133 px statt 88 px beim Hochsprung) und landet nur
  30–80 px hinter dem Startpunkt statt ≈ 126 px. Die Drehung dauert 1 s mit weichem Ein- und
  Auslauf. Test: `test_high_jump_and_backflip`.
- **Plattformunabhängige Mathematik sofort statt erst nach Messung (ADR-0010):** Ohne
  Windows-Rechner im Container ließ sich die Abweichung nicht messen. `src/core/dmath.py` ersetzt
  `math.sin/cos/atan2/hypot` in allen Simulationspfaden. Der Sollwert-Test
  `tests/test_crossplatform.py` läuft in beiden Backends; für Windows liegt ein CI-Vorschlag in
  `docs/ci-matrix.example.yml` (die echte `ci.yml` ist für mich schreibgeschützt).
- **Ereignisse mit Quelle:** `Damage`, `WormDied` und `WormDrowned` tragen `source` und `attacker`.
  Ein Wurm merkt sich den letzten Treffer des laufenden Zugs (`last_source`). Ertrinken nach einem
  Bazooka-Treffer zählt als Bazooka-Kill. Fass- und Minenexplosionen zählen auf das Objekt, der
  Verursacher bleibt erhalten.
- **Turnier:** Mehrere Prozesse (`--workers`, Standard: alle Kerne − 1). 200 Partien dauern im
  Container mit 2 Kernen ≈ 270–290 s. Partien ohne Sieger nach 60 Zügen gelten als unentschieden
  (≈ 5 %).
- **Balance-Durchgang:** Erster Lauf: Lenkrakete 2,97 × Median (trifft fast immer), Dynamit 3,9 ×.
  Änderungen: Lenkrakete Schaden 50 → 40, Radius 40 → 36, Wenderate 4,5 → 3,2 rad/s; Dynamit
  75 → 55, Radius 72 → 62. Zweiter Lauf: Züge 24,4, Siegquote Team 1 49 %, Eigen-/Teamschaden 5 %.
- **Korridor-Anpassung (Abweichung vom Plantext):** Waffen mit 1–2 Schuss pro Partie dürfen bis
  3,0 × Median liegen. Sie sind absichtlich stark, und die KI setzt sie nur in idealen Lagen ein:
  Schaden pro Einsatz misst dort die Auswahl der KI, nicht die Waffe. Reserve-Waffen (Fruchtbombe,
  Luftschlag) bleiben ausgenommen. Mit weniger als 15 Einsätzen wird eine Waffe nur berichtet,
  nicht bewertet (Uzi, Feuerfaust, Baseballschläger, Mine kommen bei der KI selten vor).
- **Effekte:** Wackeln (max. 6 px, abklingend), Trefferstopp 50 ms ab 30 Schaden, Erdbrocken, die
  auf dem Terrain liegen bleiben, glühender Kraterrand, Wellen nach Platschern, Rauchspur
  fliegender Würmer. Stufen „voll / reduziert / aus“ in `settings.json` (`options.effects`). Der
  Trefferstopp hält nur die Bildaktualisierung an; ein Test vergleicht den Spielzustand nach
  gleicher Tickzahl mit und ohne Effekte.
- **Zug-Bilanz:** Eine beliebige Taste blendet sie aus *und* wirkt normal weiter. Sonst ginge
  der erste Tastendruck des nächsten Spielers verloren.
- **Offen:** Der echte Spieltest (3b.1) braucht dich. Vorlage: `docs/playtest/VORLAGE.md`, F9
  speichert Partien unter `records/` im Nutzerordner.

---

### Phase 4 – Battle-Einstellungen, Sudden Death, Umwelt (v0.7) · L · *W7*

| # | Aufgabe |
| --- | --- |
| 4.1 | Szene **Battle einrichten**: Teams wählen (vorerst Ad-hoc-Teams), Karte/Generator, Schema wählen. *Grundversion existiert seit Phase 0; hier kommen Generator-Regler, Vorschau und Karten-Code-Eingabe dazu* |
| 4.2 | **Schema-Editor** mit Reitern: Runden · Würmer · Waffen (Tabelle: Munition, Verzögerung, Kiste, Stärke) · Kisten · Terrain · Umwelt · Sudden Death · Regeln. Speichern, Laden, Duplizieren, Zurücksetzen |
| 4.3 | Vorlagen: Standard, Schnell (20 s), Profi (wenig Waffen, kein Wind-Zufall), Chaos (alles verrückt, viele Kisten), Festung (Burgkarten, Bauphase), Nur Werkzeuge (Seil-Rennen) |
| 4.4 | Sudden Death: Auslöser nach Runden-Minuten, Modi Wasser steigt / HP auf 1 / beides / Unentschieden |
| 4.5 | Umweltgefahren: Wasseranstieg pro Runde, Blitz (zufälliger Einschlag pro Runde), Meteoritenschauer, Windböen; Gravitation global |
| 4.6 | Terrain-Optionen: Themen (Erde, Eis rutschig, Mond, Lava, Süßigkeiten), unzerstörbares Terrain, Generator-Regler (Inseln, Höhlen, Plattformen, Rauheit), Wasserspiegel |
| 4.7 | Wechseltimer (Hotseat-Übergabe-Zeit mit „Bereit?“-Bildschirm), Wurmauswahl reihum/frei |
| 4.8 | **Karten-Codes** (B.7): Anzeige im Pausenmenü und auf dem Ergebnisbildschirm („Code kopieren“ in die Zwischenablage über `pygame.scrap`, Fallback: Text zum Abtippen), Eingabefeld im Battle-Setup mit Prüfzeichen-Kontrolle |
| 4.9 | **Party-Regeln:** Schema-Gruppe `party` (an/aus, Liste erlaubter Regeln, „neue Regel alle N Runden“). Regeln als Daten, die Schema-Werte für eine Runde überschreiben: Nur Nahkampf, Doppelter Wind, Kistenregen, Mondschwerkraft, Halbe Zugzeit, Alle Waffen unbegrenzt, Glatteis, Minenfeld (5 Minen zufällig). Ansage als Banner zu Rundenbeginn. Zufall aus dem Strom „party“ |

**Abnahme:** Jede Schema-Option hat einen Test, der ihren Effekt nachweist (parametrisiert).
Gespeichertes Schema lädt identisch (Rundlauf-Test). Ein Schema der Version 1 lädt auch nach einer
Feldergänzung (Migrationstest). Karten-Code: Rundlauf-Test für alle mitgelieferten Karten und
Schemata; ein vertauschtes Zeichen wird erkannt; Code → Partie ergibt dieselbe Karte wie die
Ausgangspartie (CRC). Jede Party-Regel hat einen Effekt-Test und wird nach ihrer Runde
zurückgesetzt.

**Status: umgesetzt (2026-12-09).** Entscheidungslog:

- **Eigene Widgets statt `pygame_gui` (Abweichung von ADR-0004):** Im Container war PyPI
  gesperrt, also kein neues Paket. `src/scenes/ui.py` bietet Listen mit Scrollen, Reitern,
  Texteingabe und Hinweiszeile. `field_items` erzeugt Einträge direkt aus den Metadaten der
  Schema-Felder (min/max/step/choices/multi). So erscheint jede neue Option ohne Zusatzcode im
  Editor.
- **Schema-Editor** mit 10 Reitern. Die Waffentabelle hat pro Waffe eine Zeile, Q/E wechselt die
  Spalte (Munition, Verzögerung, Kiste, Stärke). Mitgelieferte Schemata werden nie überschrieben,
  beim Speichern bekommen sie den Zusatz „(eigen)“.
- **Vorlagen:** Standard, Schnell, Profi, Chaos, Festung, Nur Werkzeuge (Werkzeuge + Nahkampf,
  mit Enterseil seit Phase 6).
- **Zwischen den Zügen** läuft eine feste Reihenfolge: tote Würmer → Kiste → Sudden-Death-Wasser →
  (bei Rundenbeginn) Umweltgefahren und Party-Regel. Danach wird wieder gewartet, bis alles ruht.
  Gefahren treffen also nie mitten im Zug. Zufall kommt aus den Strömen „weather“ und „party“.
- **Sudden Death** zählt simulierte Spielzeit (nicht Echtzeit), damit Replays gleich bleiben.
  Wasser steigt pro Zug, nie über 120 px vom oberen Rand.
- **Themen:** Mond halbiert die Schwerkraft. Eis lässt Würmer nach dem Laufen und nach Landungen
  weiterrutschen (Reibung 25 % Restgeschwindigkeit pro Sekunde), über dieselbe Schrittlogik wie
  das Laufen, also in beiden Backends gleich. Lava und Süßigkeiten ändern nur Farben.
- **Generator:** Inseln, Höhlen, Plattformen, Rauheit. Mit den Standardwerten entsteht bitgenau
  dieselbe Karte wie vorher (Test). Stil „Festung“: zwei Burgen auf Plateaus, Wasserkanal in der
  Mitte, jedes Team startet in seinem Kartendrittel/-hälfte.
- **Freie Wurmwahl** über Taste C, nur bevor der Wurm sich bewegt oder schießt (`select_worm` ist
  ein aufgezeichneter Befehl).
- **Übergabe-Bildschirm** nur zwischen zwei menschlichen Teams. Er hält die Simulation an, die
  Zugzeit läuft erst nach „Bereit?“.
- **KI:** Gibt es keine sinnvolle Aktion (z. B. Bauphase, nur Werkzeuge erlaubt), beendet sie den
  Zug sofort, statt 45 s zu warten.
- **Karten-Codes:** Eigene Schemata stecken als komprimierte Abweichung vom Standard im Code
  (Base32). Ein Code mit eigenem Schema ist deshalb länger (≈ 30–80 Zeichen). Die Zwischenablage
  nutzt `pygame.scrap`; wo das fehlt, steht der Code zum Abschreiben da.
- **Optionen und Tastenbelegung** (eigentlich 10.5) sind schon hier entstanden, weil der
  Optionen-Bildschirm für die Effekt-Stufen aus 3b ohnehin gebraucht wurde.

---

### Phase 5 – Teams und KI-Schwierigkeitsgrade (v0.8) · M · *W6, W8*

| # | Aufgabe |
| --- | --- |
| 5.1 | `TeamProfile` + Speicherung (B.2), mitgelieferte Beispielteams |
| 5.2 | **Team-Editor**: Name, Farbe, Fahne, bis zu 8 Wurmnamen (Zufallsnamen-Würfel), Hut pro Wurm, Grabstein (8 prozedurale Formen), Lieblings-Superwaffe, Sprachpaket für Sprechblasen, Siegestanz, Steuerung Mensch/KI + Stufe |
| 5.3 | Team-Statistik: Spiele, Siege, Kills, Tode, bester Schuss, Lieblingswaffe (automatisch) |
| 5.4 | KI-Profile (B.5) + generischer Planer über `AIHint`; Stufe pro Team im Battle-Setup überschreibbar |
| 5.5 | Sprechblasen + Kommentator-Zeilen nach Ereignissen (Sprachpakete als JSON-Textlisten) |
| 5.6 | Erfolge (lokal, `progress.json`) |
| 5.7 | **KI-Persönlichkeiten** (B.5): Feld im KI-Profil, Auswahl pro KI-Team im Team-Editor, passende Sprechblasen-Zeilen im Sprachpaket |
| 5.8 | **Rache-Gedächtnis:** `Match` merkt sich pro Wurm den letzten Angreifer (aus `Damage.source` + Schütze). Der Wurm schaut wütend, sobald dieser am Zug ist, und bekommt eine Sprechblase („Du schon wieder!“). Die Rächer-KI nutzt es |
| 5.9 | **Handicap pro Team** im Battle-Setup: Gesundheit (50–200 %), Bonus-Startwaffen (Liste), Zugzeit (±50 %). Wird in Statistik und Erfolgen markiert |

**Abnahme:** KI-Turnier-Test (headless, 30 Seeds): Jede höhere Stufe gewinnt gegen die
niedrigere in ≥ 65 % der Partien; Experte trifft auf flachem Gelände bei Windstille ≥ 80 %.
Teams überleben Speichern/Laden und Umbenennen. Persönlichkeiten unterscheiden sich messbar im
Turnier (z. B. Pyromane: höchster Anteil Ketten; Feigling: niedrigste Eigenschaden-Quote).
Rache-Ziel und Handicap haben Logiktests.

**Status: umgesetzt (2026-12-09).** Entscheidungslog:

- **Team-Profile** (`src/core/teams.py`) liegen als JSON im Nutzerordner `teams/` (Name = Profil-ID).
  Sechs Beispielteams werden mitgeliefert, darunter Team Rot/Blau und KI-Teams aller Stufen.
  Ein bearbeitetes Beispielteam wird als eigene Kopie gespeichert.
- **KI-Stufen anders als in B.5:** Mit der genaueren Schussausführung (Zielwinkel exakt,
  Ladestärke auf den nächsten Frame gerundet) lagen die Stufen zu nah beieinander. Endwerte für
  Streuung und Windwissen: Anfänger 0,4/0 %, Leicht 0,16/40 %, Mittel 0,09/70 %, Schwer 0,03/90 %,
  Experte 0,004/100 %. Suchraster wie in B.5, Experte kennt alle Waffen. Ergebnis (30 Partien je
  Paar, 2 × 2 Würmer, Seiten getauscht): 25:5, 22:8, 25:5, 25:5 für die höhere Stufe. Experte
  trifft auf flachem Gelände ohne Wind 20 von 20. Der Turnier-Test braucht ≈ 2 Minuten und läuft
  nur mit `PY_WORMS_SLOW=1` (Rust-Kernel).
- **Persönlichkeiten** wirken als Faktoren in der Bewertung (B.5). Jede hat einen eigenen Test mit
  messbarem Unterschied.
- **Rache-Gedächtnis:** `Match.revenge` merkt pro Wurm den letzten gegnerischen Angreifer. Das
  Gesicht runzelt die Stirn, wenn dieser am Zug ist, und es gibt eine Sprechblase.
- **Handicap** pro Team im Battle-Setup: Gesundheit 50–200 %, Zugzeit 50–150 %, optional +1
  Lieblings-Superwaffe.
- **Statistik und Erfolge** schreibt `progress.finish_match` beim Spielende: Team-Statistik nur
  für Teams mit Profil, Erfolge nur, wenn ein menschliches Team mitspielt (12 Erfolge in
  `progress.json`).
- **Sprechblasen** kommen aus vier Sprachpaketen (`assets/voices/`) und sind rein kosmetisch
  (eigener Zufall).

**Status Phase 5b: umgesetzt (2026-12-09).** Entscheidungslog:

- **Eine Datei enthält die ganze Partie** (B.7). Befehle werden lauflängenkodiert gespeichert
  (dieselbe Laufbewegung über viele Ticks = ein Eintrag). Eine Partie mit 30 Zügen bleibt so
  unter 100 KB.
- **Wer ist wer:** Der Ersteller ist Spieler 0 (Team 1), der Empfänger Spieler 1. Die Zuordnung
  steht in `remote/spieler.json`. KI-Teams spielt der Rechner ihres Besitzers.
- **Ablauf:** Öffnen spielt alle Züge unsichtbar nach und prüft jede Prüfsumme. Die Züge des
  Gegners seit dem eigenen letzten Zug werden sichtbar abgespielt (Taste = überspringen). Am Ende
  des eigenen Zugs wird die Datei gespeichert und der Ordner geöffnet. Dateien lassen sich ins
  Fenster ziehen (`DROPFILE`) oder per Pfad öffnen.
- **Abweichung:** Stimmt eine Prüfsumme nicht, bricht die Partie mit Zugnummer, Version und
  Physik-Backend beider Seiten ab, statt falsch weiterzulaufen.
- **Nicht umgesetzt:** 5b.6 (Ordner automatisch beobachten). Der Menüpunkt „Ordner öffnen“ und
  die Liste der Partien decken den Ablauf ab; das Beobachten bringt mit Cloud-Ordnern viele
  Sonderfälle (halb synchronisierte Dateien).

---

### Phase 5b – Partien per Datei (v0.8.x) · M · *aus A.3b*

**Ziel:** Zwei Menschen an verschiedenen Orten spielen eine Partie, indem sie nach jedem Zug eine
kleine Datei austauschen (Mail, Messenger, geteilter Ordner). Es gibt keinen Server und keine
Netzwerk-Abhängigkeit.

| # | Aufgabe |
| --- | --- |
| 5b.1 | Zugdatei-Format (B.7) mit Laden, Speichern und Migration; Zustands-CRC über Terrain, Würmer, Objekte, Feuer, Munition und Phase |
| 5b.2 | **Ablauf im Menü:** „Fernpartie“ → Neue Partie (Teams als „hier“ oder „fern“ markieren, Karte, Schema) → eigener Zug → Datei wird gespeichert, Ordner öffnet sich. „Zug laden“ (Dateidialog bzw. Ziehen ins Fenster per `DROPFILE`) → das Spiel spielt den gegnerischen Zug als Replay ab (überspringbar) → eigener Zug |
| 5b.3 | **Sicherheit gegen Abweichungen:** CRC nach jedem nachgespielten Zug prüfen. Bei Abweichung: klare Meldung mit Zugnummer, Spielversion und Physik-Backend beider Seiten, Partie wird nicht fortgesetzt |
| 5b.4 | **Versionen:** Abweichende Spielversion → Warnung. Abweichender Kernel ist erlaubt, wenn 3b.6 Gleichheit nachgewiesen hat |
| 5b.5 | Liste offener Fernpartien (Nutzerordner `remote/`) mit „Du bist dran“ und letztem Zugdatum |
| 5b.6 | Optional: Ordner beobachten. Liegt eine neue Zugdatei in einem gewählten Ordner (z. B. Dropbox), meldet das Hauptmenü sie |

**Abnahme:** Ein Test spielt eine Partie über 10 Züge zwischen zwei getrennten `Match`-Instanzen,
die nur Zugdateien austauschen. Der Endzustand ist identisch mit derselben Partie im Hotseat.
Eine manipulierte Datei (geänderter Befehl) wird über den CRC erkannt. Die Datei einer 30-Züge-
Partie ist kleiner als 100 KB. Der CI-Test aus 3b.6 läuft auch mit einer Zugdatei.

**Risiko:** Ist 3b.6 auf Windows und Linux nicht gleich, funktionieren Fernpartien nur zwischen
gleichen Systemen. Das wird dann in der Partie angezeigt, statt still falsch zu laufen.

---

### Phase 6 – Werkzeuge mit eigener Physik (v0.9) · L · *W5 Teil 2*

| # | Aufgabe |
| --- | --- |
| 6.1 | **Prototyp Enterseil** (zeitbox: 2 Sitzungen): Seil haftet an Terrain, Pendelphysik, Ein-/Ausholen, Loslassen, mehrfaches Anheften, Waffe am Seil abfeuern. *Abbruchkriterium:* Wenn das Seil im Prototyp nicht stabil ist, wird die vereinfachte Variante „Kletterhaken“ (gerade Zugbewegung) gebaut |
| 6.2 | Bungee, Jetpack (Treibstoff), Lötlampe, Presslufthammer, Bohrer |
| 6.3 | Zug-Modifikatoren: Wenig Gravitation, Doppelschaden, Schnelles Laufen, Lasersicht, Zug aussetzen, Kapitulieren, Wurm wählen |
| 6.4 | KI (Stufe Experte) nutzt Teleporter und Jetpack, um Kills/Kisten zu erreichen |

**Abnahme:** Seil-Tests (Länge bleibt beim Pendeln konstant ±2 px; Ankerpunkt verschwindet bei Explosion → Wurm fällt). „Nur Werkzeuge“-Vorlage spielbar.

**Status: umgesetzt (2026-12-09).** Entscheidungslog:

- **Enterseil ohne Fallback:** Das Seil ist eine starre Pendel-Projektion (`src/core/tools.py`):
  Schwerkraft und Tangentialschub integrieren, danach zurück auf den Kreis um den Anker. Die Länge
  bleibt im Test über 4 s Pendeln innerhalb ±2 px. Der Kletterhaken-Fallback war nicht nötig.
  Links/Rechts schaukeln, Hoch/Runter holen ein/aus, Springen lässt los. Das Seil lässt sich in der
  Luft neu schießen, Waffen gehen am Seil. Verschwindet der Anker (Explosion), fällt der Wurm.
  Beim Zugende wird das Seil immer gelöst.
- **Bungee** wird scharf geschaltet und fängt beim nächsten Verlassen des Bodens mit einer
  gedämpften Feder (Ruhelänge 40 px) auf. **Jetpack:** 5 s Treibstoff, Hoch = Schub, Seiten = Schub
  seitlich. Nochmal „feuern“ schaltet es kostenlos ab.
- **Graben:** Lötlampe (Blickrichtung, 15 Schaden bei Berührung), Presslufthammer (senkrecht,
  schleudert Nachbarn weg), Bohrer (in Zielrichtung, auch in der Luft). Alle beenden den Zug.
- **Zug-Modifikatoren** gelten bis zum Zugende (`Match.turn_mods`) und beenden den Zug nicht.
  Ausnahmen sind „Zug aussetzen“ und „Kapitulieren“ (alle eigenen Würmer scheiden aus).
  Doppelschaden verdoppelt die Stärke des nächsten Schusses. Ein Modifikator zählt nicht als
  „gehandelt“, damit „Wurm wählen“ danach noch geht.
- **KI 6.4:** Experte nutzt Werkzeuge nur, wenn kein Schuss Punkte bringt. Dann teleportiert er auf
  die nächste Kiste oder fliegt mit dem Jetpack ≈ 2 s auf den nächsten Gegner zu und plant neu.
  Werkzeuge haben keinen KI-Hinweis; der Test prüft „Kategorie Werkzeug ⇔ kein Hinweis“.
- **Waffenmenü** bricht lange Kategorien nach 10 Zellen um. Neue Werkzeug-Icons sind gezeichnet;
  dazu kommen Seil-/Bungee-Linie, Jetpack-Flamme, Bohrfunken und die Lasersicht.
- Die Golden-CRC ändert sich, weil die Kistenverteilung neue Einträge hat.

---

### Phase 7 – Verrückte Waffen und Tiere (v0.10) · L · *W5 Teil 3*

| # | Aufgabe |
| --- | --- |
| 7.1 | Läufer-Baustein (läuft, springt über Hindernisse, Zündung per Taste/Zeit): Sprengschaf, Wanderkuchen, Hüpf-Häschen |
| 7.2 | Lenkbare Flieger: Raketen-Schaf (Pfeiltasten lenken, Treibstoff), Kamikaze |
| 7.3 | Graber und Schwärme: Maulwurfbombe, Bienenschwarm |
| 7.4 | Verrückt: Gummiente, Schwarzes Loch, Tauschgranate, Diskokugel, Klavier, Gravitationsumkehr, Ballonbombe, Magnet, Verwandlungsstab, Kühlschrank-Regen, Napalmschlag, Gasgranate, Molotow, Minigun, Präzisionsgewehr, Bogen, Haftmine, Konfetti-Bombe |
| 7.5 | Superwaffen-Regeln (Schema-Schalter, Lieblings-Superwaffe aus dem Team-Profil) |

**Abnahme:** Jede Waffe hat Test + Icon + KI-Hinweis oder ist bewusst als „KI nutzt nicht“
markiert. Leistungsbudget hält mit 3 aktiven Läufern + Bienenschwarm.

**Status: umgesetzt (2026-12-10).** Entscheidungslog:

- **Akteure statt Kernel-Erweiterung:** Läufer, Flieger, Maulwurf, Bienen und die Flächeneffekte
  sind *Akteure* (`src/core/actors.py`). Das ist reines Python über den Gelände-Abfragen, mit
  dmath und dem Welt-RNG, für beide Backends gleich. Der Rust-Kernel bleibt bei Version 5.
  Die Welt wartet auf Akteure (`is_settled`). Solange ein steuerbarer Akteur lebt, läuft die
  Rückzugszeit nicht ab.
- **Steuerung:** Die Feuertaste (Befehl `trigger`) zündet Schaf, Kuchen, Häschen, Maulwurf und
  Raketen-Schaf und klinkt die Ballonbombe aus. Links/Rechts lenken nur das Raketen-Schaf. Läufer
  gehen bei Kontakt mit einem Gegner selbst hoch. Das ist eine Abweichung vom Klassiker: so
  bleiben sie für die KI planbar und laufen nicht durch Würmer hindurch.
- **Wirkung beim Aufschlag** über den Waffen-Parameter `effect` (`src/core/impacts.py`): fire,
  swap, stick_mine, arrow, confetti und actor. Feuer von Molotow und Napalm zählt jetzt für die
  Waffe, die es gelegt hat (Statistik).
- **Deutungen der Waffenliste:** Klavier fällt am Zielpunkt durch den Boden (5 Explosionen).
  Gravitationsumkehr dreht die Schwerkraft für 1,2 s. Verwandlungsstab: Der getroffene Wurm wird
  zum Frosch und setzt seinen nächsten Zug aus. Magnet zieht Minen, Fässer und Kisten heran.
  Kühlschrank-Regen und Napalmschlag sind Luftschlag-Varianten.
- **KI:** Läufer bekommen den neuen Hinweis `WALKER` (Trockenlauf des Wegs). Raketen-Schaf und
  Bienen werden wie Direktschüsse bewertet, die übrigen über SIMULATE/TARGET_POINT. Bewusst nicht
  genutzt (Grund in `params["ai_skip"]`): Kamikaze, Maulwurf, Tausch, Gravitation, Ballon,
  Magnet, Verwandlungsstab, Haftmine. Ein Test erzwingt „kein Hinweis ⇔ Begründung“.
- **Munition:** Im Standard-Schema starten alle Phase-7-Waffen außer dem Sprengschaf mit 0
  Schuss, kommen also nur aus Kisten. Das Chaos-Schema verteilt sie. So bleibt die Balance aus 3b
  im Standard-Schema unangetastet.
- **Superwaffen (7.5):** Schwarzes Loch, Klavier, Kühlschrank-Regen, Napalm und Bienenschwarm.
  Schema-Schalter `rules.super_weapons` (normal / nur aus Kisten / aus) und
  `rules.favorite_super` (jedes Team erhält einmal seine Lieblings-Superwaffe aus dem Profil).
- **Budget:** Der Test mit 3 Läufern und 8 Bienen misst unter 4 ms pro Simulationsschritt.
- **Befund für Phase 10:** Ein Turnier mit 60 Partien im Standard-Schema liegt bei ≈ 35 Zügen pro
  Partie, außerhalb des Korridors 12–30. Das gilt schon für den Stand nach Phase 5b und kommt aus
  dem Neu-Tuning der KI-Stufen. Phase 7 verändert es nicht (34,6). Der Balance-Pass in Phase 10
  zieht das gerade.

---

### Phase 8 – Karten-Editor (v0.11) · M · *W4*

| # | Aufgabe |
| --- | --- |
| 8.1 | Szene **Editor**: Leinwand mit Kamera und Zoom, Werkzeuge Pinsel/Radierer (Größe), Rechteck, Ellipse, Polygon, Füllen, unzerstörbarer Pinsel |
| 8.2 | Generator-Start: „Neue Insel“ mit den Reglern aus 4.6 als Ausgangspunkt |
| 8.3 | Objekte platzieren: Startpunkte (pro Team oder frei), Minen, Fässer, Kisten, Missionsziele (Markierungen mit ID für Phase 9) |
| 8.4 | Thema, Wasserspiegel, Hintergrund wählen; Rückgängig/Wiederholen (Befehlsstapel, 50 Schritte) |
| 8.5 | Speichern/Laden im Kartenformat (ADR-0005), PNG-Import (eigene Zeichnungen) |
| 8.6 | „Testspielen“-Knopf: startet ein Schnellspiel direkt auf der Editor-Karte |

**Abnahme:** Gespeicherte Karte lädt pixelgenau. Rückgängig über 50 Schritte stellt den
Ausgangszustand her. Editor-Smoke-Test zeichnet, platziert, speichert und startet ein Match.

**Status: umgesetzt (2026-12-10).** Entscheidungslog:

- **Eigener PNG-Codec im Kern** (`src/core/png.py`, 8 Bit, alle Filter beim Lesen). Damit
  laufen das Kartenformat und der Rundlauf-Test ohne pygame. Für den Import fremder Bilder in
  beliebigen Formaten liest der Editor über pygame (`maps.read_picture`).
- **Kartenformat** wie ADR-0005 (`src/core/mapfile.py`): `terrain.png` (Alpha = Boden, Farbe =
  Textur, nur bei importierten Bildern genutzt), `indestructible.png`, `map.json` mit Version,
  Thema, Wasserspiegel, Startpunkten (Team oder frei), Objekten (Mine/Fass/Kiste) und Markern
  (`id`, Position, Radius) für Phase 9. Eigene Karten liegen im Datenordner unter `maps/<name>/`,
  mitgelieferte unter `assets/maps/<name>/`. Beide erscheinen in der Kartenauswahl.
- **Match mit Layout:** `Match.create(..., layout=MapData)`. Feste Team-Startpunkte gehen vor,
  dann freie Startpunkte, dann der Generator. Karten-Objekte kommen zusätzlich zu den
  Zufallsobjekten des Schemas. Thema und Wasserspiegel der Karte gehen vor dem Schema.
- **Editor-Dokument ohne pygame** (`src/core/editor.py`). Jede Änderung ist ein Rückgängig-Schritt
  aus geändertem Rechteck vorher/nachher (zlib) und Metadaten. Ein Pinselstrich ist ein Schritt.
  Es gibt höchstens 50 Schritte. Füllen ist eine Scanline-Flutfüllung.
- **Bedienung:** Werkzeuge über die Tasten 1–0 oder die Werkzeugleiste. Rechte Maus verschiebt
  die Ansicht bzw. schließt das Polygon, das Mausrad zoomt (0,5×/1×/2×). „Neue Insel“ (G) nutzt
  den Generator mit den Reglern aus 4.6. F5 startet ein Testspiel gegen die KI. Esc im Spiel
  führt zurück in den Editor (`MatchScene.exit_scene`).
- Der Editor zeichnet das Terrain mit demselben `TerrainView` wie das Spiel. Geänderte Bereiche
  werden als „Krater“ neu gezeichnet, das Generieren baut die Ansicht neu.

---

### Phase 9 – Missionen, Tutorials, Kampagne (v0.12 → v0.14) · L · *W9, W10*

| # | Aufgabe |
| --- | --- |
| 9.1 | Missionssystem (ADR-0007): Ziele `alle_besiegen`, `wurm_ueberlebt`, `kiste_einsammeln`, `position_erreichen`, `ueberleben_runden`, `ziel_zerstoeren`, `in_runden`; Trigger auf Ereignisse; Aktionen `nachricht`, `kamera`, `kiste_spawnen`, `wasser_steigen`, `waffe_geben`, `team_spawnen`, `sieg`/`niederlage` |
| 9.2 | Briefing-, Pausen- und Ergebnis-Bildschirm mit Medaillen (Bronze = geschafft, Silber/Gold = optionale Ziele/Rundenzahl) |
| 9.3 | **Tutorials (8)**: 1 Laufen & Springen (alle 3 Sprünge) · 2 Zielen & Bazooka · 3 Wind lesen · 4 Granate, Zünder & Abprall · 5 Werkzeuge: Teleporter, Brückenteil, Fallschirm · 6 Enterseil-Parcours · 7 Kisten, Minen & Fässer · 8 Superwaffen & Sudden Death. Mit Hinweis-Overlay („Drücke Rücktaste“), Schritt-Triggern und Wiederholen |
| 9.4 | **Kampagne**: 4 Kapitel × 5 Missionen (+ Bosskampf pro Kapitel) mit thematischen Karten (Erde, Eis, Mond, Lava). Freischaltungen von Waffen, Hüten und Grabsteinen. Fortschritt in `progress.json` |
| 9.5 | Kampagnenkarte als Szene (Kapitelpfad, Medaillen) |

**Abnahme:** Jede Mission ist headless lösbar (Test steuert ein Skript-Eingabeprotokoll) und
verlierbar. Tutorials setzen kein Vorwissen voraus (manueller Test mit einer Person, die das Spiel
nicht kennt). Fortschritt bleibt nach Neustart erhalten.

**Status: umgesetzt (2026-12-10).** Der Test mit einer Person, die das Spiel nicht kennt, ist
noch offen. Entscheidungslog:

- **Missionssystem** nach ADR-0007 (`src/core/missions.py`). Missionen sind JSON in
  `assets/missions/` (`tutorial/`, `kampagne/`). Karte: Generator mit Seed, „flach“ mit Blöcken,
  Lücken und Decken, oder ein Editor-Karten-Ordner. Dazu Schema-Overrides, Teams (erstes Team =
  Spieler), Objekte, Marker, Ziele, Trigger und Tutorial-Schritte. Positionen ohne `y` landen
  automatisch auf dem nächsten Boden über Wasser.
- **Ziele:** alle sieben aus dem Plan. `wurm_ueberlebt` und `in_runden` gelten als „halten“: Sie
  scheitern, wenn verletzt, und blockieren den Sieg nicht. Optionale Ziele ergeben Silber, Silber
  in höchstens `gold_runden` Runden ergibt Gold, ein Sieg Bronze. Jede Mission hat `max_runden`.
  Danach ist sie verloren, so bleibt Abwarten nie ein Sieg.
- **Trigger:** gemeinsame Bedingungen für Trigger und Tutorial-Schritte (runde, position,
  sprung, waffe, schuss, schaden, kiste, gegner_tot, explosion_bei, objekt_weg). Wiederholende
  Trigger (`"einmal": false`) feuern höchstens einmal pro Runde. Dazu alle acht Aktionen aus dem
  Plan; `team_spawnen` ergänzt Würmer eines bestehenden Teams.
- **„Lösbar“ heißt:** Ein Test-Bot (`src/core/mission_bot.py`) spielt das Spieler-Team über die
  normalen Befehle. Er läuft und springt zu Markern und Kisten oder teleportiert, macht die
  verlangten Sprünge und Waffenwahlen und lässt sonst die Experten-KI schießen. Missionsziele
  gibt er als Zusatz-Zielpunkte an die KI (`match.ai_goals`). Eine Mission gilt als lösbar, wenn
  der Bot sie mit einem von vier Seeds gewinnt. **„Verlierbar“:** Ein Spieler, der jeden Zug
  aussetzt, verliert jede Mission. Alle 32 Missionen laufen mit `PY_WORMS_SLOW=1`, der normale
  Testlauf nimmt die Tutorials und je Kapitel die erste Mission. Statt aufgezeichneter
  Eingabeprotokolle nutzt der Test diesen Bot; das ist eine bewusste Abweichung, weil Protokolle
  bei jeder Balance-Änderung neu aufgenommen werden müssten.
- **Tutorials (8)** mit Hinweis-Leiste und Schritten. Die Gegner sind passive Zielpuppen
  (KI-Stufe `passiv`). Die Flut-Missionen haben einen sicheren Turm, damit Aussitzen ohne
  Werkzeuge verliert.
- **Kampagne:** 4 Kapitel (Erde, Eis, Mond, Lava) × 5 Missionen + Boss. Die Missionen schalten
  nacheinander frei. Ein Boss schaltet eine Waffe frei (in späteren Missionen +1 Schuss), dazu
  einen Hut und einen Grabstein. Dafür gibt es vier neue Hüte und Grabsteine, die der
  Team-Editor erst nach dem Freischalten anbietet. Medaillen stehen in `progress.json`
  (`campaign`), erledigte Tutorials unter `tutorials`.
- **Szenen:** Tutorial-Liste, Kampagnenkarte (Kapitelpfad mit Medaillen), Briefing,
  Missions-Match (Ziele rechts oben, Hinweis unten, Marker eingeblendet), Ergebnis mit Medaille,
  „Weiter“ und „Nochmal“.

---

### Phase 10 – Spaß und Politur → 1.0 · M

| # | Aufgabe |
| --- | --- |
| 10.1 | Prozeduraler Sound (Synth: Explosion, Wurf, Platschen, Quietschen, Kistenlandung), Lautstärke in Optionen, stumm bei fehlendem Audio-Gerät |
| 10.2 | Zeitlupe/Kill-Kamera bei großen Momenten, Replay der letzten Runde (aus Eingabeprotokoll) |
| 10.3 | Spielmodi König des Hügels, Kopfgeld, Schatzsuche (über Missionsziele realisiert) |
| 10.4 | Tägliche Herausforderung |
| 10.5 | Gamepad-Unterstützung, Tastenbelegung in Optionen |
| 10.6 | Leistungs- und Abschluss-Balance mit dem Turnier aus 3b (jetzt alle ca. 45 Waffen), PyInstaller-Build prüfen (inkl. Rust-Kernel in der exe) |
| 10.7 | **Zuschauermodus:** Hinter dem Hauptmenü läuft eine KI-gegen-KI-Partie (zufällige Karte, Effekte reduziert, ohne HUD). Nach Spielende startet automatisch eine neue |
| 10.8 | **GIF-Export:** „Letzte Runde als GIF“ im Pausen- und Ergebnisbildschirm. Spielt das Eingabeprotokoll unsichtbar nach, rendert jedes zweite Frame in halber Auflösung und schreibt eine GIF mit Pillow (neue optionale Abhängigkeit) in den Nutzerordner `clips/` |
| 10.9 | **Barrierefreiheit:** 2 farbenblind-taugliche Paletten, Teams zusätzlich mit Muster (Streifen/Punkte) an Lebensbalken und Namen, HUD-Skalierung 100/125/150 %, „Effekte reduziert“ aus 3b.4, Zielhilfe-Linie (optional) |

**Abnahme 1.0:** Alle Wünsche W1–W10 sind abgedeckt und getestet, Build startet auf einem Rechner
ohne Python, 60 FPS bei 4 Teams × 4 Würmern auf der Referenzmaschine. GIF einer 30-s-Runde ist
kleiner als 8 MB. Zuschauermodus läuft 10 Minuten ohne Hänger (Smoke-Test mit Zeitraffer).

**Status: umgesetzt (2026-12-10).** Offen sind die Prüfungen am echten Rechner: exe ohne Python
starten und 60 FPS bei 4 × 4 Würmern auf der Referenzmaschine. Entscheidungslog:

- **10.1 Sound:** `src/audio/synth.py` erzeugt acht Klänge (Explosion groß/klein, Wurf, Schuss,
  Platschen, Quietschen, Kistenlandung, Einsammeln) als 16-Bit-PCM, deterministisch und ohne
  Dateien. `SoundPlayer` spielt sie zu Ereignissen mit der Lautstärke aus den Optionen. Ohne
  Audiogerät oder ohne `pygame.mixer` bleibt das Spiel stumm, statt abzustürzen.
- **10.2 Kill-Kamera:** Bei Tod, Ertrinken, Kettenreaktion ab 3 oder einer Explosion ab 60
  Schaden läuft die Welt 1,2 s mit 35 % Tempo, die Kamera springt hin. Das ist reine Darstellung,
  die Simulation bleibt im festen Takt. **Wiederholung (R in Pause/Spielende):** Zu jedem Zugbeginn
  speichert die Szene eine Kopie des Matchs (`copy.deepcopy`, ≈3 ms; `Terrain.__deepcopy__`
  vergisst die native Adresse). `ReplayScene` spielt ab dort die aufgezeichneten Befehle nach.
- **10.3 Modi** (`src/core/modes.py`, Schema `rules.mode` und `rules.mode_points`):
  - König des Hügels: Wer seinen Zug am höchsten Punkt im mittleren Kartenteil beendet, bekommt
    einen Punkt.
  - Kopfgeld: Ein Gegner trägt das Kopfgeld und bringt 3 Punkte, andere Kills bringen 1 Punkt.
  - Schatzsuche: Eine Kiste liegt in einer Höhle knapp unter der Oberfläche, wer sie hebt, gewinnt.

  Abweichung: Die Modi nutzen nicht die Missions-Engine, sondern einen eigenen kleinen Runner nach
  demselben Muster. Missions-Ziele kennen keine Team-Punkte.
- **10.4 Tägliche Herausforderung:** Das Datum bestimmt Seed, Thema und eine Besonderheit
  (Sturm, Minenfeld, Kistenregen, wenig Leben). Es spielen 3 Würmer gegen zwei starke KI-Teams.
  Punkte = Schaden + 300 für den Sieg + 10 je Runde unter 30. Der Bestwert pro Tag steht in
  `progress.json`.
- **10.5 Gamepad** (`src/gamepad.py`): Tasten, Steuerkreuz und linker Stick werden zu den Tasten
  der aktuellen Belegung. Gehaltene Richtungen zählen in `Controls.held` mit. So funktionieren
  alle Szenen und die Tastenbelegung unverändert.
- **10.6 Balance:** Das Turnier misst jetzt standardmäßig auf Stufe „schwer“ (`BALANCE_LEVEL`).
  Das entspricht der vollen KI-Stärke, mit der die Korridore in 3b festgelegt wurden. Auf
  „mittel“ verfehlen die Partien den Zug-Korridor wegen der absichtlich ungenauen KI (35 Züge).
  Das Sprengschaf ist abgeschwächt (55/55). Das Build-Skript nutzt `os.pathsep` für
  `--add-data` und läuft damit auch außerhalb von Windows; die Missionen liegen unter `assets/`
  und kommen mit.
- **10.7 Zuschauermodus:** Hinter dem Hauptmenü läuft eine KI-Partie mit zufälligem Thema und
  reduzierten Effekten, ohne HUD und Ton, abgedunkelt. Sie lässt sich in den Optionen abschalten.
  Nach Spielende oder 4 Minuten folgt eine neue Partie.
- **10.8 GIF (G in Pause/Spielende):** wie geplant jedes zweite Bild in halber Auflösung. Zwei
  Ergänzungen halten 30 s unter 8 MB: eine gemeinsame 64-Farben-Palette und eine ruhige Kamera, die
  springt statt gleitet. Der Smoke-Test misst ≈ 4,3 MB. Pillow bleibt optional, ohne Pillow
  erscheint ein Hinweis.
- **10.9 Barrierefreiheit:** zwei farbenblind-taugliche Paletten (Okabe-Ito bzw. für
  Blau/Gelb-Schwäche), Team-Muster unter Name und Lebenspunkten, HUD-Skalierung 100/125/150 %
  (Layout auf kleinerem virtuellen Bildschirm, dann vergrößert) und eine optionale Ziellinie.
- **Nachtrag nach dem ersten Spieltest:**
  - Die Waffen-Icons sind jetzt gemalte PNGs (128 × 128, `assets/icons/`) mit Umriss, Verlauf,
    Glanz und Schatten. Sie sind mit `scripts/make_icons.py` (cairo) reproduzierbar. Menü und HUD
    zeigen sie in 38–40 px. Fehlt eine Datei, zeichnet das Spiel die alte Vektorform.
  - Esc beendet ein laufendes Spiel nicht mehr. Esc pausiert, ein zweites Esc setzt fort.
    Verlassen geht nur über den Punkt „Spiel verlassen“ im Pausenmenü (mit Wiederholung und GIF).
    Nach Spielende führen Esc oder Enter wie bisher zurück.
  - Hauptmenü neu gestaltet:
    - Die KI-Partie läuft unverdunkelt rechts. Links liegt eine dunkle, auslaufende Fläche mit
      dem Logo „py-worms“ als Inselstück (Erde, Graskante, Krater).
    - Das Menü ist in „Spielen“ (mit Fortschritt je Eintrag) und „Werkstatt“ (zweispaltig)
      gegliedert. Das rote Fadenkreuz aus dem Match ist der Cursor und gleitet zur Auswahl; mit
      Effekten aus springt es direkt.
    - Die Schriften Archivo Black und Fira Sans (SIL OFL) liegen unter `assets/fonts`.

---

### C.2 Zusammenfassung der Reihenfolge

| Version | Phase | Spürbarer Nutzen |
| --- | --- | --- |
| 0.3 | Fundament | (intern) alles Weitere wird schneller |
| 0.4 | Bewegung, Animation, Kollision | Würmer fühlen sich lebendig an |
| 0.4.x | Rust-Kernel | Luft für viele Objekte und eine genauere KI |
| 0.5 | Waffen-Welle 1 ✔ | 16 Waffen, Waffenmenü |
| 0.6 | Objekte & Kisten ✔ | Ketten, Kisten, Minen |
| 0.6.x | Spielgefühl & Balance | Treffer mit Wucht, faire Waffen, Turnier-Werkzeug |
| 0.7 | Battle-Einstellungen & Umwelt | jedes Spiel anders einstellbar, Karten-Codes, Party-Regeln |
| 0.8 | Teams & KI-Stufen | eigene Teams, faire KI mit Persönlichkeit, Handicap |
| 0.8.x | Partien per Datei | Mehrspieler über Distanz ohne Server |
| 0.9 | Werkzeuge | Seil, Jetpack, Bungee |
| 0.10 | Verrückte Waffen | ca. 45 Waffen insgesamt |
| 0.11 | Karten-Editor | eigene Welten |
| 0.12–0.14 | Missionen, Tutorials, Kampagne | Einzelspieler-Inhalt |
| 1.0 | Spaß & Politur | Sound, Replays, Modi, Zuschauermodus, GIFs, Barrierefreiheit |

### C.3 Offene Fragen (mit meiner Standardannahme)

1. **Sound:** prozedural erzeugt (Annahme) oder eigene Sounddateien?
2. **Grafikstil:** bleibt prozedural gezeichnet (Annahme). Eigene Sprites später optional über `assets/sprites/`.
3. **Steuerung:** Klassiker-Belegung wie oben (Annahme), frei belegbar ab Phase 10.
4. **Kampagnen-Ton:** humorvoll mit eigener kleiner Geschichte (Annahme), z. B. „Die Würmer erobern die vier Elemente zurück“.
5. **Maximale Teamanzahl:** 8 Teams × 8 Würmer (Annahme), Leistungsbudget wird darauf ausgelegt.
6. **`pygame_gui` als neue Abhängigkeit** für Editoren und Formulare (Annahme, ADR-0004). Alternative: eigenes Mini-Widget-Set.
7. **Wer spielt hauptsächlich?** Annahme: Hotseat mit Freunden/Familie und allein gegen die KI.
   Wenn Fernpartien wichtiger sind, rückt Phase 5b direkt hinter Phase 4.
8. **Veröffentlichung:** Annahme: nach 1.0 als exe (z. B. itch.io). Bis dahin bleibt es ein privates
   Projekt, der Browser-Spike (Teil D) erst danach.
9. **Stärke der Effekte:** Annahme: Standard „voll“, aber dezent (Wackeln max. 6 px). Abschaltbar.
10. **Neue optionale Abhängigkeit Pillow** nur für den GIF-Export (Annahme). Ohne Pillow ist der
    Knopf ausgegraut.

---

## Teil D – Nach 1.0 (bewusst später)

> **Fortsetzung:** Die nächsten Phasen (11–15, v1.1 → 2.0) stehen in
> [`IMPLEMENTATION_PLAN_2.md`](IMPLEMENTATION_PLAN_2.md).

| Thema | Erster Schritt | Warum später |
| --- | --- | --- |
| **Browser-Version (pygbag)** | Spike: Schnellspiel ohne Rust im Browser, 60 FPS mit 2×3 Würmern messen | Rust-Kernel fehlt im Browser; Dateizugriff, Audio und Leistung ungeklärt |
| **Live-Mehrspieler (LAN/Online)** | Lockstep über dieselben Befehle wie die Zugdateien aus 5b, Relais-Server minimal | Braucht Netzcode, Verbindungsabbrüche, Latenzausgleich |
| **Nachrutschendes Terrain** | Lose Pixel-Inseln nach Explosionen erkennen (Flutfüllung) und als fallende Körper simulieren | Leistung und Rust-Parität; ändert das Spielgefühl grundlegend |
| **Fahrzeuge und Geschütze** | Ein stationäres Geschütz als Kartenobjekt | Neue Steuerung, neue KI |
| **Waffen-Basteln** | Kisten-Teile + Rezeptliste als Daten | Erst sinnvoll, wenn das Kistensystem im Spieltest überzeugt |
| **Mod-Ordner** | Waffen-Definitionen als JSON aus dem Nutzerordner laden (Register erlaubt das schon) | Sicherheits- und Kompatibilitätsfragen |
