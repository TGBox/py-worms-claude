<!-- Erzeugt mit: uv run tournament --lab --games-per-weapon 12 --workers 2 (Seed 1), 2026-12-21 -->
<!-- Erzeugt mit: uv run tournament --lab --games-per-weapon 12 --workers 2 (Seed 1), 2026-12-21 -->
# Waffenlabor

52 Waffen × 12 Partien · Stufe experte · 2 Teams × 3 Würmer · 16 Züge je Partie · Physik Rust · 364 s

Pool je Partie: geprüfte Waffe + Bazooka + Granate, Munition unbegrenzt, keine Kisten.
Die KI muss die geprüfte Waffe nehmen, sobald sie dafür einen Plan findet.
Selten nutzbare Waffen bekommen bis zu doppelt so viele Zusatzpartien.
Abdeckung wird nur für normale Waffen bewertet (nicht für Werkzeuge, Nahkampf,
gelegte und Spezialwaffen), Werkzeuge über den Gewinn des Schusses danach.
Spaßwaffen (Gummiente, Konfetti), Spezial- und Reservewaffen fehlen im Schadenskorridor.

## Korridore (Plan 2, B.3)

| Prüfung | Wert | Korridor | |
| --- | --- | --- | --- |
| Waffen mit < 30 Einsätzen (ohne Werkzeuge) | 0 | 0 | ✅ |
| Normale Waffen mit < 40 % Abdeckung | 0 | 0 | ✅ |
| Waffen außerhalb 0,6–1,5 × Median (begrenzte 0,6–3,0) | 1 | 0 | ❌ |
| Werkzeuge ohne Positionsgewinn | 0 | 0 | ✅ |

## Waffen

| Waffe | Einsätze | Abdeckung | Schaden/Einsatz | × Median | Eigen-Anteil | Kills | Gewinn |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Gasgranate | 178 | 93% | 28.8 | 0.91 | 1% | 33 | – |
| Bogen | 178 | 95% | 29.7 | 0.93 | 1% | 30 | – |
| Gummiente | 177 | 92% | 4.7 | 0.15 | 24% | 2 | – |
| Klavier | 168 | 93% | 26.6 | 0.84 | 1% | 39 | – |
| Granate | 163 | 88% | 25.3 | 0.79 | 1% | 24 | – |
| Bazooka | 156 | 95% | 40.2 | 1.27 | 1% | 37 | – |
| Kühlschrank-Regen | 155 | 92% | 37.1 | 1.17 | 3% | 41 | – |
| Splittergranate | 146 | 83% | 24.7 | 0.78 | 0% | 28 | – |
| Diskokugel | 143 | 87% | 34.5 | 1.09 | 12% | 41 | – |
| Schrotflinte ⚠ Schaden | 138 | 79% | 18.7 | 0.59 | 3% | 17 | – |
| Molotow | 136 | 90% | 41.2 | 1.30 | 0% | 44 | – |
| Haftmine | 135 | 87% | 0.0 | 0.00 | 0% | 0 | – |
| Luftschlag | 134 | 79% | 37.8 | 1.19 | 2% | 31 | – |
| Konfetti-Bombe | 133 | 85% | 4.8 | 0.15 | 2% | 28 | – |
| Lenkrakete | 122 | 70% | 37.0 | 1.16 | 0% | 27 | – |
| Mörser | 118 | 74% | 46.1 | 1.45 | 0% | 32 | – |
| Schwarzes Loch | 112 | 83% | 37.5 | 1.18 | 16% | 21 | – |
| Präzisionsgewehr | 112 | 65% | 42.1 | 1.32 | 4% | 25 | – |
| Uzi | 111 | 61% | 33.0 | 1.04 | 1% | 15 | – |
| Bienenschwarm | 107 | 57% | 27.8 | 0.87 | 0% | 16 | – |
| Napalmschlag | 104 | 80% | 62.6 | 1.97 | 1% | 45 | – |
| Fruchtbombe | 103 | 79% | 116.0 | 3.65 | 2% | 41 | – |
| Magnet | 82 | 45% | 0.0 | 0.00 | 0% | 0 | – |
| Minigun | 79 | 46% | 26.3 | 0.83 | 6% | 7 | – |
| Raketen-Schaf | 76 | 47% | 30.7 | 0.97 | 18% | 10 | – |
| Ballonbombe | 71 | 40% | 20.6 | 0.65 | 7% | 7 | – |
| Verwandlungsstab | 71 | 37% | 0.0 | 0.00 | 0% | 0 | – |
| Maulwurfbombe | 66 | 12% | 24.7 | 0.78 | 21% | 9 | – |
| Feuerfaust | 64 | 12% | 27.2 | 0.86 | 0% | 9 | – |
| Hüpf-Häschen | 62 | 34% | 31.8 | 1.00 | 2% | 11 | – |
| Sprengschaf | 56 | 34% | 38.2 | 1.20 | 0% | 16 | – |
| Baseballschläger | 54 | 10% | 25.0 | 0.79 | 0% | 17 | – |
| Mine | 54 | 10% | 25.9 | 0.81 | 0% | 8 | – |
| Tauschgranate | 46 | 26% | 0.0 | 0.00 | 0% | 0 | – |
| Wanderkuchen | 42 | 25% | 59.6 | 1.88 | 3% | 13 | – |
| Kamikaze | 40 | 8% | 46.8 | 1.47 | 1% | 9 | – |
| Dynamit | 32 | 18% | 38.7 | 1.22 | 6% | 5 | – |
| Gravitationsumkehr | 32 | 32% | 0.0 | 0.00 | 0% | 0 | – |
| Doppelschaden | 96 | 78% | 0.0 | – | 0% | 0 | +76.0 |
| Wurm wählen | 22 | 13% | 0.0 | – | 0% | 0 | +19.7 |
| Wenig Schwerkraft | 14 | 8% | 0.0 | – | 0% | 0 | +5.5 |
| Jetpack | 12 | 6% | 0.0 | – | 0% | 0 | +12.2 |
| Schnell laufen | 8 | 4% | 0.0 | – | 0% | 0 | +4.4 |
| Teleporter | 6 | 3% | 0.0 | – | 0% | 0 | +34.8 |
| Brückenteil | 5 | 3% | 0.0 | – | 0% | 0 | +6.0 |
| Lötlampe | 3 | 2% | 0.0 | – | 0% | 0 | +6.0 |
| Bohrer | 3 | 2% | 0.0 | – | 0% | 0 | +6.0 |
| Fallschirm | 3 | 2% | 0.0 | – | 0% | 0 | +2.0 |
| Enterseil | 2 | 1% | 0.0 | – | 0% | 0 | +40.5 |
| Lasersicht | 2 | 1% | 0.0 | – | 0% | 0 | +6.5 |
| Bungee | 0 | 0% | 0.0 | – | 0% | 0 | – |
| Presslufthammer | 0 | 0% | 0.0 | – | 0% | 0 | – |
