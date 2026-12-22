# Träger für Kamera und Lautsprecher

Sitzt auf dem Topdeck und trägt DFR1154 (Kamera, Mikrofon) und Visaton SC 5.9 ND. Die Karosserie bleibt dadurch ohne Bauteile und Kabel.

- Befestigung: die vier vorhandenen Topdeck-Schrauben, 4 mm länger als bisher.
- Lautsprecher: vier Blechschrauben 2,5 mm. Kamera: Platine von vorne in die Schienen schieben.
- `traeger_druck.stl` / `traeger_print.3mf`: druckfertig, Oberseite nach unten. Der Fuß braucht Stützmaterial.
- Neu erzeugen: `python3 generate.py && solidcraft-cli run script.json --save traeger.sc`.
- Noch nicht gedruckt. Lochbild des Lautsprechers und Platinendicke der Kamera vorher am echten Teil prüfen.
