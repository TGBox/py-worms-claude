# ADR-0010: Plattformunabhängige Mathematik in der Simulation

- **Status:** Angenommen · **Datum:** 2026-12-09 · **Phase:** 3b

## Kontext

Gespeicherte Partien (F9), Replays und Partien per Datei (Phase 5b) setzen voraus, dass dieselben
Eingaben auf jedem Rechner zum selben Ergebnis führen. Python-Gleitkommaarithmetik (+, −, ×, ÷,
`sqrt`) ist nach IEEE 754 überall gleich. `math.sin`, `math.cos`, `math.atan2` und `math.hypot`
stammen dagegen aus der C-Bibliothek des Systems und dürfen im letzten Bit abweichen. Schon ein Bit
kann über `int()`-Abschneiden eine andere Pixelkollision auslösen.

## Optionen

1. **Abwarten und messen:** CI auf Windows und Linux vergleichen, erst bei Abweichung handeln.
2. **Eigene Funktionen sofort:** `src/core/dmath.py` mit Reihenentwicklungen nur aus +, −, ×, ÷
   und `sqrt`.
3. **Festkomma-Arithmetik** für die ganze Simulation: sicher, aber ein kompletter Umbau.

## Entscheidung

Option 2 *plus* der Messtest aus Option 1 (`tests/test_crossplatform.py` mit festem Sollwert). Die
Funktionen sind auf etwa 1e-15 genau und werden in allen Simulationspfaden verwendet (Würmer,
Geschosse, Waffen, Kartengenerator, Kreis-Stützpunkte für den Rust-Kernel). Die KI-Bewertung darf
weiter `math` nutzen, weil ihre Entscheidungen als Befehle im Eingabeprotokoll landen und beim
Nachspielen nicht neu berechnet werden.

## Konsequenzen

- Neuer Simulationscode muss `dmath` statt `math` für Winkelfunktionen und `hypot` verwenden.
- Der Rust-Kernel braucht keine Winkelfunktionen (nur `sqrt`), deshalb gibt es dort nichts zu tun.
- `random.Random` (Mersenne Twister, `uniform`, `choice`, `shuffle`) ist plattformunabhängig.
  `gauss` nutzt `math.log/cos` und wird nur in der KI verwendet (siehe oben).
