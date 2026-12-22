# Y (Dämpferturm) mit Taschen für die Abstandssensoren

Ersetzt `v2.2.0/tower.stl` vorne und hinten. Auf der Rückseite sitzen zwei VL53L1X (19 × 19 × 3,2 mm) hinter 9,5-mm-Fenstern, je 14° zur Mitte gedreht. Die alten Schraublöcher bleiben erhalten.

| Datei | Anzahl pro Auto | Maße |
|---|---:|---|
| `y_mit_sensortaschen` | 2 | 81 × 48 × 18 mm |
| `sensordeckel_rechts` | 2 | 24 × 23 × 6,4 mm |
| `sensordeckel_links` | 2 | 24 × 23 × 6,4 mm |

- STL: liegt druckfertig auf der Druckfläche. STEP: liegt im Montagerahmen, vordere Einbaulage.
- `y_sensor_druckset.3mf`: alle sechs Teile für ein Auto.
- `y_sensor.sc`: SolidCraft-Datei. Neu erzeugen, in diesem Ordner: `python3 generate.py && solidcraft-cli run script.json --save y_sensor.sc`.
- Pro Deckel zwei Blechschrauben 2,5 mm. In den Taschen vermutlich Stützmaterial nötig.
- Noch nicht gedruckt. Lage von Linse und Stecker auf der Sensorplatine vor dem Satzdruck an einem Teil prüfen.
