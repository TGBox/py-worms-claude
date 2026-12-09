# ADR-0009: Harte Terrain-Ebene und Kartenobjekte

- **Status:** Angenommen · **Datum:** 2026-12-09 · **Phase:** 2 und 3

## Kontext

Das Brückenteil braucht Material, das Explosionen übersteht. Minen, Fässer und Kisten sind Körper,
die fallen, getroffen werden und sich gegenseitig auslösen. Beides berührt den Rust-Kernel
(ADR-0008), der bitgleich zur Python-Referenz bleiben muss.

## Optionen

1. **Zweites Raster für hartes Material:** Jede Abfrage müsste zwei Raster prüfen. Das kostet Zeit
   und braucht eine neue Kernel-Schnittstelle.
2. **Dritter Zellwert im bestehenden Raster (2 = hart):** Abfragen prüfen „ungleich 0“ statt
   „gleich 1“. Krater und Füllen überspringen den Wert 2.
3. **Objekte im Kernel:** wäre schnell, verdoppelt aber die Logik (Zünder, Blindgänger, Inhalte).

## Entscheidung

Option 2 für das Terrain (`KERNEL_VERSION = 5`) und Objekte in Python. Objekte werden dem Kernel
nur als zusätzliche Trefferziele für Geschosse übergeben, hinter den Würmern in derselben Liste.

## Konsequenzen

- Alte Kernel-Builds werden abgelehnt, bis `uv run build-native` erneut läuft. Bis dahin läuft das
  Spiel in Python.
- `Terrain.added` meldet neues Material an die Darstellung (Stahlfarbe). Krater neben Brückenteilen
  malen deren Pixel neu.
- Ein Karteneditor (Phase 8) kann hartes Material direkt malen.
- Wenn Phase 7 sehr viele Objekte bringt (Schafe, Schwärme), wird ein Objekt-Batch im Kernel wieder
  interessant.
