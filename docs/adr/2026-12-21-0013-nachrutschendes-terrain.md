# ADR-0013: Nachrutschendes Terrain

- **Status:** Angenommen · **Datum:** 2026-12-21 · **Phase:** 13 (Plan 2)

## Kontext

Bis v1.2 bleibt jedes Stück Erde in der Luft hängen, auch wenn eine Explosion seine letzte
Verbindung zum Boden trennt. Das Spiel soll im Schema einstellbar loses Terrain fallen lassen.
Dabei muss die Simulation deterministisch und im Rust-Kernel bitgleich zur Python-Referenz
bleiben (ADR-0008).

## Optionen

1. **Pixel-Sand:** Jeder Pixel fällt einzeln. Das ist teuer und verändert das Spielgefühl stark.
2. **Starre Stücke:** Zusammenhängende lose Bereiche werden ausgeschnitten, fallen als Ganzes
   senkrecht und werden beim Aufsetzen zurückgestempelt.
3. **Starre Stücke mit Drehung und Abrollen:** realistischer, aber nur mit einer Physik für
   beliebige Formen, die sich im Kernel nur schwer bitgleich halten lässt.

## Entscheidung

Option 2.

- **Suche:** `Terrain.find_loose` füllt von Saatpunkten auf einem Ring um jeden Krater aus
  (Tiefensuche, 4er-Nachbarschaft). Verankert ist ein Bereich, wenn er den linken, rechten oder
  unteren Rand berührt, hartes Material, einen früher verankerten Bereich oder die Pixelgrenze
  (`klein` 2 500, `voll` 20 000). Ob ein Bereich lose ist, hängt nicht von der Besuchsreihenfolge
  ab. Die Tiefensuche findet den Boden nur schneller. Im Kernel heißt die Funktion
  `wk_find_loose`, die `KERNEL_VERSION` steigt auf 6.
- **Fallen:** `Chunk` ist ein Python-Körper wie die Fässer. Er fällt nur senkrecht, die
  Kollision prüft die unterste Zelle jeder Spalte, beim Aufsetzen wird er zurückgestempelt.
  Getroffene Würmer bekommen Schaden nach Geschwindigkeit und werden zur Seite geschoben. Im
  Wasser verschwindet das Stück.
- **Darstellung:** Das Stück wird als eigenes Bild aus der Terrain-Textur geschnitten. Beim
  Aufsetzen kopiert die Ansicht seine Texel an die neue Stelle (`Terrain.moved`), damit es so
  aussieht wie vorher.
- Krater der Kartenerzeugung werden beim Erstellen der Welt verworfen: Schwebende Plattformen
  und Höhlen sind gewollt. Erst eine Explosion im Spiel kann sie lösen.

## Konsequenzen

- Im Standard ist der Erdrutsch aus. Es gibt das neue Schema „Erdrutsch“ und die Party-Regel
  „Bröselboden“ (eine Runde `voll`).
- Die KI simuliert das Nachrutschen nicht. Nur die Stufe experte kennt Kraterpunkte, die den
  Boden unter einem Gegner lösen (`collapse_spots`, Bonus 25).
- Stücke sind keine Trefferziele für Geschosse und kollidieren nicht mit Fässern.
- Würmer und Objekte auf einem Stück fahren nicht mit, sie verlieren den Boden und fallen
  normal.
