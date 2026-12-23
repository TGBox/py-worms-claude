# Implementierungsplan: py-worms-claude 2.0 → 2.6 (Aussehen und Bedienung)

Stand: 2026-12-22 · Ausgangsbasis: v2.0.0 (Commit `46db106`, „Merge branch
'implementation-auto-run' (#12)“) · Vorgänger: [`IMPLEMENTATION_PLAN_2.md`](IMPLEMENTATION_PLAN_2.md)
(1.1 → 2.0, abgeschlossen) · **Umgesetzt: Phase 16, 17** · Nächster Schritt: **Phase 18** (Würmer) ·
Offene Fragen: entschieden (C.3)

Nach Plan 2 kann das Spiel inhaltlich fast alles. Dieser Plan kümmert sich darum, wie es sich
anfühlt und aussieht: Animationen, Waffensteuerung und Menüs. Aufbau wie zuvor:

- **Teil A – Ideen:** Befund, Kandidaten, Stresstest, Richtung, Abgrenzung.
- **Teil B – Spezifikation:** Render-Kette mit Zoom, UI-Baukasten, Maussteuerung, Animationen,
  Effekte, Menüs und HUD.
- **Teil C – Umsetzungsreihenfolge:** Phasen 16–21 mit Aufgaben, Abnahmekriterien und Tests.
- **Teil D – Später:** Bewusst verschobene Themen.

Neue Architekturentscheidungen bekommen ADR-0016 bis ADR-0018 in [`docs/adr/`](adr/).

---

## Teil A – Ideen

### A.1 Problemstellung (How Might We)

> Wie machen wir das Spiel **auf den ersten Blick lesbar und lebendig** und **mit Maus und Tastatur
> angenehm steuerbar**, ohne den deterministischen Kern, die Replays, die Zugdateien oder das
> LAN-Spiel anzufassen?

### A.2 Befund aus dem Bestand (2026-12-22, Screenshots ohne Fenster)

| Befund | Beleg | Folge |
| --- | --- | --- |
| Würmer sind winzig | Welt 2000 × 1000 px, Bild 1280 × 720, kein Kamera-Zoom, Wurmradius 7 px | Gesichter, Hüte, Waffe in der Hand gehen unter, Animationen wirken steif |
| Fadenkreuz und Ladestärke kaum sichtbar | `WorldRenderer._draw_aim`: kleiner Ring; Ladebalken nur als Wurmdetail | Man zielt nach Gefühl, Treffer wirken zufällig |
| Waffe in der Hand kaum erkennbar | `draw_weapon` zeichnet die Vektorform in Wurmgröße | Unklar, was ausgerüstet ist |
| Waffenmenü überladen | 54 Felder, viele mit „0x“; Kategorien abgeschnitten („Artil“, „Geweh“, „Verrü“) | Langes Suchen, unruhiges Bild |
| Maus im Spiel kaum genutzt | Links nur für Zielpunkt-Waffen, rechts Menü/Kamera ziehen, Mausrad dreht nur das Brückenteil | Zielen nur per Pfeiltasten, kein Wechsel per Mausrad |
| Zwei Stile in den Menüs | Hauptmenü: Archivo/Fira, gleitendes Fadenkreuz, KI-Partie im Hintergrund. Alle anderen: zentrierte Textlisten (`ListMenuScene`) | Wirkt unfertig. „Battle einrichten“ ist eine lange Liste ohne Struktur |
| Pause und Spielende schlicht | Pausenmenü als Textliste, Spielende als Banner | Große Momente verpuffen, Statistik (`MatchStats`) bleibt ungenutzt |
| Explosionen einfach | `Effects`: Partikel, Wackeln, Erdbrocken, Glut | Treffer könnten viel wuchtiger aussehen |
| Szenenwechsel hart | `Game.run` tauscht die Szene im selben Bild | Wirkt ruckartig |

### A.3 Kandidaten

| Idee | Nutzen | Aufwand | Entscheidung |
| --- | --- | --- | --- |
| **Kamera-Zoom** (stufenlos, Standard 1,5×) | Würmer, Waffen und Effekte werden sichtbar, macht alle anderen Verbesserungen erst wirksam | M | ✅ Phase 16 |
| **UI-Baukasten** im Stil des Hauptmenüs (Panels, Karten, Knöpfe, Schieber, Reiter, Tooltips) | Ein Stil für alle Bildschirme, weniger Code pro Menü | M | ✅ Phase 16 |
| **Szenenübergänge** (Überblenden, Schieben) | Ruhiger Gesamteindruck | S | ✅ Phase 16 |
| **Screenshot-Galerie** (`uv run screens`) | Vorher/Nachher für jede Phase ohne Spielen | S | ✅ Phase 16 |
| **Zielen und Laden sichtbar** (Fadenkreuz, Winkel, Ladebogen) | Treffsicherheit, klare Rückmeldung | S | ✅ Phase 17 |
| **Mit der Maus zielen und laden** | Schnell und intuitiv | M | ✅ Phase 17 |
| **Waffenmenü neu** (leere ausblenden, lesbare Kategorien, Infofeld) | Schneller finden, ruhiger | M | ✅ Phase 17 |
| **Schnellleiste und letzte Waffe** | Wechsel ohne Menü | S | ✅ Phase 17 |
| **Lebendigere Würmer** (Atmen, Quetschen und Dehnen, Landen, Treffer, Tod, Ertrinken) | Charme, Lesbarkeit | M | ✅ Phase 18 |
| **Waffe in der Hand** (gemalte Icons, Ziehen/Wegstecken, Rückstoß, Mündungsfeuer) | Klar, was ausgerüstet ist | M | ✅ Phase 18 |
| **Explosionen und Geschosse** (Feuerball, Rauch, Funken, Druckwelle, Brandspuren, Spuren je Geschoss) | Treffer mit Wucht | M | ✅ Phase 19 |
| **Alle Untermenüs im neuen Stil**, „Battle einrichten“ neu | Einheitlich, übersichtlich | L | ✅ Phase 20 |
| **HUD neu, Pausenmenü, Ergebnisbildschirm mit Statistik und Revanche** | Lesbar im Spiel, große Momente am Ende | M | ✅ Phase 21 |
| Sprite-Sheets / gezeichnete Grafik statt prozedural | Anderer Stil | L | ❌ Stil bleibt prozedural (Plan 1, C.3.2) |
| Animierte Hintergründe pro Thema (Parallaxe, Wolken) | Atmosphäre | M | ⏸ Teil D |
| Kamerafahrten und Zeitlupe neu | Kino-Gefühl | S | ⏸ Teil D (Kill-Kamera aus 10.2 bleibt) |

### A.4 Stresstest und versteckte Annahmen

1. **„Zoom kostet zu viel Leistung.“** Die Welt müsste bei 1,5× pro Bild skaliert werden.
   *Gegenmaßnahme:* Nur den sichtbaren Ausschnitt rendern (Bildgröße / Zoom) und einmal mit
   `pygame.transform.smoothscale` hochskalieren. Schrift (Namen, Lebenspunkte, Sprechblasen) wird
   danach in voller Auflösung gezeichnet, damit sie scharf bleibt. `bench` misst mit Zoom.
   Ziel unverändert: p95 ≤ 16,7 ms bei 4 × 4.
2. **„Mauszielen bricht Replays, Zugdateien und LAN.“** *Gegenmaßnahme:* Kein neuer Kernbefehl. Die
   Szene übersetzt die Mausposition in die vorhandenen Befehle `aim(delta)` und `face(direction)`,
   höchstens einmal pro Simulationsschritt. Die Befehle landen wie Tasteneingaben im Protokoll.
   Kein Feld im Kern ändert sich.
3. **„Mehr Befehle pro Zug blähen Zugdateien und LAN-Frames auf.“** Mauszielen erzeugt pro Schritt
   einen `aim`-Befehl mit wechselnden Werten. *Gegenmaßnahme:* Nur senden, wenn sich der Winkel um
   mehr als 0,5° ändert, und Deltas auf 1/1000 rad runden. Messung: Größe einer Zugdatei mit
   Mauszielen vorher/nachher (Ziel: höchstens doppelt so groß).
4. **„Effekte verändern die Simulation.“** Alle neuen Animationen und Effekte sind reine
   Darstellung (kosmetischer Zufall, `world.bus`-Ereignisse). Der vorhandene Test
   `test_effects_do_not_change_the_simulation` wird auf die neuen Effekte erweitert.
5. **„Ein neuer UI-Baukasten zieht einen Umbau aller Menüs nach sich, bevor etwas sichtbar wird.“**
   *Gegenmaßnahme:* Der Baukasten wird zuerst an einem Bildschirm (Optionen) erprobt.
   `ListMenuScene` bekommt den neuen Look als Standard, damit alle Listen sofort mitziehen, auch
   bevor sie einzeln überarbeitet sind.
6. **„Maus und Tastatur streiten sich.“** *Gegenmaßnahme:* Die zuletzt benutzte Eingabe gewinnt.
   Wer Pfeiltasten drückt, zielt per Taste, bis die Maus wieder bewegt wird. Das Fadenkreuz zeigt
   den Modus.
7. **„Barrierefreiheit leidet.“** „Effekte reduziert/aus“ (3b.4) gilt für alle neuen Effekte und
   Übergänge. HUD-Skalierung bleibt, Farbenblind-Paletten gelten auch für Teamkarten und HUD.

### A.5 Empfohlene Richtung

Zuerst die Grundlagen (16): Zoom, Baukasten, Übergänge und die Screenshot-Galerie, mit der jede
weitere Phase sichtbar geprüft wird. Danach die Waffensteuerung (17), weil sie das Spielen am
stärksten verändert. Dann die Würmer (18) und die Effekte (19), die vom Zoom leben. Zum Schluss
die Menüs (20) und das HUD mit Pause und Spielende (21), die auf dem Baukasten aufbauen.

### A.6 Nicht im Umfang

- Keine Änderung an Spielregeln, Physik, Waffenwerten oder Kernel. Ausnahme: neue Darstellungs-
  Ereignisse auf `world.bus`, wenn ein Effekt Informationen braucht, die es noch nicht gibt.
- Keine Sprite-Sheets oder Grafikdateien außer den vorhandenen Icons und Schriften.
- Keine neue UI-Bibliothek (ADR-0004 bleibt: eigene Widgets).
- Keine Controller-spezifischen Menüs. Das Gamepad bleibt über die Tastenabbildung (10.5) nutzbar.

---

## Teil B – Spezifikation

### B.1 Render-Kette mit Zoom (ADR-0016)

```text
Simulation (core) ──► WorldRenderer.draw(world_layer, camera)       # Ausschnitt in 1/zoom
                       │  Himmel, Berge, Terrain, Objekte, Würmer, Geschosse, Effekte
                       ▼
                   smoothscale(world_layer → canvas)                 # einmal pro Bild
                       ▼
                   Overlays in voller Auflösung: Namen, Lebenspunkte, Sprechblasen,
                   Fadenkreuz, Ladebogen, Zug-Bilanz, HUD, Menüs
```

- `Camera` bekommt `zoom` (1,0–2,5, Standard aus den Optionen, 1,5) und `target_zoom` (weiches
  Nachführen).
  - `view_world_size = view_size / zoom`.
  - `to_screen()` liefert Bildschirmkoordinaten in voller Auflösung, `to_layer()` Koordinaten auf
    der Weltebene.
  - Alle Zeichenfunktionen der Weltebene nutzen `to_layer()`, Overlays nutzen `to_screen()`.
- Steuerung des Zooms:
  - Strg + Mausrad oder Bild↑/Bild↓: Zoom ändern.
  - Taste Z: Übersicht (ganze Karte) ↔ letzter Zoom.
  - Die Kill-Kamera (10.2) zoomt kurz auf 2,0× heran.
- Die Kamera folgt wie bisher, mit Rand 25 % der Ansicht. Beim Zielen schiebt sie sich leicht in
  Blickrichtung (Vorausschau 15 % der Ansicht).
- Der Zuschauermodus im Hauptmenü und der GIF-Export bleiben bei 1,0× (Übersicht).

### B.2 UI-Baukasten (`src/ui/`, ADR-0017)

```python
@dataclass(frozen=True)
class Theme:                       # src/ui/theme.py, one instance for the whole game
    bg: Color; panel: Color; panel_edge: Color; text: Color; muted: Color
    accent: Color; danger: Color
    font_title: str = "ArchivoBlack-Regular"; font_body: str = "FiraSans-Medium"
    radius: int = 10; gap: int = 12; anim: float = 0.18   # seconds for hover/slide

class Widget:                      # src/ui/widgets.py
    rect: pygame.Rect
    focusable: bool
    def handle(self, event, ctx) -> bool: ...     # True = consumed
    def update(self, dt: float) -> None: ...      # hover/press animations
    def draw(self, canvas, theme: Theme) -> None: ...

# Bausteine: Label, Button, Toggle, Stepper (◄ Wert ►), Slider, TextInput,
# Card (Teamkarte), Tabs, ListView (scrollt), Tooltip, Panel, Row/Column (einfaches Layout)
```

- **Fokus und Navigation:**
  - Pfeiltasten wandern zum nächsten fokussierbaren Widget in Pfeilrichtung (geometrisch).
  - Enter löst aus, Links/Rechts ändert Stepper und Schieber, Esc geht zurück.
  - Die Maus fährt Fokus und Hover. Das gleitende rote Fadenkreuz aus dem Hauptmenü ist der
    Fokuszeiger überall.
- **`UiScene(Scene)`:** Grundklasse mit Hintergrund (abgedunkelte, unscharfe Momentaufnahme der
  Zuschauerpartie oder ein Themen-Verlauf), Titelzeile, Inhaltsbereich und Fußzeile mit Tasten-
  hinweisen.
- **`ListMenuScene`** zeichnet ab Phase 16 über den Baukasten: linksbündige Spalte im
  Hauptmenü-Look statt zentrierter Text. So ziehen alle Listen sofort mit. Die Schnittstelle
  (`items()`, `MenuItem`) bleibt.
- **Szenenübergänge:** `Game` hält beim Wechsel das letzte Bild fest und blendet in `Theme.anim`
  · 1,5 über: Überblenden für Menüs, Schieben für „tiefer/zurück“, Schwarzblende vor einer
  Partie. Mit „Effekte aus“ wird hart umgeschaltet.

### B.3 Waffensteuerung (ADR-0018)

#### B.3.1 Zielen mit der Maus

- Ist die Maus aktiv (zuletzt bewegt) und eine Zielwaffe ausgerüstet (`CHARGED` oder `ANGLE`),
  berechnet die Szene pro Simulationsschritt aus der Mausposition:
  - `facing`: links oder rechts vom Wurm → `face(±1)`, wenn es abweicht und erlaubt ist.
  - `angle`: Winkel zur Horizontalen, begrenzt auf `AIM_MIN..AIM_MAX` → `aim(angle - worm.aim)`,
    wenn die Abweichung größer als 0,5° ist (auf 1/1000 rad gerundet).
- Linke Maustaste halten lädt (`start_charge`), Loslassen schießt (`release_charge`).
  `ANGLE`-Waffen schießen beim Klick (`fire_direct`). Zielpunkt-Waffen bleiben wie bisher (Klick
  setzt das Ziel).
- Die rechte Maustaste öffnet weiter das Waffenmenü, Ziehen mit rechts verschiebt die Kamera.
  Neu ist der Rand-Bildlauf, wenn die Maus 12 px am Bildrand steht (in den Optionen abschaltbar).
- Tastatur bleibt voll nutzbar, die zuletzt benutzte Eingabe gewinnt (A.4.6).

#### B.3.2 Sichtbares Zielen und Laden

- **Fadenkreuz:** Ring mit Punkt in 60 px Abstand (Bildschirm, unabhängig vom Zoom), in Teamfarbe
  mit dunklem Rand. Kleine Winkelanzeige („35°“) daneben, 1 s nach der letzten Änderung
  ausgeblendet.
- **Ladebogen:** Ein Bogen um den Wurm, der sich mit der Ladung von Grün über Gelb nach Rot
  füllt, plus eine dicker werdende Linie in Zielrichtung. Ein Ton steigt mit der Ladung an.
- **Zünder und Abprall** (1–5, +/−) erscheinen als kleine Plakette am Fadenkreuz („3 s · hoch“).
- **Zielhilfe-Linie** (10.9) bleibt optional, zeigt aber nur die ersten 30 % der Flugbahn
  (kein Spoiler).

#### B.3.3 Waffenmenü neu

```text
┌ Waffen ──────────────────────────────────────────── [Alle zeigen: Tab] ┐
│ Artillerie │ ▣ Bazooka ∞  ▣ Lenkrakete 2  ▣ Mörser 3  ▣ Granate ∞ …   │
│ Gewehre    │ ▣ Schrotflinte ∞  ▣ Uzi 3                                 │
│ Nahkampf   │ ▣ Feuerfaust 3  ▣ Baseballschläger 2                      │
│ …          │                                                           │
├────────────┴───────────────────────────────────────────────────────────┤
│ [Icon groß] Bazooka – Rakete mit Windeinfluss. Laden: Leertaste/Maus.  │
│ Schaden 50 · Radius 50 · Munition ∞ · verfügbar                        │
└─────────────────────────────────────────────────────────────────────────┘
```

- Standard: nur Waffen mit Munition oder „ab Runde N“ (gedimmt mit Schloss und Rundenzahl).
  Tab schaltet auf alle Waffen um.
- Kategorien als volle Namen in einer festen linken Spalte, F1–F8 springen dorthin.
- Felder 56 px mit großem Icon, Munition als Plakette, Mausrad scrollt bei Überlänge.
- Infofeld unten: großes Icon, ein Satz Beschreibung (neues Feld `WeaponDef.description`, deutsch,
  für alle 54 Waffen), Kennwerte aus den Parametern, Steuerhinweis je `AimMode`.
- Öffnen und Schließen gleitet von rechts herein (0,15 s). Beim Öffnen springt der Cursor auf die
  aktuelle Waffe.

#### B.3.4 Schnellleiste und letzte Waffe

- Leiste mit 6 Feldern über dem Waffenfeld im HUD: zuletzt benutzte Waffen (neueste links).
  Angeheftete Waffen (im Waffenmenü per Taste F oder Mittelklick) bleiben vorne.
- Wechsel:
  - Mausrad, wenn die Maus nicht über dem Menü steht und kein Brückenteil ausgerüstet ist (dort
    dreht das Rad weiter das Teil).
  - Taste X: zurück zur vorigen Waffe.
  - Klick auf ein Feld.
- Gespeichert pro Team im Teamprofil (`favorites`, optional, mit Migration). Im Spiel ist die
  Auswahl ein normaler `select_weapon_key`-Befehl.

### B.4 Wurm-Animationen

- **Grundlage:** `WormAnimator` bekommt pro Wurm einen kleinen Animationszustand
  (`WormAnim`: Zeit in der Pose, vorige Pose, Federwerte für Quetschen und Dehnen,
  Blickrichtung). Zwischen Posen wird 0,1 s überblendet (Wirbelsäulen-Punkte interpoliert).
- **Neue und verbesserte Posen:**

| Pose | Darstellung |
| --- | --- |
| idle | Atmen (Körper hebt/senkt sich 0,5 px, 2,5 s), gelegentlich Umschauen und Kopfkratzen |
| walk | Kriechwelle mit Kopfnicken, Staubwölkchen alle zwei Wellen |
| jump / high_jump | Absprung gestaucht (0,08 s), im Flug gedehnt, Landung gestaucht mit Wackeln |
| backflip | wie bisher, plus Bewegungsunschärfe-Spur |
| fall | Arme- und Schreck-Gesicht nach 0,4 s Fall, Federn am Ende eines langen Falls |
| aim | Waffe sichtbar (B.4.1), Kopf folgt dem Winkel, Körper lehnt leicht mit |
| hurt | Aufblitzen weiß (0,06 s), Rückstoß-Stauchung, Sterne bei Fallschaden |
| drown | Strampeln, Blasen, Untergehen als Effekt an der Stelle aus `WormDrowned` (heute verschwindet der Wurm direkt) |
| death | Aufblähen und Plopp mit Konfetti-Wölkchen, danach fällt der Grabstein (Effekte) |
| victory | Tanz je Team (vorhanden), plus Hüpfen im Takt |
| idle_long | nach 8 s ohne Eingabe: gähnen, Sonnenbrille aufsetzen (nur aktiver Wurm) |

- **B.4.1 Waffe in der Hand:**
  - Gezeichnet wird das gemalte Icon (128 px) auf 30 px Weltgröße skaliert, gedreht und
    gespiegelt. Pro Waffe und Winkelstufe (64 Stufen) wird es zwischengespeichert. Fehlt ein Icon,
    nimmt der Wurm die Vektorform.
  - Ziehen und Wegstecken (0,15 s) bei Waffenwechsel und Zugende.
  - Rückstoß: Waffe und Körper zucken 3 px zurück, Mündungsfeuer bei Gewehren.
  - Werkzeuge in der Hand: Seilrolle, Bohrer, Lötlampe.
- Alle Zeiten skalieren mit „Effekte reduziert“ nicht, nur Partikel werden weniger.

### B.5 Explosionen und Geschosse

| Effekt | Darstellung | Auslöser |
| --- | --- | --- |
| Feuerball | 3 Schichten (weiß → gelb → orange), wächst 0,12 s, schrumpft 0,25 s, Größe nach Radius | `Explosion` |
| Druckwelle | heller Ring, der sich auf 1,6 × Radius ausdehnt und verblasst | `Explosion` (ab Radius 30) |
| Rauch | 6–14 graue Wolken, steigen auf, treiben mit dem Wind, werden größer und blasser | `Explosion` |
| Funken | schnelle helle Punkte mit Schweif | `Explosion`, Treffer von Gewehren |
| Brandspuren | dunkler Rand um den Krater in der Terrain-Textur, nur Darstellung | `Explosion` |
| Erdbrocken | wie bisher, plus kleine Staubwolke beim Aufprall | vorhanden |
| Flugspur | je Geschossart: Rauch (Rakete), Funken (Lunte), Glitzer (Schaf/Verrückt), keine (Granate) | Geschoss in der Luft |
| Mündungsfeuer | Stern an der Waffenmündung, 0,05 s | `WeaponFired` |
| Aufschlag ohne Explosion | Staubwölkchen | Abprallen der Granate |
| Wasser | Platscher nach Größe, Ringe | vorhanden, verstärkt |

- Ein Partikel-Pool mit festen Obergrenzen (500 Partikel, 60 Rauchwolken). Überzählige Effekte
  werden zuerst ausgedünnt.
- Feuerball und Rauch werden als vorberechnete weiche Kreise gezeichnet (Cache je Radiusstufe),
  nicht pro Bild neu erzeugt.

### B.6 Menüs im neuen Stil

- Jeder Bildschirm nutzt `UiScene` und den Baukasten. Reihenfolge nach Nutzungshäufigkeit:
  Battle einrichten, Optionen, Teams, Schema-Editor, LAN, Fernpartien, Mods, Kampagne/Tutorial,
  Tastenbelegung, Karten-Editor (nur Rahmen und Seitenleiste).
- **„Battle einrichten“:**

```text
┌ Battle einrichten ────────────────────────────────────────────────────────┐
│ ┌ Teams (2–8) ─────────────────────────────┐  ┌ Karte ─────────────────┐ │
│ │ [Team Rot   ] [Die Piraten] [ + Team ]   │  │ [Vorschau 320×160]     │ │
│ │  Mensch       KI Mittel                  │  │ ◄ Zufällig ►  Seed …   │ │
│ │  ♥100% ⏱100%  ♥100% ⏱100%               │  │ Code: INSEL-4821-…     │ │
│ └──────────────────────────────────────────┘  └────────────────────────┘ │
│ ┌ Regeln ───────────────────────────────────────────────────────────────┐ │
│ │ Schema ◄ Standard ►   Würmer ◄ 3 ►   [Schema bearbeiten]              │ │
│ └───────────────────────────────────────────────────────────────────────┘ │
│                                              [ Zurück ]  [ Spiel starten ] │
└───────────────────────────────────────────────────────────────────────────┘
```

  - Teamkarten zeigen Fahne, Farbe, Hut und Steuerung. Enter auf eine Karte öffnet die Details
    (Handicap, Bonus-Superwaffe) in einem kleinen Dialog.
  - Die Kartenvorschau wird immer gezeigt. Bei Zufallskarte mit zufälligem Seed wird ein Seed
    gezogen und angezeigt („Neu würfeln“).
  - Die Steuerungshilfe zieht in die Fußzeile, kurz und einzeilig.

### B.7 HUD, Pause, Spielende

- **HUD:**
  - Oben Mitte: Zugzeit als Ring mit Zahl, darunter Team und Wurm.
  - Unten links: Waffenfeld mit Icon, Munition, Zünder und der Schnellleiste darüber.
  - Unten Mitte: Teamleisten mit Punkten pro Wurm (Lebenspunkte als Füllung), sortiert nach
    Gesamtleben.
  - Unten rechts: Wind als Pfeil mit Stärke-Strichen und kleinen treibenden Partikeln.
  - Hinweise oben links nur in den ersten zwei Zügen oder nach H (Hilfe ein/aus).
- **Pause:** Panel mit Weiter, Optionen (Lautstärke, Effekte direkt umschaltbar), Wiederholung,
  GIF, Partie speichern (F9), Spiel verlassen (mit Rückfrage). Die Welt dahinter bleibt sichtbar
  und wird unscharf.
- **Spielende:** Siegerbanner mit Teamfarbe und Siegestanz. Danach eine Ergebniskarte je Team:
  - Schaden verteilt/erhalten, Kills, Ertrunkene.
  - Beste Waffe, „Wurm der Partie“, Eigentore.
  - Neue Erfolge.

  Knöpfe: Revanche (gleiche Teams und Regeln, neuer Seed), Wiederholung, GIF, Menü. In LAN-Partien
  und Missionen fehlen „Revanche“ bzw. „Wiederholung“ je nach Modus.

---

## Teil C – Umsetzungsreihenfolge

### C.0 Arbeitsweise (unverändert)

- Jede Phase endet mit grünen Tests in beiden Backends, Ruff ohne Befund, Entscheidungslog unter
  der Phase und einer Release-Version (CHANGELOG/SemVer).
- Jede Phase legt mit `uv run screens` eine Vorher/Nachher-Galerie an. Die Bilder werden nicht
  eingecheckt (`build/screens/`).
- `bench` (4 × 4, Rust und Python, mit Grafik) am Ende jeder Phase: p95 ≤ 16,7 ms.
- Darstellung bleibt Darstellung: kein `pygame` in `src/core`, Simulation unverändert
  (Determinismus-Tests, Zugdateien, `net-sim` grün).

### C.1 Abhängigkeiten

```text
Phase 16 (Zoom, Baukasten, Übergänge, Galerie)
   ├──► Phase 17 (Waffensteuerung)
   ├──► Phase 18 (Würmer) ──► Phase 19 (Effekte)
   └──► Phase 20 (Menüs) ──► Phase 21 (HUD, Pause, Spielende)
```

17, 18/19 und 20 sind nach Phase 16 unabhängig voneinander. 21 nutzt Baukasten und Schnellleiste
aus 17.

---

### Phase 16 – Grundlagen: Zoom, Baukasten, Übergänge (v2.1) · M · ADR-0016, ADR-0017

| # | Aufgabe |
| --- | --- |
| 16.1 | `scripts/screens.py` und Skript `screens`: rendert ohne Fenster 15 Szenen (Hauptmenü, Battle einrichten, Optionen, Zielen, Laden, Flug, Explosion, Waffenmenü, Pause, Spielende, LAN-Lobby …) nach `build/screens/<name>.png`. Vorher-Galerie von v2.0 anlegen |
| 16.2 | `Camera.zoom` mit weichem Nachführen, `to_layer()`/`to_screen()`, Render-Kette nach B.1. Overlays (Namen, Lebenspunkte, Sprechblasen, Fadenkreuz) in voller Auflösung |
| 16.3 | Zoom-Steuerung (Strg+Mausrad, Bild↑/↓, Z), Standard-Zoom in den Optionen (1,0/1,25/1,5/2,0), Kill-Kamera zoomt heran |
| 16.4 | `src/ui/`: Theme, Widgets nach B.2, Fokus-Navigation geometrisch, Tooltip |
| 16.5 | `UiScene` mit Hintergrund (Momentaufnahme der Zuschauerpartie, abgedunkelt und weichgezeichnet). `ListMenuScene` zeichnet im neuen Look |
| 16.6 | Szenenübergänge in `Game` (Überblenden, Schieben, Schwarzblende), abschaltbar über Effekte |
| 16.7 | Optionen als erster Bildschirm komplett mit dem Baukasten (Reiter: Grafik, Ton, Steuerung, Barrierefreiheit) |

**Abnahme:**
- Bei 1,5× sind Gesichter und Hüte klar erkennbar (Galerie), Namen bleiben scharf.
- `bench --render` 4 × 4 bei 1,5×: p95 ≤ 16,7 ms mit Rust und mit Python-Physik.
- Alle Listenmenüs erscheinen im neuen Look ohne Änderung an ihrer Logik.
- Übergänge laufen und sind mit „Effekte aus“ aus.

**Tests:**
- Kamera-Umrechnung (Hin- und Rückweg bei allen Zoomstufen).
- Fokus-Navigation im Raster.
- Jede Szene der Galerie rendert ohne Ausnahme.
- Übergang endet nach der festgelegten Zeit.
- Simulation unverändert mit Zoom (Determinismus-Test).

**Status: umgesetzt (2026-12-22).** Entscheidungslog (ADR-0016, ADR-0017):

- **16.1 Abweichung:** Die Galerie liegt als `src/screens.py` im Paket statt unter `scripts/`.
  So funktioniert `uv run screens` ohne Pfadtricks.
  - 15 Szenen in etwa 4 s, Daten in einem temporären Ordner, nie im Nutzerordner.
  - `--sheet` legt eine Übersichtsseite an, `--label vorher/nachher` trennt die Stände.
  - Die Vorher-Galerie von v2.0 liegt unter `build/screens/vorher/` (nicht eingecheckt).
- **16.2 Render-Kette:**
  - `to_screen()` meint jetzt die Weltebene, `to_canvas()` das fertige Bild. `to_world()` und
    `pan()` nehmen Bildpixel.
  - Scharf obendrauf: Namen, Lebenspunkte, Zugmarker, Sprechblasen, Missionsmarker,
    Modus-Anzeigen und die Brückenteil-Vorschau. Fadenkreuz und Ladeanzeige bleiben bis
    Phase 17 auf der Weltebene.
  - Grafik p95 bei 4 × 4 mit Python-Physik: 1,16 ms (1,0×), 1,20 ms (1,5×), 0,91 ms (2,0×),
    3,52 ms (Übersicht). Gedränge 8 × 8 bei 1,5×: 2,24 ms, Luftschlag: 3,16 ms. Bild p95 bleibt in
    allen Szenarien unter 16,7 ms.
  - `bench --zoom` misst bei festem Zoom.
- **16.3 Steuerung:**
  - Strg+Mausrad zoomt um den Mauszeiger, Bild↑/Bild↓ in Stufen von 1,25×, Z schaltet die
    Übersicht (ganze Kartenbreite) um. Alle drei Tasten sind frei belegbar.
  - Das Mausrad ohne Strg dreht wie bisher das Brückenteil, der Waffenwechsel kommt mit 17.5.
  - Die Kill-Kamera zoomt für ihre 1,2 s auf mindestens 2,0×.
  - Beim Zielen schiebt sich die Kamera um 15 % der Ansicht in Zielrichtung.
  - Option „Kamera-Zoom“ mit 1,0/1,25/1,5/2,0, Standard 1,5.
- **16.4 Abweichung:** Der Baukasten hat Überschrift, Notiz, Knopf, Schalter, Auswahl, Schieber
  und Texteingabe. Karten und eigene Listen kommen erst mit Phase 20, wenn „Battle einrichten“ sie
  braucht. Statt schwebender Tooltips steht der Hinweis zur fokussierten Zeile unten.
- **16.5:**
  - Der Hintergrund ist die KI-Partie des Hauptmenüs ohne das Menü darauf, zweistufig
    weichgezeichnet und abgedunkelt.
  - `ListMenuScene` zeichnet linksbündig im Hauptmenü-Look, mit Fokusbalken und gleitendem
    Fadenkreuz. Zu lange Einträge werden kleiner statt abgeschnitten.
  - Eigene Bildschirme (Kampagne, Pause, Spielende) folgen in 20/21.
- **16.6 Abweichung:** kein Schieben zwischen Bildschirmen, weil die Szenen keine Richtung
  (tiefer/zurück) kennen. Überblenden in 0,27 s, vor einer Partie eine Schwarzblende. Mit
  „Effekte aus“ wird hart umgeschaltet.
- **16.7:**
  - Reiter Grafik, Ton, Steuerung, Barrierefreiheit, jeder Wert mit Hinweis.
  - Der Ton-Regler zeigt Prozent.
  - Aus der Tastenbelegung geht es zurück auf den Reiter „Steuerung“.

---

### Phase 17 – Waffensteuerung (v2.2) · M · ADR-0018

| # | Aufgabe |
| --- | --- |
| 17.1 | Mauszielen nach B.3.1: Winkel und Richtung aus der Maus, Laden mit linker Maustaste, „zuletzt benutzte Eingabe gewinnt“, Rand-Bildlauf (Option) |
| 17.2 | Fadenkreuz, Winkelanzeige, Ladebogen mit Ton, Zünder-Plakette, verkürzte Zielhilfe (B.3.2) |
| 17.3 | `WeaponDef.description` für alle 54 Waffen (deutsch, ein Satz), Test: keine leer. Mod-Waffen dürfen `description` mitbringen (Mod-Format bleibt `format: 1`, Feld optional) |
| 17.4 | Waffenmenü neu nach B.3.3: verfügbare Waffen, gedimmte „ab Runde N“, Tab = alle, volle Kategorienamen, Infofeld, Gleiten |
| 17.5 | Schnellleiste und letzte Waffe nach B.3.4, Anheften im Menü, `favorites` im Teamprofil mit Migration |
| 17.6 | Tastenbelegung um X (letzte Waffe), Z (Übersicht), H (Hilfe) erweitern. Konflikte prüft der Belegungs-Editor |

**Abnahme:**
- Eine Partie ist nur mit der Maus spielbar: zielen, laden, schießen, Waffe wählen, Zielpunkt
  setzen.
- Replays, Zugdateien und LAN mit Mauszielen bleiben identisch (Prüfsummen).
- Zugdatei mit Mauszielen ist höchstens doppelt so groß wie mit Tastatur (gleicher Zug, Test).
- Im Waffenmenü sind im Standard-Schema höchstens 20 Felder sichtbar, alle Kategorienamen lesbar.

**Tests:**
- Maus → Befehle (Winkel, Richtung, Laden) mit festen Mauspositionen.
- Schwelle 0,5° verhindert Befehlsflut.
- Menü-Filter (verfügbar/gesperrt/alle).
- Schnellleiste: Reihenfolge, Anheften, X.
- Replay- und `net-sim`-Lauf mit einem Maus-Bot.

**Status: umgesetzt (2026-12-23).** Entscheidungslog (ADR-0018):

- **17.1 Mauszielen:**
  - Die Szene übersetzt die Maus in `face`/`aim`. Der Winkel rastet auf 0,01 rad ein, gesendet
    wird höchstens alle 2 Ticks. Steht die Maus still, entsteht kein Befehl.
  - Linke Maustaste halten lädt, Loslassen schießt. `ANGLE`-Waffen schießen beim Klick, Tiere
    zündet ein Klick.
  - Abweichung von B.3.1: Die 0,5°-Schwelle wurde zum 0,6°-Raster, damit gleiche Deltas gut
    gepackt werden.
  - Die zuletzt benutzte Eingabe gewinnt. Die Vorausschau der Kamera ist beim Mauszielen aus,
    sonst würde sie den Zielpunkt unter dem Zeiger verschieben.
  - Rand-Bildlauf erst nach einer echten Mausbewegung, damit ohne Fenster (Tests, Galerie)
    nichts wandert.
  - Neue Optionen „Mit der Maus zielen“ und „Kamera am Bildrand verschieben“, beide an.
- **17.2 Zielanzeige:**
  - Fadenkreuz in Teamfarbe mit dunklem Rand, 64 px vom Wurm, scharf über der gezoomten Welt.
  - Der Winkel steht 1 s nach jeder Änderung daneben.
  - Ladering um den Wurm (grün → gelb → rot) mit Strahl in Zielrichtung und einem Piepton, der
    mit jedem Achtel höher wird. Plakette „3 s · hoch“ für Waffen mit Zünder.
  - Zielt der Wurm steil nach oben, stehen Name und Lebenspunkte unter ihm statt unter dem
    Fadenkreuz.
  - Abweichung: Die Zielhilfe ist eine kurze gepunktete Linie (bis 100 px hinter dem
    Fadenkreuz), keine berechnete Flugbahn. Eine Vorschau der Flugbahn bräuchte die Physik im
    Renderer.
- **17.3:**
  - `WeaponDef.description` (leer) plus Tabelle `descriptions.py` mit einem Satz für alle
    54 Waffen. `WeaponDef.text` liefert den Satz.
  - Mods dürfen `description` mitbringen (bis 160 Zeichen, Format bleibt 1), das Beispiel-Mod
    hat drei.
- **17.4 Waffenmenü:**
  - Volle Kategorienamen, Felder 46 px mit 36-px-Icons, Infofeld mit Satz, Kennwerten (Schaden,
    Radius, Munition, Zustand) und Bedienhinweis. Es gleitet in 0,15 s herein und hinaus, das
    Mausrad scrollt in der Ansicht „alle“.
  - Abweichung: Die Felder sind 46 statt 56 px, sonst bräuchten die Werkzeuge im Standard schon
    einen Bildlauf.
  - Abweichung: „Alle zeigen“ liegt auf **0** statt Tab, weil Tab das Menü öffnet und schließt.
    Die Taste ist frei belegbar.
  - Abweichung von der Abnahme: Im Standard-Schema sind 30 Felder sichtbar statt höchstens 20,
    weil 16 Werkzeuge dort Munition haben. Die 23 leeren Felder („0x“) und leere Kategorien
    sind weg.
- **17.5 Schnellleiste:**
  - Sechs Felder: angeheftete Waffen, dann zuletzt benutzte, aufgefüllt mit Bazooka, Granate,
    Schrotflinte, Luftschlag, Seil, Teleporter (nur Waffen mit Munition).
  - Mausrad wechselt (beim Brückenteil dreht es weiter), X nimmt die vorige Waffe, ein Klick auf
    ein Feld wählt. Im Menü heftet **F** oder ein Mittelklick an.
  - `favorites` im Teamprofil. Ältere Dateien haben keine Favoriten, deshalb ist keine
    Migration nötig. Gespeichert werden nur eigene Teams des Spielers, nie die mitgelieferten.
    Ohne Profil gilt das Anheften nur für die Partie.
- **17.6:** Neue frei belegbare Tasten: X (vorige Waffe), F (anheften), 0 (alle Waffen),
  H (Tastenhilfe ein/aus). Z kam schon mit 16.3. Die Tastenhilfe oben links ist auf vier kurze
  Zeilen gekürzt, damit sie die Zuganzeige nicht berührt.
- **Abnahme:**
  - Replay mit Mauszielen identisch (Prüfsumme), LAN-Lauf mit Mausschuss ohne Abweichung.
  - Zugdatei 559 statt 266 Bytes (2,1×).
  - `bench` 4 × 4 mit Grafik: Grafik p95 1,33 ms.
  - Laufen bleibt auf der Tastatur. „Nur mit der Maus“ gilt für Zielen, Laden, Schießen, Waffe
    wählen und Zielpunkte setzen.

---

### Phase 18 – Lebendige Würmer und Waffe in der Hand (v2.3) · M

| # | Aufgabe |
| --- | --- |
| 18.1 | `WormAnim` pro Wurm, Überblenden zwischen Posen, Federwerte für Quetschen und Dehnen |
| 18.2 | Posen nach B.4: Atmen, Umschauen, Laufnicken mit Staub, Sprung-Stauchung, Landung, Schreck beim Fallen, Treffer-Blitz, Sterne |
| 18.3 | Ertrinken (Strampeln, Blasen) und Tod (Aufblähen, Plopp) als Darstellung vor dem Grabstein. Beides hängt an den vorhandenen Ereignissen `WormDrowned` und `WormDied` (mit Position), ohne neues Kernereignis |
| 18.4 | Waffe in der Hand aus gemalten Icons mit Zwischenspeicher, Ziehen/Wegstecken, Rückstoß, Werkzeuge in der Hand |
| 18.5 | Langeweile-Animation des aktiven Wurms nach 8 s ohne Eingabe |

**Abnahme:**
- Alle Posen erscheinen in der Galerie und im Test `test_worm_animator_draws_every_pose`
  (erweitert).
- Waffe in der Hand bei allen 54 Waffen erkennbar (Galerie-Blatt mit allen Waffen).
- `bench`: Grafik p95 steigt um höchstens 1,5 ms.

**Tests:**
- Posenwechsel und Überblenden ohne Sprünge (Wirbelsäulen-Abstand begrenzt).
- Icon-Zwischenspeicher begrenzt.
- Determinismus unverändert.

**Status: umgesetzt (2026-12-23).** Entscheidungslog:

- **18.1 `WormAnim`:**
  - Pro Wurm ein kleiner Zustand im `WormAnimator`. Er enthält die Pose, die zuletzt gezeichnete
    Wirbelsäule (für 0,1 s Überblenden), eine gedämpfte Feder für Quetschen und Dehnen, die
    Falldauer, Sterne, die Waffe in der Hand mit Ziehen und Rückstoß.
  - Die Feder staucht um die Bauchlinie, der Wurm bleibt also auf dem Boden. Absprung dehnt,
    Landung und Treffer stauchen, je nach Fallgeschwindigkeit bzw. Schaden.
  - Alles bleibt Darstellung. Ein Test vergleicht die Prüfsumme einer Partie mit und ohne
    Zeichnen.
- **18.2 Posen:**
  - Umschauen alle 4–8 s, Kopfnicken in der Kriechwelle, Staubwölkchen alle zwei Kriechwellen
    und bei harten Landungen.
  - Schreck-Gesicht (große Augen, „o“-Mund, stärkeres Zappeln) nach 0,4 s Fall.
  - Treffer: 0,06 s weiß, dazu die Stauchung. Bei Fallschaden kreisen 1,2 s lang Sterne um den
    Kopf.
  - Staub geht über eine Liste im Animator, die `WorldRenderer` jedes Bild an `Effects.dust`
    weitergibt. So kennt der Animator die Effekte nicht.
  - Abweichung: Kopfkratzen, Bewegungsspur beim Salto und Federn nach langem Fall fehlen. Sie
    wären bei 1,5× Zoom kaum zu erkennen.
- **18.3 Ertrinken und Tod:**
  - Der versinkende Wurm strampelt 2 s lang, erst heftig, dann schwächer, mit großen Augen. Dazu
    steigen Luftblasen als Ringe auf.
  - Tod: Rauchring und graue Wölkchen, dann fällt der Grabstein 26 px herab. Beides hängt an
    `WormDrowned` und `WormDied`, ohne neues Kernereignis.
  - Abweichung: Rauch statt Aufblähen mit Konfetti, damit sich der Tod klar vom Jubel
    (Konfetti) unterscheidet.
- **18.4 Waffe in der Hand:**
  - Gewehre und Werfer (elf Icons mit gemalter Neigung) zeigen das gemalte Icon in 26 px. Es wird
    um den Zielwinkel minus die gemalte Neigung gedreht und je Blickrichtung gespiegelt.
  - Zwischengespeichert wird je Waffe, 64 Winkelstufen und Seite. Der Speicher wird ab
    4096 Einträgen geleert.
  - Alles andere (Granaten, Tiere, Werkzeuge, Luftschläge) hält der Wurm aufrecht in 15 px vor
    sich.
  - Abweichung: 26 statt 30 px. Mit 30 px verdeckten nicht neigbare Icons den ganzen Wurm.
  - Die Vektorform bleibt der Ersatz für Mod-Waffen ohne Icon.
  - Ziehen und Wegstecken 0,15 s (die Waffe wächst aus dem Körper), auch bei jedem
    Waffenwechsel. Rückstoß 3 px für Waffe und Oberkörper auf `WeaponFired`, Mündungsfeuer bei
    Gewehren.
  - Abweichung: Werkzeuge zeigt der Wurm als ausgewählte Waffe in der Hand, nicht während der
    Benutzung. Seil und Bungee haben dann eigene Darstellungen.
- **18.5 Langeweile:**
  - Pose `bored`, wenn im Zug 8 s lang nichts passiert. Gezählt wird jeder Befehl, Bewegung,
    Waffenwechsel und Phasenwechsel.
  - Halb geschlossene Augen und Gähnen alle 3 s. Nach weiteren 4 s setzt der Wurm die
    Sonnenbrille auf.
- **Galerie:**
  - Matches werden jetzt in jedem Bild gezeichnet, sonst stünden die Animationen still.
  - Neues Blatt `17_waffen_in_der_hand` zeigt alle 54 Waffen in der Hand, doppelt groß.
- **Abnahme:**
  - `bench` 4 × 4 mit Grafik: Grafik p95 1,52 ms (vorher 1,50 ms, gleiche Maschine).
  - Gedränge 8 × 8: 1,99 ms.
  - Alle Posen erscheinen im erweiterten Posen-Test.

---

### Phase 19 – Explosionen und Geschosse (v2.4) · M

| # | Aufgabe |
| --- | --- |
| 19.1 | Partikel-Pool mit Obergrenzen, weiche Kreise aus dem Zwischenspeicher |
| 19.2 | Feuerball, Druckwelle, Rauch mit Wind, Funken (B.5) |
| 19.3 | Brandspuren in der Terrain-Textur (nur Darstellung, `TerrainView`) |
| 19.4 | Flugspuren je Geschossart (neues Feld `trail` in den Waffenparametern, Standard je Verhalten). Mündungsfeuer, Staub beim Abprallen |
| 19.5 | Stärkeres Wackeln und Trefferstopp nach Explosionsgröße, alles gedämpft bei „Effekte reduziert“ |

**Abnahme:**
- Galerie: Explosion klein/mittel/groß, Luftschlag-Hagel.
- `bench --scenario luftschlag --render`: p95 ≤ 16,7 ms.
- Mit „Effekte aus“ keine Partikel.

**Tests:**
- Pool-Grenzen eingehalten.
- Effekte verändern die Simulation nicht (erweiterter Test).
- Jede Geschossart hat eine gültige Spur.

**Status: umgesetzt (2026-12-23).** Entscheidungslog:

- **19.1 Pool:**
  - Höchstens 500 Partikel und 60 Rauchwolken. Läuft der Pool über, fallen die ältesten
    zuerst weg.
  - Bei „Effekte aus“ entsteht gar kein Partikel und kein Rauch, auch kein Konfetti oder
    Platscher.
  - Weiche Kreise kommen aus einem Zwischenspeicher je 2-px-Stufe und Farbe (höchstens
    512 Einträge). Pro Bild wird nur die Deckkraft gesetzt.
- **19.2 Explosion:**
  - Der Feuerball wächst 0,12 s und schrumpft 0,25 s. Er hat fünf orange Beulen, eine gelbe
    Schicht und einen weißen Kern.
  - Abweichung: Der Feuerball liegt über den fliegenden Erdbrocken, sonst sah er gesprenkelt
    aus. Schadenszahlen und Texte bleiben ganz oben.
  - Ab Radius 30 läuft eine Druckwelle von 1,0× auf 1,6× Radius. Sie startet am Rand des
    Feuerballs, damit sie nicht als Umriss mit ihm zusammenfällt.
  - 6–14 Rauchwolken treiben mit dem Wind (`Effects.update(..., wind)`), werden größer und
    blasser. Dazu Funken als kurze Striche entlang der Flugrichtung, auch am Einschlag von
    Gewehrkugeln.
  - Die alten flachen Blitzkreise und grauen Rauchpunkte sind weg.
- **19.3 Brandspuren:**
  - `TerrainView.scorch` dunkelt einen 5 px breiten Ring um den Krater in der Textur ab, innen
    um 45 %. Stahlträger bleiben unberührt.
  - Das Logikraster ändert sich nicht (Test). Die Explosion meldet die Spur über eine Liste in
    `Effects`, die `WorldRenderer` nach dem Abgleich des Terrains abarbeitet.
- **19.4 Flugspuren:**
  - `params.trail` (`smoke`, `spark`, `glitter`, `fire`, `none`), auch für Mods erlaubt. Ohne
    Angabe gilt der Standard je Verhalten: Raketen rauchen, Waffen mit Zünder oder Abprall
    ziehen keine Spur, verrückte Waffen glitzern.
  - Ausnahmen stehen in `src/render/trails.py`: Dynamit sprüht Funken, Molotow, Napalm und
    Meteore brennen, Kühlschränke, Bogen und Haftmine ziehen keine Spur.
  - Abweichung: Die Standards stehen im Renderer statt als Parameter im Katalog. So bleiben die
    Waffendaten und alles, was davon abhängt, unverändert.
  - Tiere sind Akteure, keine Geschosse, und bekommen keine Spur.
  - Staub beim Abprallen erkennt der Renderer daran, dass ein Geschoss vom Fallen ins Steigen
    wechselt. Dafür gibt es kein neues Kernereignis, sonst müsste der Rust-Kern es ebenfalls
    melden.
  - Mündungsfeuer kam schon mit 18.4.
- **19.5 Wackeln:**
  - Explosionen wackeln nach Schaden und zusätzlich nach Radius, höchstens 8 px.
  - Ab Radius 45 friert das Bild 30–80 ms ein, nur bei vollen Effekten. Bei „reduziert“ wackelt
    es weniger und friert nie ein.
  - Ein Test zeigt: Bei gleichem Tick ist die Welt mit allen drei Effektstufen gleich.
- **Galerie:** neu `13b_explosion_klein`, `13c_explosion_gross`, `13d_luftschlag`,
  `13e_rauch` (1 s nach der Explosion, mit Brandspur).
- **Abnahme:**
  - `bench --scenario luftschlag --render`: Bild p95 3,85 ms, Grafik p95 3,11 ms.
  - Standard 4 × 4: Grafik p95 1,56 ms.

---

### Phase 20 – Menüs im neuen Stil (v2.5) · L

| # | Aufgabe |
| --- | --- |
| 20.1 | „Battle einrichten“ neu nach B.6: Teamkarten, Detail-Dialog, Kartenvorschau mit Würfeln, Regel-Leiste, Start/Zurück |
| 20.2 | Teams und Team-Editor: Profilkarten, Vorschau des Wurms mit Hut und Grabstein |
| 20.3 | Schema-Editor: Reiter je Gruppe, Stepper und Schalter aus dem Baukasten, Waffentabelle |
| 20.4 | LAN-Menü und Lobbys, Fernpartien, Mods: Karten- und Listenansichten im Baukasten |
| 20.5 | Kampagne und Tutorial: Kapitelkarten mit Medaillen, Briefing-Panel |
| 20.6 | Tastenbelegung als Tabelle mit Konflikt-Hervorhebung. Karten-Editor: Rahmen und Seitenleiste im neuen Stil |

**Abnahme:**
- Kein Bildschirm nutzt mehr die alte zentrierte Liste (Prüfung über die Galerie und eine Liste
  der Szenenklassen).
- Alle Bildschirme sind komplett mit Tastatur, Maus und Gamepad bedienbar.
- Vorhandene Smoke-Tests (Menünavigation, Battle-Setup, Team-Editor, Schema-Editor) laufen,
  angepasst an die neuen Bedienelemente.

**Tests:**
- Pro Bildschirm Navigation zu jedem Bedienelement und Auslösen.
- Battle-Setup erzeugt dieselben `TeamConfig`s wie vorher (Vergleichstest).

**Status: umgesetzt (2026-12-23).** Entscheidungslog (ADR-0017, ergänzt):

- **Baukasten erweitert:**
  - Widgets mit `span` stehen nebeneinander, bis die Spalte voll ist (Karten, Knopfreihen).
  - `side=1` setzt ein Widget in eine zweite Spalte (`Form.second`).
  - Neue Widgets: `Card` (Kachel mit Farbstreifen, Zeilen und Bild), `Picture`, `Value`,
    `Swatch` (Farbwahl), `Stepper` (Tabellenzelle).
  - `UiScene.open_dialog` öffnet ein kleines Fenster über dem Bildschirm, ESC schließt es.
  - Eine laufende Texteingabe übersteht das Neuaufbauen des Bildschirms.
  - Kacheln und Zellen zeichnen ihren Fokus selbst, ohne Fadenkreuz daneben.
- **20.1 Battle einrichten:**
  - Links stehen die Teamkarten (Steuerung, Leben, Zeit, Bonus, Wurm mit Hut). Dazu die Kachel
    „+ Team“ und die Regeln (Schema, Würmer, Schema bearbeiten), unten „Zurück“ und
    „Spiel starten“.
  - Enter auf einer Karte öffnet den Dialog mit Team, Steuerung, Gesundheit, Zugzeit,
    Bonus-Superwaffe und „Team entfernen“.
  - Rechts steht die Karte: Die Vorschau ist immer zu sehen, darunter Karte, „Neu würfeln“,
    „Seed festhalten“, Karten-Code und „Code kopieren“.
  - Beim Öffnen wird ein Seed gezogen, wenn er nicht festgehalten ist. So zeigt die Vorschau
    genau die Karte, auf der gespielt wird, und jede Partie bekommt trotzdem eine neue Karte.
    Ein eingegebener Code hält den Seed fest.
  - `config()` ist unverändert, ein Vergleichstest prüft das.
  - Abweichung: höchstens 4 Teams statt 2–8, wie bisher im Setup.
  - Abweichung: Die Steuerungshilfe des Spiels steht nicht mehr in der Fußzeile; sie steht im
    Spiel (H).
- **20.2 Teams:**
  - Alle Teams als Karten mit „+ Neues Team“.
  - Der Editor hat Reiter und eine Vorschau: vier Würmer mit Hut und Namen, Fahne und Grabstein.
- **20.3 Schema-Editor:**
  - Reiter je Gruppe. Schieber, Auswahl und Schalter kommen aus den Feld-Metadaten, Listen
    (Party-Regeln) werden zu Schaltern.
  - Die Waffen stehen als Tabelle mit vier Zellen je Waffe. Links/Rechts ändert eine Zelle,
    Q/E wechselt die Spalte.
  - Lange Namen kürzen den Schieber, statt ihn zu überdecken.
- **20.4 Listen-Bildschirme:**
  - `ItemsScene` zeigt die bisherigen `MenuItem`-Listen als Baukasten-Zeilen: Name links, Wert
    rechts, Fadenkreuz, geometrischer Fokus. Das gilt für das LAN-Menü, beide Lobbys,
    Fernpartien, die Tägliche Herausforderung, das Karten-Menü, Briefing und Ergebnis.
  - Die Zeilen werden jedes Bild neu aufgebaut, damit gefundene Spiele und Mitspieler aktuell
    bleiben.
  - Mods stehen als Schalter, ihre Waffen oder Fehler darunter.
  - Abweichung: Die LAN-Spiele und Lobbys sind Zeilen, keine Karten. Die Logik und ihre Tests
    bleiben dadurch unverändert.
- **20.5 Kampagne:**
  - Jedes Kapitel ist ein Pfad aus Missionsscheiben in Medaillenfarbe, der Boss ist größer.
  - Rechts steht ein Panel mit Titel, Medaille, Briefing und den Freischaltungen.
  - Das Tutorial zeigt „offen“ oder „erledigt“ als Wert.
- **20.6 Tastenbelegung:**
  - Tabelle in vier Gruppen (Bewegen, Zielen und Waffen, Kamera, Spiel). Tasten stehen in
    Kästchen.
  - Doppelt belegte Tasten sind rot und nennen im Hinweis die andere Aktion. Die Meldung nach
    dem Belegen sagt es ebenfalls.
- **20.6 Karten-Editor:**
  - Werkzeugleiste und Statusleiste in den Farben und Schriften der Menüs, aktive Werkzeuge
    als Pille. Auch der Namensdialog ist neu gestaltet.
  - Abweichung: keine Seitenleiste, damit die Zeichenfläche die volle Breite behält.
- **Nebenbei:** Das Hauptmenü nennt jetzt den Grund, wenn der Rust-Kern nicht läuft, etwa
  „Python (Rust-Kern veraltet: uv run build-native)“. Vorher fiel das Spiel still auf Python
  zurück, auch bei einer DLL aus der Zeit vor Kernel-Version 6.
- **Abnahme:**
  - Nur noch das Hauptmenü nutzt `ListMenuScene`; es ist das Vorbild des Stils. Ein Test prüft
    das über alle Szenenklassen.
  - Ein Test geht für zehn Bildschirme (jeder Reiter) von jedem Bedienelement aus in alle vier
    Richtungen und erreicht alle. Die Maus findet jedes sichtbare Element.
  - Das Gamepad schickt Tasten und ist damit abgedeckt.

---

### Phase 21 – HUD, Pause und Spielende (v2.6) · M

| # | Aufgabe |
| --- | --- |
| 21.1 | HUD neu nach B.7: Zugzeit-Ring, Teamleisten mit Wurmpunkten, Wind mit Partikeln, Waffenfeld mit Schnellleiste, Hinweise mit H |
| 21.2 | Pausenmenü als Panel mit unscharfer Welt, Schnelloptionen, Rückfrage beim Verlassen |
| 21.3 | Ergebnisbildschirm: Siegerbanner, Ergebniskarten aus `MatchStats`, Erfolge, Revanche/Wiederholung/GIF/Menü |
| 21.4 | Revanche: gleiche Teams, gleiches Schema, gleiche Karte (bei Zufall neuer Seed) |
| 21.5 | LAN und Fernpartien: passende Knöpfe (Revanche im LAN nur durch den Gastgeber, startet eine neue Lobby mit denselben Teams) |

**Abnahme:**
- HUD bei 100/125/150 % ohne Überlappung (Galerie).
- Das Spielende zeigt korrekte Werte (Abgleich mit `MatchStats` im Test).
- Revanche startet innerhalb einer Sekunde.

**Tests:**
- HUD-Layout pro Skalierung (Rechtecke überlappen nicht).
- Werte der Ergebniskarten.
- Revanche erzeugt dieselben Teams mit neuem Seed.

**Status: umgesetzt (2026-12-23).** Entscheidungslog (ADR-0019):

- **21.0 Auflösung und Breitbild** (auf Wunsch in diese Phase gezogen, ursprünglich als 2.7
  vorgemerkt):
  - Neue Optionen „Bildformat“ (automatisch, 16:9, 16:10, 21:9, 32:9), „Fenstergröße“
    (1280×720 bis 3840×2160) und „Vollbild“ im Reiter Grafik, mit Anzeige der Spielfläche.
  - Die Leinwand ist immer 720 hoch und so breit wie das Format. Kamera, HUD, Waffenmenü,
    Menüs, Editor, Wiederholung, GIF und der Kampf im Hauptmenü passen sich an.
  - Im Spiel ändert eine neue Einstellung das Bild sofort.
- **21.1 HUD:**
  - Oben Mitte ein Ring, der mit der Zugzeit abläuft (rot ab 5 s, im Rückzug blau), daneben Team
    und Wurm. Auf schmalen Bildschirmen weicht er der Tastenhilfe aus.
  - Unten Mitte die Teams nach Gesamtleben sortiert: Fahne, Name, ein Punkt je Wurm, dessen
    Füllung die Lebenspunkte zeigt, dann die Summe.
  - Unten links das Waffenfeld mit Munitions-Plakette, darüber die Schnellleiste.
  - Unten rechts Wind als Pfeil, fünf Stärke-Striche und treibende Pünktchen. Sie hängen am
    Match-Takt und sehen deshalb in Wiederholungen gleich aus.
  - Die Tastenhilfe steht nur in den ersten beiden Zügen, danach mit H.
  - Wird es zu eng (4:3 mit 150 %), werden die Teamzeilen kompakter oder rutschen rechts über
    Wind und Schnellleiste.
  - Abweichung: Das Siegerbanner ist ein Band in Teamfarbe über die ganze Breite. Den Siegestanz
    zeigen die Würmer dahinter (aus Phase 18).
- **21.2 Pause:**
  - Panel über der unscharfen, abgedunkelten Welt. Die Welt wird beim Pausieren einmal
    weichgezeichnet.
  - Weiter, Lautstärke und Effekte (wirken sofort), Wiederholung (R), GIF (G), Partie speichern
    (F9) und „Spiel verlassen“ mit Rückfrage. ESC lehnt die Rückfrage ab, ein zweites ESC spielt
    weiter.
  - Der Karten-Code steht unter dem Panel.
- **21.3 Ergebnis:**
  - Enter nach dem Siegerbanner öffnet `ResultScene`. Je Team eine Karte: Schaden
    verteilt/erhalten, Kills, Ertrunkene, beste Waffe (meister Schaden), Eigentore.
  - Dazu „Wurm der Partie“, die längste Kette, neue Erfolge und die Knöpfe Revanche,
    Wiederholung, GIF und Menü.
  - `MatchStats` zählt dafür zusätzlich Schaden je Wurm und Waffe, Ertrunkene und
    Eigenschaden pro Team. Das bleibt Darstellung und geht nicht in die Prüfsumme ein.
  - Missionen behalten ihren eigenen Ergebnisbildschirm (Medaille).
- **21.4 Revanche:** gleiche Teams, gleiches Schema, gleiche Karte. Eine Zufallskarte bekommt
  einen neuen Seed. Im Test startet die Revanche in deutlich unter einer Sekunde. Die Tägliche
  Herausforderung hat keine Revanche.
- **21.5 LAN und Fernpartien:**
  - Im LAN bietet nur der Gastgeber die Revanche an: Sie öffnet eine neue Lobby mit denselben
    Teams und Regeln und neuem Seed. Mitspieler sehen „Eine Revanche startet der Gastgeber“.
  - Wiederholung und GIF gibt es im LAN nicht. Fernpartien zeigen die Ergebniskarten ohne
    Revanche; eine neue Partie startet man im Fernpartien-Menü.
- **Nebenbei (Build):**
  - `uv run build-native` lud vor dem Bauen über `src.core.native` die alte DLL, und Windows
    sperrte sie („Zugriff verweigert“). Das Build-Skript lädt den Kern nicht mehr.
  - `load()` gibt eine veraltete DLL nach dem Versionscheck wieder frei.
- **Abnahme:**
  - Ein HUD-Layout-Test läuft über vier Breiten und drei Skalierungen.
  - Die Ergebniswerte werden gegen `MatchStats` geprüft, die Revanche auf dieselben Teams und
    einen neuen Seed.
  - `bench` 4 × 4: Grafik p95 1,52 ms; Luftschlag: Bild p95 3,90 ms.

---

### C.2 Zusammenfassung der Reihenfolge

| Version | Phase | Spürbarer Nutzen |
| --- | --- | --- |
| 2.1 | Grundlagen | Würmer groß genug, ein Stil, weiche Übergänge |
| 2.2 | Waffensteuerung | Zielen mit der Maus, klares Fadenkreuz, schnelles Waffenmenü |
| 2.3 | Würmer | Lebendige Würmer mit sichtbarer Waffe |
| 2.4 | Effekte | Explosionen mit Wucht |
| 2.5 | Menüs | Alle Bildschirme einheitlich, Battle-Setup auf einen Blick |
| 2.6 | HUD, Spielende und Breitbild | Lesbares HUD, Ergebnisbildschirm mit Revanche, Bildformat bis 32:9 |

### C.3 Entscheidungen zu den offenen Fragen (2026-12-22)

Alle Fragen sind entschieden, jeweils wie vorgeschlagen:

1. **Mausrad im Spiel:** wechselt durch die Schnellleiste, Strg+Mausrad zoomt. Beim Brückenteil
   dreht das Rad weiter das Teil.
2. **Standard-Zoom:** 1,5×, in den Optionen auf 1,0/1,25/2,0 einstellbar.
3. **Waffenmenü:** Waffen ohne Munition sind ausgeblendet, Tab zeigt alle.
4. **Mauszielen:** standardmäßig an, die Tastatur funktioniert parallel.
5. **Laden mit der Maus:** linke Maustaste halten, Loslassen schießt. Die Leertaste geht weiter.
6. **Hintergrund der Untermenüs:** abgedunkelte, unscharfe Momentaufnahme der Zuschauerpartie.

---

## Teil D – Später

| Thema | Erster Schritt | Warum später |
| --- | --- | --- |
| **Parallaxe-Hintergründe je Thema** | Drei Ebenen (Berge, Hügel, Wolken) mit eigener Verschiebung bei Kamerabewegung | Erst sinnvoll mit Zoom und neuem Look, eigener Aufwand je Thema |
| **Kamerafahrten** | Weiche Fahrt zum nächsten Wurm bei Zugbeginn, Verfolgen langer Flüge mit Vorausschau | Nach den Effekten, damit die Fahrten die neuen Momente zeigen |
| **Animierte Wetterdarstellung** | Regen, Schnee, Blitz als Ebene über der Welt, passend zu Phase-4-Wetter | Leistungsbudget erst nach Phase 19 bekannt |
| **Ton-Überarbeitung** | Mehr Synth-Varianten je Waffe, Musik im Menü | Eigener Plan |
| **Online-Relais** | aus Plan 2, Teil D | unverändert |
