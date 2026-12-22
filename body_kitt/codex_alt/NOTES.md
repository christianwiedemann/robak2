# KITT Alt – kurzer Fastback für Robak 2

Eigenständiger Entwurf aus nativen SolidCraft-Skizzen, Extrusionen, Verrundung und Schale; keine bearbeitete Kopie von `kitt_v3_claude.stl`. Lange Keilhaube, angedeutete Klappscheinwerfer, klar abgesetzte Windschutzscheibe, T-Top-Dach und breite Heckscheibe ergeben die KITT-Anmutung. Das Heck läuft unmittelbar zum vorhandenen Clip aus; kein zusätzlicher Spoiler oder Überhang hinter dem hinteren Dämpferdom.

Gegenüber v3 ist das Heck **40,1 mm kürzer**. Das Dach liegt bewusst **10,95 mm höher als v3**, aber nur **3,09 mm über der Serienkarosserie**: Die erkennbare Kabine und der Elektronikraum bleiben erhalten. Die Breite bleibt praktisch gleich. Die Reduktion betrifft vor allem Hecklänge und Form, nicht alle Außenmaße.

| Fertiges Teil | Wert |
|---|---:|
| Breite × Länge × Höhe | **148 × 290,9 × 104 mm** |
| Grenzen im Serienrahmen | x ±74; y −21 … 269,9; z 41 … 145 mm |
| Materialvolumen | **162.383,02 mm³ = 162,38 cm³** |
| Normale Wand / vertiefte Dekorflächen | **2,20 / 2,04 mm** |
| Steckbereiche, bewusst dünner | vorn 1,28 mm vertikal; hinten am Ende 1,43 mm vertikal |

Die Fenster sind geschlossene, 0,16 mm vertiefte Flächen. Farben in SC/GLB und Bildern sind eine Lackier-/Folienidee, keine separaten Scheiben oder Druckteile.

## Prüfung

- **Ein geschlossenes Solid**, vollständig fixierte Skizzen, fehlerfreie Feature-Historie. STL auf geschlossene Kanten und genau eine zusammenhängende Komponente geprüft; STEP erneut eingelesen.
- Dämpfer-Freiräume aus dem Brief und LED-Sichtkanal nach vorn: **keine Überschneidung**. Frontöffnung x ±52,5 bis y 7,1; hinten endet die Karosserie 1,1 mm vor dem vorgegebenen Freiraum.
- Tatsächliche Referenz-STLs ohne Reduktion in facettierte Solids umgewandelt; Groove und Clip um **(−4,5; 0; +63,1)** verschoben. Boolesche Kontaktvolumina:

| Schnitt mit Befestigung | Serie | KITT Alt |
|---|---:|---:|
| Frontnut | 15,798 mm³ | **15,657 mm³** |
| Heckclip | 17,978 mm³ | **17,691 mm³** |

Diese kleinen Überschneidungen entsprechen dem Serienkontakt; sie wurden nicht als kollisionsfreier Spalt ausgegeben. Die Frontzunge folgt z außen = 106,32 bei y 7,5 und Steigung 0,163. Der hintere 16-mm-Steckbereich folgt der vorgegebenen Serienlinie.

Innenraum: Querschnittsvergleich y 30–240, bis zur vorhandenen Serien-Innenhöhe, höchstens z 120. Dachprüfung im 1-mm-Raster, seitliche Prüfung im 2×3-mm-Raster; Ergebnisse und Grenzen der Stichprobe stehen in [validation.json](validation.json). Keine Simulation der einzelnen Elektronikbauteile. Wandprüfung kombiniert die exakte Schalenkonstruktion mit Normalstrahl-Stichproben; Steckzungen und freie Schnittkanten sind gesonderte Ausnahmen. Parameter `skin` wurde mit 2,16 und 2,20 mm einschließlich Rückkehr geprüft.

## Druck und Dateien

SC, STEP und STL behalten den **Serienrahmen in mm**. Für den Montage-/Assembly-Rahmen: **(+4,5; 0; −63,1)**. GLB verwendet standardgemäß Meter und Y nach oben.

`kitt_alt_print.3mf` ist zusätzlich auf die untere Schwellerfläche gelegt, z min = 0. Das Teil passt einteilig in die vorgegebenen 350×320×325 mm; selbst 10 mm umlaufender Brim ergibt nur 168×310,9 mm. Dach und Haube benötigen in dieser Lage innere Stützen; die Unterseite bleibt zur Entnahme offen. Die 3MF enthält Geometrie, kein getestetes H2D-Slicerprofil oder G-Code. Vereinzelte 3MF-Triangulationshinweise betreffen spitze Dreiecke an vorhandenen Konturecken, nicht offene Körper.

Die drei `iso_front_left`, `side` und `rear_3q` PNGs zeigen ausschließlich das exportierte Teil. **`context_concept` ist eine zusätzliche Einbauillustration:** Reifen, Dämpferdom-Querträger und LED sind schematische Platzhalter und gehören nicht zu den CAD-/Druckexporten.

Offen bleiben die reale Steckprobe mit Drucktoleranzen, Federweg/Lenkeinschlag sowie genaue Kameraposition, Objektivöffnung und Sichtfeld. Für Kamera, Lautsprecher und Akku wurden ohne exakte Einbaupositionen keine neuen Halter oder Durchbrüche erfunden.

Reproduktion aus diesem Ordner mit vorhandenem `solidcraft-cli`, Python 3 und NumPy: `bash out/build.sh` vom Projektwurzelverzeichnis. `generate.py` erzeugt `script.json`; `verify.py` prüft die finalen Dateien; `render_views.py` erzeugt Ansichten und Druck-3MF. Alle Arbeitsdateien bleiben unter `kitt-alt/work`; der laufende MCP/Server wird nicht angesprochen.

## Hood dome for the Codex nose (2026-12-22)
`add_dome.py dome.json` -> `add_dome.json`, run on cw on top of the openings model.
Raised dome y 7..80 lofted from the six sections in dome.json (y 7: |x| 0/22/34/39/58, z 130.5/130.5/133.2/129.6/106.24),
hollow underneath (2.2 mm wall, hood open), bodygroove tongue kept and hung from the dome by two 2 mm webs (x 14..16 both sides),
plug joint into the nose: three 2 mm tongues (centre |x|<=13.5 z 125.5..127.5, flanks 14 mm wide 2.6..4.6 mm under the flank skin), y -3.5..7 with 3 mm slimmer tip, feet y 7..14 sunk into the skin; identical to zunge_*.step of the nose (0.4 mm play in its pockets). Checked: watertight, 161 cm3, groove 16.7 / clip 17.7 mm3,
no overlap with schnauze_schwarz/grill_gold (min gap 0.4 mm, tongue play), nose bolts x +-22.5 z 116 (r 5) free from y 4 to 24 (incl. 12 mm slide-back).
