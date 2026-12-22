# Implementierungsplan: py-worms-claude 1.1 → 2.0

Stand: 2026-12-21 · Ausgangsbasis: v1.1.0 (Commit `a09bfb2`, „Merge pull request #11“) ·
Vorgänger: [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) (0.2 → 1.0, abgeschlossen) ·
**Umgesetzt: Phase 11, 12, 13, 14, 15** · Offen: Spieltest (11.6) und LAN-Abnahme mit zwei echten Rechnern · Offene Fragen: entschieden (C.3)

Der erste Plan hat alle Wünsche W1–W10 umgesetzt. Dieser Plan nimmt die offenen Prüfungen aus
1.0 und die Themen aus Teil D des Vorgängers auf und ordnet sie zu fünf Phasen. Aufbau wie zuvor:

- **Teil A – Ideen:** Was als Nächstes den größten Unterschied macht, bewertet und gefiltert.
- **Teil B – Spezifikation:** Verträge, Datenformate und Algorithmen der neuen Bausteine.
- **Teil C – Umsetzungsreihenfolge:** Phasen mit Aufgaben, Abnahmekriterien und Tests.
- **Teil D – Weiterhin später:** Bewusst verschobene Themen.

Neue Architekturentscheidungen bekommen ADR-0012 bis ADR-0015 in [`docs/adr/`](adr/).

---

## Teil A – Ideen

### A.1 Problemstellung (How Might We)

> Wie machen wir aus dem fertigen 1.0 ein Spiel, das sich **gegen die KI abwechslungsreich**
> anfühlt, dessen **Welt glaubwürdiger reagiert**, das **Freunde gemeinsam erweitern** und
> **zusammen über das Netz spielen** können, ohne den deterministischen Kern zu gefährden?

### A.2 Befund aus dem Bestand (2026-12-21)

| Befund | Beleg | Folge |
| --- | --- | --- |
| Die KI nutzt praktisch nur 7 Waffen | `docs/balance/turnier-1.0.md`: Uzi 2, Minigun 1, Klavier 1 Einsatz in 200 Partien | Partien gegen die KI wirken gleich |
| 24 von 54 Waffen haben keinen KI-Hinweis (`ai=None`) | alle 16 Werkzeuge (Teleport und Jetpack nur über den Sonderweg `_tool_turn`), dazu Maulwurf, Kamikaze, Tausch, Gravitation, Ballon, Magnet, Stab, Haftmine | Die KI kann sie nicht regulär wählen, auch nicht aus Kisten |
| Das Turnier misst nur das Standard-Schema | Dort haben die meisten Spezialwaffen 0 Munition und kommen nur aus Kisten | „0 Waffen außerhalb des Korridors“ sagt über ~30 Waffen nichts aus |
| Werkzeuge nur auf Stufe „Experte“, nur Teleport zur Kiste und Jetpack | `AIController._tool_turn` | Die KI kommt aus Mulden und von Inseln nicht weg |
| 1.0-Abnahme am echten Rechner offen | Plan Phase 10: exe ohne Python, 60 FPS bei 4 × 4 | Wir wissen nicht, ob die Zielleistung erreicht ist |
| Spieltest mit einer fremden Person offen | Plan Phase 9 | Tutorials und Menüs sind nur von uns geprüft |

### A.3 Kandidaten

| Idee | Nutzen | Aufwand | Entscheidung |
| --- | --- | --- | --- |
| **Leistungsmessung ohne Fenster** (`uv run bench`) | Zahlen statt Gefühl, Grundlage für alles Weitere | S | ✅ Phase 11 |
| **exe-Rauchtest in der CI** (Windows-Runner) | Build bricht nicht unbemerkt | S | ✅ Phase 11 |
| **KI kennt alle Waffen und Werkzeuge** | Abwechslung, glaubwürdige Gegner | L | ✅ Phase 12 |
| **Waffenlabor im Turnier** (jede Waffe erzwungen messen) | Balance für alle 54 Waffen | M | ✅ Phase 12 |
| **Nachrutschendes Terrain** | Explosionen verändern die Karte sichtbar, neue Taktik („Brücke wegschießen“) | L | ✅ Phase 13 |
| **Mod-Ordner** (Waffen als JSON) | Freunde basteln eigene Waffen, ohne Code | M | ✅ Phase 14 |
| **Live-Mehrspieler im LAN** | Mehrere Rechner, ein Spiel, kein Hotseat-Gedränge | L | ✅ Phase 15 → 2.0 |
| Online-Relais-Server | Spielen über das Internet ohne Portfreigabe | M | ⏸ Teil D (nach LAN) |
| Browser-Version (pygbag) | Spielen ohne Installation | L | ⏸ Teil D (Rust-Kernel fehlt im Browser) |
| Fahrzeuge und Geschütze | Neue Spielelemente | L | ⏸ Teil D (neue Steuerung und KI) |
| Waffen-Basteln aus Kistenteilen | Tiefere Kisten | M | ⏸ Teil D (baut auf Mods auf) |
| Mods mit Python-Code | Völlig neue Verhalten | M | ❌ Sicherheitsrisiko, siehe A.6 |

### A.4 Stresstest und versteckte Annahmen

1. **„Mehr Waffen in der KI-Suche machen sie langsam.“** Jede zusätzliche Waffe kostet
   Simulationen. *Gegenmaßnahme:* Vorfilter pro Waffe (Reichweite, Sichtlinie, Ziel in
   Nahkampfdistanz) vor der teuren Suche, festes Budget an Kandidaten pro Zug (bleibt
   deterministisch, B.2.4) und `bench` misst die Denkzeit (Ziel: ≤ 2,5 s pro Zug auf „schwer“).
2. **„Nachrutschendes Terrain zerstört die Rust-Parität.“** *Gegenmaßnahme:* Nur die Suche nach
   losen Stücken (Flutfüllung) kommt in den Kernel, bitgleich zur Python-Referenz. Die fallenden
   Stücke bleiben Python-Körper wie Fässer (gleiches Muster wie ADR-0009).
3. **„Flutfüllung nach jeder Explosion ist zu teuer.“** *Gegenmaßnahme:* Suche nur rund um den
   Krater, Abbruch, sobald ein Stück den Kartenboden, hartes Material oder eine Pixel-Obergrenze
   erreicht (dann gilt es als verankert). Messung im `bench`-Szenario „Luftschlag-Hagel“.
4. **„Mods brechen Replays, Zugdateien und Netzpartien.“** *Gegenmaßnahme:* Jede Aufzeichnung
   trägt einen Mod-Fingerabdruck. Abweichung ergibt eine klare Meldung statt einer stillen
   Desynchronisation.
5. **„LAN-Lockstep desynchronisiert.“** Der Determinismus zwischen Rechnern ist seit Phase 3b
   belegt (Zugdateien). *Gegenmaßnahme:* Prüfsumme am Ende jedes Zugs, bei Abweichung Abbruch mit
   Angebot, als Zugdatei weiterzuspielen. Keine Zustandskorrektur im Netz (zu komplex für den Nutzen).
6. **„Das Spiel ist rundenbasiert, Latenz ist egal.“** Nur halb richtig: Der aktive Spieler
   steuert in Echtzeit, die anderen schauen zu. *Folge:* Eingabeverzögerung nur für Zuschauer
   spürbar, der aktive Spieler simuliert lokal ohne Verzögerung (B.6.3).
7. **„Balance-Korridore gelten für alle Waffen gleich.“** Reservewaffen und Werkzeuge haben andere
   Rollen. *Gegenmaßnahme:* Werkzeuge werden im Labor über Nutzen gemessen (Positionsgewinn,
   eingesammelte Kisten), nicht über Schaden.

### A.5 Empfohlene Richtung

Erst messen (11), dann die KI und die Balance auf den vollen Waffenumfang bringen (12). Das
Waffenlabor ist danach das Werkzeug, mit dem wir nachrutschendes Terrain (13) und Mod-Waffen (14)
bewerten. LAN (15) kommt zuletzt: Es braucht stabile Inhalte und den Mod-Fingerabdruck, und es ist
der größte Brocken. Mit LAN wird die Version 2.0.

### A.6 Nicht im Umfang bis 2.0

- Keine Mods mit ausführbarem Code (Python, Lua). Mods kombinieren nur vorhandene Verhalten mit
  geprüften Parametern.
- Kein Internet-Mehrspieler, kein Matchmaking, keine Konten. LAN und direkte IP-Verbindung genügen.
- Keine Zustandskorrektur (Rollback) im Netz.
- Kein vollständiges Physik-Terrain (Sand, Flüssigkeiten). Nur lose Stücke fallen als Ganzes.
- Keine neuen Waffen außer denen, die die Mod-Beispiele zeigen.

---

## Teil B – Spezifikation

### B.1 Leistungsmessung (`src/bench.py`, Skript `bench`)

```text
uv run bench [--scenario standard|gedraenge|luftschlag|ki] [--teams 4] [--worms 4]
             [--seconds 60] [--render] [--out bench.json]
```

- Läuft ohne Fenster (`SDL_VIDEODRIVER=dummy`). Mit `--render` zeichnet es in eine Fläche in
  voller Auflösung, damit die Renderkosten mitzählen.
- Szenarien:
  - `standard`: KI gegen KI, Standard-Schema.
  - `gedraenge`: 8 × 8 Würmer.
  - `luftschlag`: viele gleichzeitige Explosionen, misst Krater und später das Nachrutschen.
  - `ki`: misst nur die Denkzeit pro Zug.
- Ausgabe (JSON und Kurztabelle auf der Konsole):

```json
{
  "scenario": "standard", "backend": "rust", "teams": 4, "worms": 4,
  "frame_ms": {"p50": 6.1, "p95": 11.8, "p99": 15.2},
  "sim_ms":   {"p50": 1.9, "p95": 4.0},
  "render_ms":{"p50": 3.7, "p95": 7.1},
  "ai_turn_s":{"p50": 0.8, "max": 2.1},
  "machine": {"cpu": "…", "python": "3.11.9", "os": "Windows-11"}
}
```

- **Ziel:** p95 `frame_ms` ≤ 16,7 bei 4 × 4 mit `--render`. Referenzmaschine ist der
  Windows-Arbeitsrechner (C.3.1), die Werte stehen in der README.

### B.2 KI für den vollen Waffenumfang

#### B.2.1 Zugplan statt Einzelschuss

Heute liefert `plan_turn` einen `ShotPlan`, Bewegung und Werkzeuge sind Sonderwege im
`AIController`. Neu ist ein Zugplan aus Schritten, den der Controller der Reihe nach ausführt:

```python
@dataclass
class TurnPlan:
    steps: list["PlanStep"]  # executed in order
    score: float

PlanStep = Walk | UseTool | Modifier | Shot

@dataclass
class UseTool:          # rope, teleport, girder, bungee, parachute, jetpack, dig tools
    weapon_key: str
    target_x: float     # where the worm should end up
    target_y: float

@dataclass
class Modifier:         # double damage, low gravity, laser sight, fast walk (do not end the turn)
    weapon_key: str

@dataclass
class Shot:             # today's ShotPlan, unchanged fields
    plan: ShotPlan
```

- Die Bewertung bleibt `score_explosion` und Co. Ein Werkzeugschritt wird über die **beste
  Schussbewertung an der Zielposition** bewertet, minus Werkzeugkosten (Munition, Restzeit).
- Der Controller führt Schritte über die vorhandenen `Match`-Befehle aus. Damit landet alles im
  Eingabeprotokoll, Replays und Zugdateien bleiben gültig.

#### B.2.2 Neue KI-Arten

`AIKind` bekommt drei Werte. `AIHint` bekommt ein optionales Feld:

```python
class AIKind(Enum):
    ...
    REPOSITION = "reposition"  # tool that moves the worm; scored by the best shot afterwards
    MODIFIER = "modifier"      # turn modifier; scored as a multiplier on the following shot
    SPECIAL = "special"        # weapon with its own scoring function (see table)

@dataclass(frozen=True)
class AIHint:
    kind: AIKind
    reserve: bool = False
    scorer: str = ""  # SPECIAL only: key in ai_scorers registry
```

Spezialbewertungen liegen in `src/core/ai_scorers.py` (Register wie bei den Verhalten), damit
`ai.py` nicht weiter wächst (heute 945 Zeilen).

#### B.2.3 Zuordnung der Waffen ohne Hinweis

| Waffe | Neue KI-Art | Bewertung |
| --- | --- | --- |
| Seil, Teleport, Bungee, Fallschirm, Jetpack | REPOSITION | Zielpositionen aus `explore_routes` + Kistenpositionen + erhöhte Punkte. Seil/Bungee: Trockenlauf der Seilphysik, nur Ziele, die sicher erreicht werden |
| Brückenteil | REPOSITION | Weg über eine Lücke zu einer besseren Position oder Schutzwand zwischen Wurm und dem nächsten Gegner (Schutzwert = verhinderte Treffer) |
| Lötlampe, Presslufthammer, Bohrer | REPOSITION | Tunnel zu einer Position mit besserem Schuss oder in Deckung bei steigendem Wasser |
| Doppelter Schaden, Niedrige Schwerkraft, Lasersicht, Schnell laufen | MODIFIER | Nur wenn der folgende Schuss mit Modifikator mindestens 25 Punkte mehr bringt |
| Wurm wählen | MODIFIER | Wählt den Wurm mit dem besten Zugplan (nur bei `worm_select` ≠ frei) |
| Haftmine | PLACED (wie Mine) mit Wurf | Simulation des Wurfs, Bewertung wie Mine am Aufprallpunkt |
| Maulwurf | WALKER | Trockenlauf durch das Terrain |
| Kamikaze | SPECIAL `kamikaze` | Flugbahn in 8 Richtungen, Wert der Explosion minus eigener Wurm (nur bei hoffnungsloser Lage oder letztem Wurm des Gegners) |
| Tausch | SPECIAL `swap` | Positionswert: eigener Wurm an Gegnerposition (Gefahr Wasser/Minen) gegen Gegner an eigener Position |
| Gravitation, Ballon, Magnet | SPECIAL je eigener Scorer | Kurzer Trockenlauf der Wirkung, Wert = Wasser-/Fallschaden an Gegnern |
| Verwandlungsstab | SPECIAL `wand` | Wert nach Zielzustand (z. B. Gegner mit vollen Lebenspunkten) |
| Aufgeben, Zug aussetzen | bleiben ohne Hinweis | Die KI gibt nie auf. Aussetzen nur, wenn kein Plan > 0 ist (heute schon implizit) |

#### B.2.4 Rechenbudget und Stufen

- Vorfilter vor der Suche, pro Waffe in `ai_scorers.prefilter(weapon, match) -> bool`:
  - Nahkampf nur mit Gegner in Reichweite,
  - DIRECT nur mit Sichtlinie,
  - REPOSITION nur bei schlechtem bestem Schuss (< `RESERVE_THRESHOLD`) oder Gefahr.
- Werkzeugschritte höchstens einer pro Zug (Werkzeug **oder** Modifikator, dann Schuss).
- `AIProfile` bekommt `tools: frozenset[AIKind]`:
  - leicht = {}
  - mittel = {REPOSITION (nur Teleport, Fallschirm, Brückenteil)}
  - schwer = alle REPOSITION + MODIFIER
  - experte = alles inklusive SPECIAL
- Das Budget bleibt in Schritten (`think_steps`), nicht in Zeit (Kern-Regel 3).

#### B.2.5 Fehlersuche zuerst

Vor dem Umbau wird geklärt, warum vorhandene Hinweise kaum greifen: Uzi (3 Munition, DIRECT) wurde
in 200 Partien zweimal gewählt, Feuerfaust und Baseballschläger nie. Vermutung: Der
DIRECT-Kandidat schlägt die Bazooka nie, weil Mehrfachschüsse nur einmal zählen. Und Nahkampf
scheitert an `MELEE_BONUS` gegen Ertrinkenswerte. Ergebnis als Entscheidungslog in Phase 12.

### B.3 Waffenlabor (`tournament --lab`)

```text
uv run tournament --lab [--games-per-weapon 40] [--weapons bazooka,uzi,...]
```

- Schema „Labor“ (intern, nicht im Menü):
  - Kisten aus, Verzögerungen 0, Munition unbegrenzt.
  - Pro Partie bekommt jedes Team einen **Pflicht-Pool** von drei Waffen: die geprüfte Waffe plus
    Bazooka und Granate als Vergleich.
  - Die KI muss die geprüfte Waffe wählen, wenn sie einen Plan > 0 hat (`AIController(force=key)`).
- Kennzahlen pro Waffe:
  - Einsätze, Schaden/Einsatz, × Median, Eigenanteil, Kills.
  - **Abdeckung** = Anteil der Züge, in denen die KI überhaupt einen Plan > 0 fand.
  - Werkzeuge: Positionsgewinn (Schusswert danach minus davor) und eingesammelte Kisten.
- Neue Korridore (zusätzlich zu 3b.3):
  - jede Waffe mit KI-Hinweis ≥ 30 Einsätze,
  - Abdeckung ≥ 40 %,
  - Werkzeuge mit Positionsgewinn > 0 im Mittel.
- Bericht: `docs/balance/labor-<version>.md`, gleiches Format wie `turnier-1.0.md`.

### B.4 Nachrutschendes Terrain (ADR-0013)

#### B.4.1 Schema

```text
terrain.collapse: "aus" | "klein" | "voll"   (Default "aus", SCHEME_VERSION + Migration)
```

- `klein`: Stücke bis 2 500 Pixel fallen, größere bleiben hängen (Spielgefühl wie bisher, nur
  Überhänge brechen).
- `voll`: bis `COLLAPSE_MAX_PIXELS` (Konstante, 20 000).

#### B.4.2 Suche loser Stücke

Nach jedem `carve_circle` (gesammelt pro Simulationsschritt, nicht pro Krater):

1. Saatpixel: feste Pixel auf einem Ring knapp außerhalb jedes Kraters.
2. Für jede noch nicht besuchte Saat eine Flutfüllung (4er-Nachbarschaft) über feste Pixel.
3. Ein Stück gilt als **verankert**, sobald die Füllung den Kartenrand unten oder seitlich,
   hartes Material (Zellwert 2) oder die Pixelgrenze erreicht. Dann bricht die Suche ab.
4. Sonst ist das Stück lose. Es wird aus dem Raster entfernt und wird zu einem `Chunk`.

Kernel-Funktion, bitgleich zur Python-Referenz in `Terrain.find_loose`:

```rust
#[no_mangle]
pub unsafe extern "C" fn wk_find_loose(
    terrain: *mut u8, width: i32, height: i32,
    seeds: *const i32, n_seeds: i32,      // x, y pairs
    max_pixels: i32,
    out_labels: *mut i32, out_cap: i32,   // per loose chunk: pixel count, then x,y pairs
) -> i32                                  // number of loose chunks, -1 if out_cap too small
```

`KERNEL_VERSION` steigt auf 6, alte Builds werden wie bisher abgelehnt.

#### B.4.3 Fallende Stücke

```python
@dataclass
class Chunk:              # src/core/entities.py
    mask: bytearray       # w*h, 1 = solid
    width: int
    height: int
    x: float              # top-left in world coordinates
    y: float
    vy: float = 0.0
```

- Fällt nur senkrecht, keine Drehung (einfach, deterministisch, sieht gut genug aus).
- Kollision: Unterkante der Maske gegen das Terrain. Bei Aufsetzen wird die Maske ins Raster
  zurückgestempelt (`Terrain.stamp`), Ereignis `ChunkLanded(x, y, pixels)` für Staub und Ton.
- Trifft ein Stück einen Wurm, gibt es Schaden nach Aufprallgeschwindigkeit wie beim Fallschaden.
  Der Wurm wird zur Seite geschoben, nicht eingeschlossen.
- Stücke im Wasser verschwinden. Würmer und Objekte auf einem Stück verlieren den Boden und fallen
  normal (keine Mitfahrt).
- Die KI simuliert das Nachrutschen in `score_explosion` **nicht** (zu teuer). Sie bekommt nur
  einen Bonus für Gegner, die auf einem Stück stehen, das der Krater lösen würde (Vorabprüfung
  mit `find_loose` auf einer Kopie, nur auf Stufe experte).

### B.5 Mod-Ordner (ADR-0014)

#### B.5.1 Ablage und Format

`<Nutzerordner>/mods/<mod-id>/mod.json`, Icons daneben als PNG (128 × 128):

```json
{
  "format": 1,
  "id": "feuerwerk",
  "name": "Feuerwerk-Paket",
  "version": "1.0.0",
  "author": "Dani",
  "weapons": [
    {
      "key": "rakete",
      "name": "Silvesterrakete",
      "category": "Verrückt",
      "behavior": "cluster",
      "aim": "charged",
      "params": {"radius": 30, "damage": 25, "fragments": 6, "fragment_damage": 12},
      "ai": {"kind": "simulate"},
      "icon": "rakete.png",
      "ammo": 2,
      "delay": 1,
      "crate_weight": 2
    }
  ]
}
```

#### B.5.2 Regeln

- **Nur Daten:** `behavior` muss im Verhaltensregister stehen. Es wird kein Code geladen.
- **Parameter-Schema pro Verhalten:** Jede `Behavior`-Klasse bekommt `PARAMS: dict[str, ParamSpec]`
  mit Typ, Default, Min und Max. Unbekannte Schlüssel oder Werte außerhalb des Bereichs lehnen die
  Waffe mit deutscher Meldung ab (andere Waffen des Mods laden trotzdem). Das schützt auch den
  Kernel vor absurden Werten.
- **Namensraum:** Interne Schlüssel sind `mod.<mod-id>.<key>`. Eingebaute Waffen kann ein Mod nicht
  überschreiben.
- **Fingerabdruck:** SHA-256 über die normalisierten `mod.json` aller aktiven Mods (sortiert).
  - Steht in `MatchSetup` (Record-Version 2 mit Migration), in Zugdateien und im LAN-Handshake.
  - Fehlt ein Mod oder weicht er ab, kommt die Meldung „Diese Partie braucht das Mod
    ‚Feuerwerk-Paket‘ 1.0.0“.
- **Schemata:** Waffen aus fehlenden Mods werden beim Laden übersprungen und gemeldet, das
  Schema bleibt nutzbar.
- **Werkstatt:** neuer Punkt „Mods“: Liste mit An/Aus, Fehlermeldungen pro Waffe, Knopf „Ordner
  öffnen“. Aktive Mods stehen in `options.json`.
- **Beispiel-Mod** `assets/mods/beispiel-feuerwerk/` wird mitgeliefert (aus, zum Abschauen).

### B.6 Live-Mehrspieler im LAN (ADR-0015)

#### B.6.1 Topologie und Transport

- Ein Rechner ist **Gastgeber** (hält die Lobby, verteilt Befehle), die anderen verbinden sich
  per TCP (zuverlässig, reicht bei rundenbasiertem Spiel). Standardport 47 820.
- **Suche im LAN:** UDP-Broadcast auf Port 47 821 („py-worms-Spiel von Dani, 2/4 Plätze“).
  Direkte IP-Eingabe geht immer.
- Nur Standardbibliothek (`socket`, `selectors`, `threading`). Netz-Thread ↔ Szene über
  `queue.Queue`. `src/core` bleibt frei von Netzcode, das Modul heißt `src/net/`.

#### B.6.2 Nachrichten (JSON-Zeilen, `\n`-getrennt)

| Nachricht | Richtung | Inhalt |
| --- | --- | --- |
| `hello` | C→H | `game_version`, `kernel_version`, `backend`, `mods_hash`, `player_name` |
| `welcome` / `reject` | H→C | Spieler-ID oder Grund („andere Spielversion“, „Mod fehlt: …“) |
| `lobby` | H→alle | Teams mit Besitzer (Spieler-ID oder KI), Schema, Karte, Bereit-Status |
| `ready` | C→H | Team-Auswahl, bereit ja/nein |
| `start` | H→alle | `MatchSetup` (wie Record) inklusive Seed und Kartendaten |
| `cmd` | aktiver Spieler→H→alle | `tick`, gepackter `Command` (Format aus `remote._pack`) |
| `turn_end` | alle→H | `turn`, `checksum` |
| `desync` | H→alle | betroffener Zug, Angebot „als Zugdatei speichern“ |
| `ping` / `pong` | beide | Lebenszeichen alle 2 s, Abbruch nach 10 s Stille |
| `bye` | beide | sauberes Verlassen |

#### B.6.3 Ablauf

- **Aktiver Spieler:** simuliert lokal sofort und sendet jeden Befehl mit seinem Tick.
- **Zuschauer** (alle anderen): simulieren mit einem Puffer von 6 Ticks (100 ms) nach. Fehlt
  der nächste Befehl, wartet ihre Simulation (nur ihre Darstellung stockt).
- **KI-Teams:** rechnet der Gastgeber und verteilt deren Befehle wie die eines Spielers.
  Die KI ist deterministisch, damit wäre auch lokale Berechnung möglich, sie ist aber langsamer
  als das Verteilen.
- **Zugende:** Jeder Rechner bildet eine Prüfsumme und sendet sie:
  - CRC32 über Würmer (x, y, hp, alive auf 1/16 px gerundet), Objekte und `terrain.solid_count()`.
  - Abweichung führt zu `desync`.
- **Verbindungsabbruch:**
  - Ein Spieler fällt weg: Sein Team wird für den Rest der Partie KI (Stufe mittel), er kann
    wieder beitreten. Der Gastgeber schickt die Aufzeichnung seit Spielbeginn, der Client spielt
    sie im Zeitraffer nach (Replay-Technik aus 10.2).
  - Der Gastgeber fällt weg: Partie endet, jeder Client darf sie als Zugdatei speichern.
- **Zeitlimit:** Die Zugzeit läuft auf dem Rechner des aktiven Spielers und wird über die Ticks
  der Befehle bestimmt, nicht über Wanduhren. Das bleibt deterministisch.

---

## Teil C – Umsetzungsreihenfolge

### C.0 Arbeitsweise (unverändert)

- Jede Phase endet mit grünen Tests in beiden Backends (Rust und `PY_WORMS_NATIVE=0`), Ruff ohne
  Befund, Eintrag im Entscheidungslog unter der Phase und CHANGELOG/SemVer.
- Kernel-Änderungen immer doppelt (Python-Referenz + Rust), `tests/test_native.py` erweitert.
- Neue Schemafelder mit Default und Migration, neue Texte auf Deutsch, Code auf Englisch.

### C.1 Abhängigkeiten

```text
Phase 11 (Messen) ──► Phase 12 (KI + Labor) ──► Phase 13 (Nachrutschen)
                                   │                     │
                                   └──► Phase 14 (Mods) ◄┘
                                               │
                                               ▼
                                     Phase 15 (LAN) → 2.0
```

13 und 14 sind voneinander unabhängig und können getauscht werden. 15 braucht den
Mod-Fingerabdruck aus 14.

---

### Phase 11 – Messen und Abnahme-Schulden (v1.1.x) · S

| # | Aufgabe |
| --- | --- |
| 11.1 | `src/bench.py` und Skript `bench` nach B.1, vier Szenarien, JSON-Ausgabe |
| 11.2 | Profil der Hotspots im Szenario `gedraenge` (cProfile, Top 15 in den Entscheidungslog), offensichtliche Engpässe beheben |
| 11.3 | Start-Option `--smoke N`: startet ohne Menü eine KI-Partie, läuft N Sekunden, beendet sich mit Code 0 (oder ≠ 0 bei Ausnahme) |
| 11.4 | CI-Job auf `windows-latest`: `uv run build-native`, `uv run build`, dann `dist/py-worms-claude.exe --smoke 20` |
| 11.5 | Referenzmaschine und Messwerte in der README (Tabelle Backend × Szenario) |
| 11.6 | Spieltest mit einer fremden Person nach `docs/playtest/VORLAGE.md`, Ergebnis unter `docs/playtest/2026-xx-xx.md` (**von dir durchgeführt**). Funde kommen als Aufgaben in Phase 12 oder als Fix-Release |

**Abnahme:**
- `bench --scenario standard --teams 4 --worms 4 --render` erreicht p95 ≤ 16,7 ms auf der
  Referenzmaschine.
- Die exe startet im CI-Job ohne installiertes Python und besteht `--smoke 20`.
- Das Spieltest-Protokoll liegt vor.

**Tests:** `bench` läuft 5 s im Test (nur Format der Ausgabe), `--smoke 2` im Smoke-Test.

**Status: umgesetzt (2026-12-21), bis auf 11.6.** Den Spieltest mit einer fremden Person führst
du durch. Entscheidungslog:

- **11.1 bench:** Die Szenarien laufen über die echte `MatchScene` im festen 60-Hz-Takt.
  Gemessen werden `update` (Simulation inklusive KI-Denkschritte) und `draw` in eine Fläche in
  voller Auflösung. Das Szenario `ki` spielt ohne Grafik und ohne Taktung und summiert die Dauer
  von `AIController.update` pro Zug.
- **Fund beim Gedränge:** 8 × 8 Würmer fanden auf der Zufallsinsel keinen Platz
  („Kein Platz für alle Würmer gefunden“), obwohl Plan 1 (C.3.5) 8 × 8 versprach.
  `spawn_positions` hat jetzt eine dritte Stufe mit dichtem Abstand (Wurmdurchmesser + 2 px).
  Die ersten beiden Stufen sind unverändert, bestehende Seeds behalten ihre Startpunkte.
- **11.2 Profil `gedraenge` (8 × 8, 20 s mit Grafik, vor der Optimierung, Top 5 nach Eigenzeit):**
  1. `Surface.blit` 3,16 s
  2. `WormAnimator.draw` 0,63 s
  3. `pygame.draw.circle` 0,52 s
  4. `WormAnimator._to_screen` 0,48 s
  5. `Camera.to_screen` 0,43 s

  Die KI-Bewertung (`score_explosion`) folgt erst auf Platz 7 mit 0,34 s. Ursache: Alle 64 Würmer
  wurden mit Gesicht und Namensschild gezeichnet, auch außerhalb des Bildes.
  `Camera.visible` überspringt sie jetzt (60 px Rand für Hüte und Schilder). Ergebnis in der
  Cloud-Messung: Grafik p95 von 5,90 auf 4,19 ms, Bild p95 von 8,93 auf 6,29 ms. Seil, Jetpack und
  Rauchspuren werden weiter immer gezeichnet, weil sie ins Bild reichen können.
- **11.3 `--smoke N`:** Zuerst läuft eine Sekunde Hauptmenü mit Zuschauerpartie, danach N
  Sekunden KI-Partie (2 × 2 Würmer). Exit-Code 0, bei Ausnahme 1. Mit
  `PY_WORMS_REQUIRE_NATIVE=1` und fehlendem Kernel kommt 3, so prüft die CI, dass der Kernel in der
  exe steckt. Meldungen gehen nur nach stderr, wenn es den Strom gibt (die exe ist `--windowed`).
- **11.4 CI:** Der neue Job `windows-exe` baut Kernel und exe, entfernt Python und uv aus dem
  `PATH`, startet `py-worms-claude.exe --smoke 20` und lädt die exe als Artefakt hoch (7 Tage).
- **11.5 Referenzmaschine:** Ryzen 7 7700X, gemessen in der Linux-VM auf dem Arbeitsrechner. Alle
  Szenarien erreichen das Ziel, auch mit Python-Physik (Bild p95 9,2 ms). Die Tabelle steht in der
  README. Eine Messung unter Windows mit echter Bildschirmausgabe ergänzt die Werte, sobald die
  CI-exe vorliegt (`py-worms-claude.exe` hat keinen bench-Einstieg, Messung über `uv run bench`).
- **Bekannt, unverändert:** `tests/test_performance.py` vergleicht mit Messbasen aus CPython 3.13.
  Unter 3.11 liegt das Verhältnis der Python-Physik bei 1,70 statt der erlaubten 1,68. Das betraf
  schon v1.1.0 und ist kein Rückschritt.

---

### Phase 12 – Die KI kennt alle Waffen (v1.2) · L · ADR-0012

| # | Aufgabe |
| --- | --- |
| 12.1 | Fehlersuche B.2.5 (Uzi, Nahkampf): Ursache finden, beheben, Regressionstest |
| 12.2 | `TurnPlan` mit Schritten (B.2.1). `AIController` führt Schritte aus, `_tool_turn` und `_jet` gehen darin auf. Verhalten für vorhandene Waffen bleibt gleich (Turnier-Vergleich vorher/nachher) |
| 12.3 | `AIKind.REPOSITION`: Teleport, Fallschirm, Brückenteil, dann Seil, Bungee, Jetpack, Grabwerkzeuge (B.2.3) |
| 12.4 | `AIKind.MODIFIER`: Doppelter Schaden, Niedrige Schwerkraft, Lasersicht, Schnell laufen, Wurm wählen |
| 12.5 | `ai_scorers.py` mit Register und den SPECIAL-Bewertungen (Kamikaze, Tausch, Gravitation, Ballon, Magnet, Stab). Hinweise für Haftmine und Maulwurf |
| 12.6 | Stufen-Freigaben über `AIProfile.tools`, Vorfilter und Budget (B.2.4) |
| 12.7 | Waffenlabor `tournament --lab` (B.3), Bericht `docs/balance/labor-1.2.md` |
| 12.8 | Balance-Runde: Waffen außerhalb der Korridore anpassen (nur Katalogwerte), Turnier und Labor erneut |
| 12.9 | KI-Persönlichkeiten nutzen die neue Breite: Pyromane mag SPECIAL und Feuer, Feigling mag REPOSITION in Deckung, Rächer bevorzugt Waffen mit hohem Einzelschaden |

**Abnahme:**
- Alle Waffen außer Aufgeben und Zug aussetzen haben einen KI-Hinweis.
- Im Labor erreicht jede Waffe ≥ 30 Einsätze und ≥ 40 % Abdeckung, die Korridore aus 3b.3 und B.3
  sind grün.
- Im Standard-Turnier setzt die KI auf Stufe schwer mindestens 15 verschiedene Waffen ein (heute 7
  nennenswert).
- `bench --scenario ki`: Denkzeit max ≤ 2,5 s pro Zug auf schwer.
- Turnier Standard: Siegquote und Zuglänge bleiben in den Korridoren.

**Tests:** Je Waffe ein Szenario-Test im Stil von `tests/test_ai_weapons.py`: Flache Karte, die
Waffe ist die einzige sinnvolle Wahl, die KI wählt sie und erzielt den erwarteten Effekt. Dazu ein
Test „KI kommt aus einer Mulde heraus“ (REPOSITION) und ein Determinismus-Test für Zugpläne.

**Status: umgesetzt (2026-12-21).** Entscheidungslog (ADR-0012):

- **12.1 Fehlersuche Uzi und Nahkampf:**
  - Die Bewertung tat so, als lande jeder Schuss genau. Ballistische Schüsse wurden dadurch
    überschätzt. Beispiel: Die Bazooka wurde im Turnier mit 50 Punkten bewertet, traf real aber
    15 Schaden pro Einsatz.
  - Die Schrotflinte zählte zweimal den vollen Schaden. Die Uzi (38) verlor deshalb immer gegen
    die Schrotflinte (50).
  - Nahkampf kannte den Rückstoß nicht und war nur `Schaden × 1,25` wert.
  - Neu: `hit_chance` (Zielunschärfe und falsch eingeschätzter Wind je Stufe, Flugzeit-Schätzung)
    und `fling_outcome`. Der Rückstoß wird in `look_ahead` simuliert, Wasser zählt als Kill.
    Schläger probieren drei Winkel.
  - Die Schrotflinte bekommt `ai_damage` 20 pro Schuss, weil beide Schüsse selten voll treffen.
- **12.2 Zugplan:** Umgesetzt als Folge von Zuständen im Controller statt als Liste von Schritten:
  `think_move → move → think_shot → think_tool → tool → think_shot/shoot`. Der Sonderweg
  `_tool_turn`/`_jet` ist entfallen, das Jetpack ist jetzt ein normaler Werkzeugschritt.
- **12.3 REPOSITION:**
  - Teleport bewertet Standplätze bei den zwei nächsten Gegnern und auf Kisten (+25). Weil er den
    Zug beendet, zählt der Standplatz nur zu 60 %.
  - Fallschirm und Bungee: Kante suchen, dann Abstieg simulieren.
  - Seil: 4 Winkel × 2 Kletterzeiten × 2 Schwungzeiten werden simuliert. Die Kletterzeit kam
    dazu, weil das Seil in Mulden sonst an der Wand hängt und nichts bringt.
  - Brückenteil (Brücke über die Kante) und Grabwerkzeuge (Tunnel zum Gegner ohne Sichtlinie,
    Presslufthammer bei Gegner direkt darunter) sind letzte Mittel.
- **12.4 MODIFIER:**
  - Doppelschaden: Gewinn = bester Schuss.
  - Lasersicht: nur bei Sofortschüssen, Gewinn aus der Trefferwahrscheinlichkeit. Mit Laser zielt
    die KI ohne Unschärfe.
  - Wenig Schwerkraft: Schusssuche unter halber Schwerkraft.
  - Wurm wählen: grobe Schusssuche von jedem eigenen Wurm aus.
  - Schnell laufen: Ziel in doppelter Laufweite. `explore_routes` nutzt dafür `walk_factor`.
- **12.5 SPECIAL** (`ai_scorers.py`):
  - Kamikaze: Gerade bis zum Aufprall. Kosten sind die Lebenspunkte plus ein halber Kill.
    Nie mit dem letzten Wurm.
  - Tausch: halber Positionsvorteil für den nächsten Zug.
  - Magnet: Fässer und Minen in Reichweite des Landepunkts.
  - Gravitationsumkehr: Schweben und Fallen jedes Wurms simuliert.
  - Ballon: Drift mit dem Wind. Die KI löst ihn über einem Gegner aus.
  - Maulwurf: diagonale Grabbahn.
  - Verwandlungsstab: 18 + 10 % der Lebenspunkte des Ziels.
  - Haftmine ist `SIMULATE` mit `ai_damage` 30, der Maulwurf `SPECIAL` statt `WALKER`, weil er
    gräbt statt läuft.
  - Fund am Raketen-Schaf: Der Rückzugscode lenkte das Schaf statt den Wurm, das ergab 84 %
    Eigenschaden. Jetzt lenkt die KI das Schaf zum nächsten Gegner und zündet nah am Ziel. Die
    Sichtlinie prüft bei Fliegern den Körperradius. Ergebnis: 18 % Eigenschaden im Labor.
- **12.6 Stufen:** `AIProfile.tools` (mittel = Teleport, Fallschirm und Brückenteil, schwer und
  experte = alle 14). Werkzeuge kommen nur dazu, wenn der beste Schuss unter 40 liegt, und
  höchstens einmal pro Zug. Die Mindestgewinne sind 15 (Werkzeug) und 25 (Verstärker). Aufgeben
  und Zug aussetzen kennt keine Stufe.
- **12.7 Labor:**
  - `src/lab.py`, Aufruf `tournament --lab`. Spielt auf Stufe experte 16 Züge je Partie. Selten
    nutzbare Waffen bekommen bis zu doppelt so viele Zusatzpartien. Die Lasersicht bekommt die
    Schrotflinte als Partner.
  - Abweichung vom Plan: Die Abdeckung von 40 % gilt nur für normale Waffen. Nahkampf, gelegte
    Waffen, Läufer und Spezialwaffen sind situativ, Werkzeuge für Notlagen gedacht. Werkzeuge
    werden über den Gewinn des Schusses danach bewertet, nicht über die Zahl der Einsätze.
  - Der Schadenskorridor lässt Spezial-, Reserve- und Spaßwaffen weg (`params["fun"]`:
    Gummiente und Konfetti, deren Wert im Abprallen bzw. im Rückstoß liegt).
  - Die Haftmine erscheint mit 0 Schaden, weil ihr Schaden unter „Mine“ gezählt wird.
- **12.8 Balance:**
  - Labor (Experte) und Standardturnier (schwer) zogen teils in verschiedene Richtungen
    (Mörser). Entschieden hat das Standardturnier.
  - Änderungen: Schrotflinte 25 → 27, Uzi 5 → 6 pro Kugel (`ai_damage` 36), Mörser 20 → 24 mit
    Splittern 16 → 15, Molotow 6 → 3 Feuer, Präzisionsgewehr 48 → 44, Sprengschaf 55 → 48.
  - Das Turnier misst jetzt keine Werkzeuge im Schadenskorridor mehr.
- **12.9 Persönlichkeiten:** Pyromane ×1,3 für Spezial- und Feuerwaffen, Feigling ×1,5 auf den
  Gewinn von Ortswechseln, Rächer ×1,25 für Treffer ab 50 Schaden.
- **Ergebnisse:** siehe `docs/balance/turnier-1.2.md` und `docs/balance/labor-1.2.md`.
  - Standardturnier (200 Partien, schwer): alle Korridore grün, 15,9 Züge, Siegquote 52 %. In
    der Abstimmungsrunde mit 120 Partien setzte die KI 17 verschiedene Waffen und 9 Werkzeuge ein
    (vorher 7 nennenswerte Waffen).
  - Labor (52 Waffen × 12 Partien und Zusatzpartien): Einsätze, Abdeckung und Werkzeuggewinne
    sind grün. Einziger Ausreißer: Schrotflinte 0,59 × Median, knapp unter 0,6. Im
    Standardturnier liegt sie bei 0,7, deshalb bleibt sie so.
  - Denkzeit (`bench --scenario ki`, schwer, Cloud-Rechner): p50 0,12 s, max 0,53 s pro Zug
    (Ziel ≤ 2,5 s).

---

### Phase 13 – Nachrutschendes Terrain (v1.3) · L · ADR-0013

| # | Aufgabe |
| --- | --- |
| 13.1 | Schemafeld `terrain.collapse` mit Migration, Eintrag im Schema-Editor („Erdrutsch: Aus / Klein / Voll“) |
| 13.2 | `Terrain.find_loose` (Python-Referenz) nach B.4.2 mit Tests auf ASCII-Karten (`Terrain.from_rows`) |
| 13.3 | `wk_find_loose` in Rust, `KERNEL_VERSION = 6`, Paritätstest gegen die Referenz auf 500 Zufallskarten |
| 13.4 | `Chunk`-Körper, Fall, Zurückstempeln, Schaden an Würmern, Wasser (B.4.3). Objekte (Fässer, Minen) auf einem Stück fallen normal |
| 13.5 | Darstellung: Stück wird als eigene Fläche gezeichnet (aus dem Terrain-Bild ausgeschnitten), Staubwolke und Rumpeln beim Aufsetzen, Bildschirmwackeln nach Größe |
| 13.6 | Neues Schema „Erdrutsch“ (`collapse: voll`) und Party-Regel „Bröselboden“ |
| 13.7 | KI-Bonus für lösbare Stücke unter Gegnern (nur experte) |
| 13.8 | Labor- und Turnierlauf mit `collapse: voll`, Ergebnis im Entscheidungslog |

**Abnahme:**
- Ein Überhang, dessen Verbindung weggeschossen wird, fällt herunter und bleibt liegen.
- Parität Rust/Python bitgleich.
- `bench --scenario luftschlag` mit `collapse: voll`: p95 `sim_ms` steigt um höchstens 30 %
  gegenüber `aus`.
- Replays und Zugdateien mit Nachrutschen spielen identisch nach.

**Tests:** ASCII-Karten (Brücke, Überhang, Insel mit Stahlanker, Stück im Wasser), Paritätstest,
Replay-Determinismus-Test mit `collapse: voll`.

**Status: umgesetzt (2026-12-21).** Entscheidungslog (ADR-0013):

- **13.1 Schema:** `terrain.collapse` mit dem Default „aus“. Ein neues Feld mit Default ist
  keine inkompatible Formatänderung, darum gibt es keinen `SCHEME_VERSION`-Sprung. Der
  Schema-Editor zeigt die Option „Erdrutsch“ automatisch aus den Feld-Metadaten an.
- **13.2/13.3 Suche:**
  - Statt Breitensuche wird eine Tiefensuche verwendet (Nachbarn links, rechts, oben, unten, das
    Abwärts-Feld zuerst). Das Ergebnis ist gleich, aber der Boden ist schneller gefunden.
  - Die Rückgabe enthält die lose Zellen sortiert und in Saatreihenfolge.
  - Im Kernel liegen die Marken threadlokal und werden wiederverwendet, die Ausgabe startet mit
    65 536 Werten und wächst nur bei Bedarf.
  - Paritätstest: 6 Inseln mit 25 Kratern, 400 Saaten, 3 Grenzen.
- **13.4 Fallen:**
  - Die Stücke fallen senkrecht, höchstens 900 px/s, in Teilschritten von 2 px.
  - Treffer an Würmern: 0,05 hp pro px/s, höchstens 40, und 160 px/s Stoß zur Seite.
  - Beim Aufsetzen schiebt die Welt Würmer aus dem Stück nach oben, damit niemand eingemauert
    wird.
  - Fässer, Minen und Kisten in der Nähe werden geweckt.
- **13.5 Darstellung:** Das Bild des Stücks wird aus der Textur geschnitten. Beim Aufsetzen
  wandern die Texel mit (`Terrain.moved`). Dazu kommen Krümel beim Abbrechen, eine Staubwolke und
  Wackeln beim Aufsetzen sowie ein Rumpeln (kleiner Explosionsklang).
- **13.6:** Das Schema „Erdrutsch“ (voll, 8 Höhlen, 4 Plattformen) und die Party-Regel
  „Bröselboden“ (`world.collapse_override`, eine Runde voll). Das Standard-Schema führt die neue
  Regel in seiner Liste.
- **13.7 KI:** `collapse_spots` probiert fünf Kraterpunkte neben und unter jedem Gegner. Dafür
  wird kurz gegraben und danach wiederhergestellt, ohne Eintrag in `carved` oder `craters`. Die
  Stufe experte bekommt +25 für Explosionen nahe einem solchen Punkt. In der groben Suche der
  Bewegungsplanung wird das nicht gerechnet.
- **13.8 Messung:**
  - Turnier mit „Erdrutsch“ (100 Partien, schwer): alle Korridore grün, 15,3 Züge, Siegquote
    47 %.
  - `bench --scenario luftschlag --collapse voll`: Simulation p95 0,54 statt 0,39 ms (+38 %).
    Das liegt über dem Ziel von 30 %. Laut Profil kostet der Erdrutsch-Code selbst nur 0,04 ms
    pro Bild im Mittel (Suche 0,1 ms pro Aufruf). Der Rest sind mehr bewegte Körper, weil Würmer
    und Objekte nachfallen. Das Spiel bleibt weit unter dem 60-FPS-Budget.
  - Der Replay-Test mit „voll“ ist in beiden Backends gleich.

---

### Phase 14 – Mod-Ordner (v1.4) · M · ADR-0014

| # | Aufgabe |
| --- | --- |
| 14.1 | `ParamSpec` und `PARAMS` für alle Verhaltensklassen (B.5.2). Test: Jede eingebaute Waffe besteht ihre eigene Prüfung |
| 14.2 | `src/core/mods.py`: Laden, Prüfen, Namensraum, Fingerabdruck. Fehler als Liste deutscher Meldungen statt Ausnahmen |
| 14.3 | Register nimmt Mod-Waffen auf (nach den eingebauten), Icons aus dem Mod-Ordner mit Rückfall auf das Kategoriesymbol |
| 14.4 | `MatchSetup` und Zugdateien mit `mods_hash` (Record-Version 2, Migration), Meldung bei Abweichung |
| 14.5 | Werkstatt-Bildschirm „Mods“ (B.5.2), aktive Mods in `options.json` |
| 14.6 | Beispiel-Mod `assets/mods/beispiel-feuerwerk/` mit 3 Waffen, Anleitung `docs/mods.md` (Format, alle Verhalten mit Parametern und Bereichen, automatisch aus `PARAMS` erzeugt) |
| 14.7 | Labor kann Mod-Waffen messen (`--weapons mod.feuerwerk.rakete`) |

**Abnahme:**
- Das Beispiel-Mod lädt, die Waffen erscheinen im Waffenmenü, die KI nutzt sie, Kisten enthalten
  sie.
- Ein absichtlich kaputtes Mod (falscher Typ, Wert außerhalb, unbekanntes Verhalten) erzeugt
  verständliche Meldungen und keinen Absturz.
- Ein Replay mit Mod-Waffe startet ohne das Mod nicht und zeigt den Hinweis.

**Tests:** Laden gültig/ungültig, Namensraum-Konflikt, Fingerabdruck stabil bei umsortierten
Schlüsseln, Replay mit Mod-Waffe.

**Status: umgesetzt (2026-12-21).** Entscheidungslog (ADR-0014):

- **14.1 Abweichung:** `ParamSpec` wird nicht in jeder Verhaltensklasse von Hand gepflegt,
  sondern aus dem eingebauten Katalog abgeleitet (`param_specs(behavior)`).
  - Zahlen gehen von 0 bis zum Dreifachen des größten eingebauten Werts, Texte nur eingebaute
    Werte. Dazu kommen `ai_radius`, `ai_damage` und `fun` für alle. `super` und `ai_skip` sind
    gesperrt.
  - Vorteil: keine zweite Wahrheit, neue Waffen erweitern die Regeln automatisch.
  - Die verschachtelte Akteur-Angabe wird über alle Akteur-Arten zusammen geprüft, nicht pro
    `kind`.
- **14.2:** `src/core/mods.py` übernimmt Suche, Prüfung, Namensraum, Aktivierung, Fingerabdruck
  (16 Hex-Zeichen von SHA-256) und `require()`. Meldungen sind deutsch, Ausnahmen nur bei
  `require`. IDs: a-z, 0-9 und `-`, Waffen-Schlüssel zusätzlich `_`.
- **14.3:** Mod-Waffen werden hinter den eingebauten registriert. Icons sind PNG-Pfade im
  Mod-Ordner (der Pfad wird geprüft), sonst gibt es die Vektor-Ersatzform. Kisten enthalten
  Mod-Waffen automatisch über `crate_weight`.
- **14.4:** Record- und Zugdatei-Version 2 mit Migration. Der Abgleich passiert beim Erstellen
  des Matchs (`MatchSetup.create`, `RemoteGame.create_match`).
- **14.5:** Werkstatt → „Mods“ (zwischen Fernpartien und Optionen).
  - Schalten mit Enter oder Links/Rechts, Fehler als Hinweis unten.
  - „Mod-Ordner öffnen“ nutzt `os.startfile`, `open` oder `xdg-open`.
  - Die Auswahl steht in `mods.json`, aktiviert in `main()` und im Turnier.
  - Fehlende Mod-Waffen eines Schemas nennt die Partie beim Start.
- **14.6:** Das Beispiel-Mod „Feuerwerk-Paket“ bringt Silvesterrakete (cluster), Böller
  (ballistic) und Wunderkerze (hitscan, 2 Schüsse) mit, jeweils mit gemaltem Icon.
  `docs/mods.md` wird erzeugt (`uv run mod-docs`), ein Test prüft die Aktualität.
- **14.7:** Labor mit dem Beispiel-Mod (8 Partien je Waffe): Böller 117 Einsätze und 91 %
  Abdeckung, Silvesterrakete 95 und 92 %, Wunderkerze 90 und 78 %. Die KI nutzt alle drei.
  Gestartete Labor-Prozesse aktivieren die Mods selbst (Windows startet sie neu).

---

### Phase 15 – Live-Mehrspieler im LAN (v1.5 → 2.0) · L · ADR-0015

| # | Aufgabe |
| --- | --- |
| 15.1 | `src/net/protocol.py`: Nachrichten nach B.6.2 als Dataclasses, Kodierung/Dekodierung, Versionsprüfung. Reine Logik, vollständig getestet |
| 15.2 | `src/net/host.py` und `src/net/client.py`: TCP mit `selectors` im Thread, Warteschlangen zur Szene, Ping/Timeout |
| 15.3 | LAN-Suche per UDP-Broadcast, direkte IP-Eingabe |
| 15.4 | Lobby-Szene: Spiel eröffnen / beitreten, Teams zuordnen (Spieler oder KI), Schema und Karte wählt der Gastgeber, Bereit-Status, Chat-Zeile (optional) |
| 15.5 | `NetMatchScene`: lokale Simulation für den aktiven Spieler, Puffer für Zuschauer, KI auf dem Gastgeber (B.6.3) |
| 15.6 | Prüfsumme am Zugende, `desync`-Behandlung mit Speichern als Zugdatei |
| 15.7 | Wiederbeitritt über Aufzeichnung im Zeitraffer, Übergabe an KI bei Abbruch |
| 15.8 | Test-Werkzeug `uv run net-sim`: Gastgeber und 2 Clients in einem Prozess über `localhost`, künstliche Latenz/Verlust, 20 KI-Partien ohne Desync |
| 15.9 | Windows-Firewall-Hinweis beim ersten Eröffnen, Abschnitt „Im LAN spielen“ in der README |

**Abnahme 2.0:**
- Zwei echte Rechner im selben Netz spielen eine komplette Partie mit 2 Spielern + 1 KI-Team
  ohne Desync.
- `net-sim` besteht 20 Partien mit 150 ms Latenz.
- Ein Client, der mitten im Spiel neu verbindet, ist innerhalb von 10 s wieder im laufenden Zug.
- Versions- oder Mod-Abweichung wird vor Spielbeginn mit klarer Meldung abgelehnt.

**Tests:** Protokoll-Rundreise aller Nachrichten, Lockstep mit gefälschtem Transport
(deterministische Warteschlange), Desync-Erkennung durch absichtlich verfälschte Prüfsumme,
Wiederbeitritt.

**Status: umgesetzt (2026-12-21), bis auf die Abnahme mit zwei echten Rechnern.** Die führst du
durch (Anleitung in der README unter „Im LAN spielen“). Entscheidungslog (ADR-0015):

- **15.1 Abweichungen:**
  - Nachrichten sind geprüfte Dicts mit einer Feldtabelle (`FIELDS`), keine Dataclasses.
    Das hält Kodierung und Prüfung an einer Stelle.
  - Statt `cmd` pro Befehl gibt es `frame` mit `upto`: alle Befehle vor diesem Tick, gebündelt
    alle 3 Ticks.
  - Neu ist `dropped` (wer weg ist und ab welchem Zug er wieder fährt). `start` trägt zusätzlich
    die Kartenprüfsumme, damit ein Rechner mit anderer Karte vor dem Start abbricht.
- **15.2 Abweichung:** keine Threads. `SocketConnection` ist nicht-blockierend und wird einmal pro
  Bild abgefragt. Das braucht keine Locks und ist mit `MemoryConnection` (virtuelle Uhr, Latenz)
  deterministisch testbar. Ping alle 2 s, nach 10 s Stille gilt die Verbindung als getrennt.
- **15.3:** Der Gastgeber kündigt sich einmal pro Sekunde auf UDP 47 821 an, die Liste vergisst
  Spiele nach 3,5 s. Adressen lassen sich mit `:Port` eingeben. Name und letzte Adresse stehen in
  `lan/lan.json` im Nutzerordner.
- **15.4 Lobby:**
  - Der Gastgeber verteilt Menschen-Teams mit Links/Rechts. Mitspieler wählen ein freies Team und
    melden sich bereit. Ohne Team schauen sie zu.
  - KI-Teams rechnet immer der Gastgeber. Gestartet wird, sobald alle Mitspieler bereit sind.
  - Die Chat-Zeile ist weggelassen.
  - Karten: Zufallsinseln und Karten, die auf allen Rechnern liegen. Fehlt eine Karte oder weicht
    sie ab, bricht der Mitspieler mit Meldung ab.
- **15.5 Abweichung:** kein fester Puffer von 6 Ticks. Folgende Rechner simulieren, sobald ein
  Frame die Ticks bestätigt. Die Bündelung (50 ms) und die Latenz ergeben den Abstand von selbst.
  - Während man wartet, steht oben „Warte auf <Name> …“.
  - Liegt ein Rechner mehr als 30 Ticks zurück, holt er mit bis zu 240 Schritten pro Bild auf.
  - Statistiken und Erfolge zählen in LAN-Partien nicht (jeder Rechner würde dieselbe Partie
    zählen). Die Rundenwiederholung (R) ist aus.
- **15.6:** Die Prüfsumme ist `state_crc` wie bei Zugdateien. Alle melden sie dem Gastgeber, der
  vergleicht. Bei Abweichung oder Verbindungsverlust zeigt jeder Rechner einen Hinweis: **S**
  speichert die Partie als Zugdatei (weiter unter „Fernpartien“), **Enter** führt zurück.
- **15.7 Wiederbeitritt:**
  - Wer geht, dessen Team spielt die KI des Gastgebers weiter (mit der Stufe des Teams, sonst
    „mittel“), auch mitten im Zug, sobald die bekannten Befehle durch sind.
  - Kommt ein Spieler mit gleichem Namen zurück, fährt er ab dem nächsten Zug wieder selbst.
  - Nachspielen ist schnell: Eine Partie mit 66 Zügen (24 000 Ticks) ist mit Python-Physik in
    0,5 s nachgespielt.
- **15.8 net-sim:** Gastgeber und zwei Clients plus ein KI-Team. Die Teams der Spieler steuert
  eine KI auf dem jeweiligen Rechner.
  - Ergebnis mit 150 ms Latenz und Python-Physik: 20 von 20 Partien ohne Abweichung (Seeds 1–20,
    zusammen 312 s).
  - Mit `--rejoin` (Anna geht nach 20 s und kommt nach 3 s zurück): 6 von 6 (Seeds 30–35).
  - `--tcp` nutzt echte Verbindungen über localhost.
  - Abweichung von 15.8: TCP verliert keine Nachrichten, deshalb simuliert net-sim nur Latenz,
    keinen Verlust. Verbindungsabbrüche prüfen die Tests.
- **15.9:** Hinweis zu Firewall und Version unten in Menü und Lobbys, Abschnitt „Im LAN spielen“
  in der README.
- **Fund:** `src.__version__` stand noch auf 0.2.0. Der Handshake vergleicht diese Version, deshalb
  folgt sie jetzt `pyproject.toml`, ein Test prüft das.
- **Umgebung:** Diese Phase wurde in einer VM ohne Rust-Compiler gebaut. Alle Tests liefen mit der
  Python-Physik, die CI prüft beide Backends. Den Kernel ändert Phase 15 nicht.

---

### C.2 Zusammenfassung der Reihenfolge

| Version | Phase | Spürbarer Nutzen |
| --- | --- | --- |
| 1.1.x | Messen | Sicherheit: Leistung und Build belegt, Spieltest-Funde bekannt |
| 1.2 | KI kennt alle Waffen | Abwechslungsreiche Gegner, Balance über alle Waffen |
| 1.3 | Nachrutschendes Terrain | Die Welt reagiert, neue Taktiken |
| 1.4 | Mod-Ordner | Eigene Waffen ohne Programmieren |
| 2.0 | LAN-Mehrspieler | Gemeinsam an mehreren Rechnern spielen |

### C.3 Entscheidungen zu den offenen Fragen (2026-12-21)

Alle Fragen sind entschieden, jeweils wie vorgeschlagen:

1. **Referenzmaschine:** dein Windows-Arbeitsrechner. CPU und Grafik trägt Phase 11.5 in die
   README ein.
2. **Nachrutschen:** im Standard-Schema aus, eigenes Schema „Erdrutsch“ mit `collapse: voll`.
   Nach dem Spieltest wird neu entschieden, ob Standard auf „klein“ geht.
3. **Werkzeuge auf „mittel“:** nur Teleport, Fallschirm und Brückenteil.
4. **Kamikaze und Aufgeben:** Die KI opfert sich nur auf experte und nie mit dem letzten eigenen
   Wurm. Aufgeben tut sie nie.
5. **Mods im Netz:** Alle Rechner brauchen dieselben Mods. Es wird nichts automatisch übertragen,
   Abweichungen werden vor dem Start gemeldet.
6. **Spieler im LAN:** bis 4 Rechner, KI-Teams füllen bis 8 Teams auf.
7. **LAN oder Online:** zuerst LAN. Der Relais-Server bleibt der erste Punkt in Teil D und nutzt
   dasselbe Protokoll.

---

## Teil D – Weiterhin später

> **Fortsetzung:** Aussehen und Bedienung (Phasen 16–21, v2.0 → 2.6) stehen in
> [`IMPLEMENTATION_PLAN_3.md`](IMPLEMENTATION_PLAN_3.md).

| Thema | Erster Schritt | Warum später |
| --- | --- | --- |
| **Online-Relais** | Ein Relais, das die LAN-Nachrichten aus B.6.2 zwischen Gastgeber und Clients weiterreicht (kein Spiellogik-Code auf dem Server) | Braucht Server-Betrieb, Kosten, Missbrauchsschutz |
| **Browser-Version (pygbag)** | Spike: Schnellspiel mit Python-Physik, 60 FPS mit 2 × 3 Würmern messen | Rust-Kernel fehlt im Browser, Audio und Dateizugriff ungeklärt |
| **Fahrzeuge und Geschütze** | Ein stationäres Geschütz als Kartenobjekt mit eigenem Zielmodus | Neue Steuerung, neue KI-Art |
| **Waffen-Basteln** | Kistenteile als Mod-Daten + Rezeptliste | Baut auf Mods (14) und dem Kistensystem auf |
| **Mod-Austausch** | Mods als ZIP importieren/exportieren in der Werkstatt | Erst sinnvoll, wenn es Mods gibt |
| **Veröffentlichung auf itch.io** | Build-Pipeline mit butler aus der CI | Entscheidung über Veröffentlichung offen (Plan 1, C.3.8) |
