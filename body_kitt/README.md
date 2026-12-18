# KITT-Karosserie für den Robak 2

Redesign der Serien-Karosserie (`model_files/v2.2.0/bodyonepiece.stl`) zur KITT-Form.

![Ansichten v1](docs/kitt_v1_ansichten.png)

## Prinzip

Die Innenseite der Serien-Karosserie bleibt Millimeter für Millimeter erhalten: alle Freiräume
für Chassis, Federung und Akku sowie die Auflageflächen passen wie beim Original. Die KITT-Form
wird nur außen aufgesetzt: Wo die KITT-Kontur über der Serien-Oberfläche liegt, wird Material
ergänzt (Höhenfeld, 0,5-mm-Raster). Dickere Bereiche druckt der Slicer mit Füllung.

Dazu kommen:

| Teil | Wo | Maße |
|---|---|---|
| Nasenkappe | vor der Serien-Nase (y −4 bis 12), unten offen | 62–80 mm breit, z 97–112 |
| Scannerschlitz | Front der Nasenkappe, WS2812 innen dahinter | 58 x 5 mm |
| Kamerafenster | Fuß der Frontscheibe, Blick nach vorn, 8° nach unten | Ø 10 mm |
| Lautsprechergitter | Heckscheibe, Lautsprecher innen darunter | Lochfeld Ø 40 mm, Löcher Ø 3 mm |
| Linien | T-Tops, Heckklappe, Seitenscheiben, Windlauf | 1,4 mm breit, 0,8 mm tief |

Die Abstandssensoren (VL53L1X) sitzen auf einem Halter am Chassis, nicht in der Karosserie.

## Bauen

```sh
pip install numpy scipy trimesh manifold3d rtree
python3 body_kitt/build_kitt_body.py      # schreibt body_kitt/out/kitt_body.stl und .3mf
```

Alle Formmaße stehen oben im Skript (`CENTER`, `WINDSHIELD`, `ROOF`, `NOSE`, `SCANNER`, `CAMERA`, `SPEAKER`).

## Druck

- Bauraum 146 x 274 x 113 mm: passt am Stück auf den H2D, nicht auf den A1 mini.
- Aufrecht wie die Serien-Karosserie, Stützen innen; 3 Wände, 10–15 % Gyroid.
- Materialvolumen 367 cm³ (Serie 154 cm³); mit Füllung grob 250–300 g in PLA (geschätzt).

## Offen

- Freigang der Nasenkappe nach vorn (y −4) gegen Stoßfänger und Dämpferbrücke am echten Auto prüfen.
- Kamera- und Lautsprecherhalter innen, sobald DFR1154 und Visaton SC 5.9 da sind.
