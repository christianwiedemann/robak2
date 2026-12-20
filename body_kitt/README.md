# KITT-Karosserie für den Robak 2 (SolidCraft)

## Aktueller Entwurf: `codex_alt/` (gewählt am 20.12.2026)

Kantiges Fastback mit Keilhaube, T-Top-Dach und Heck direkt am Clip, entworfen von Codex
(gpt-6-astra) mit `solidcraft-cli` auf dem Server. 291 × 148 × 104 mm, 162 cm³, Wand 2,2 mm.
Endet vorn an der LED-Leiste auf dem Dämpferturm, greift in Nut und Clip der Serie.
Druckdatei: `codex_alt/out/kitt_alt_print.3mf`, Details in `codex_alt/NOTES.md`.

![Codex-Entwurf](codex_alt/docs/kitt_alt_iso_front_left.png)

Die älteren Stände (v2 in `out/`, v3 in `out_v3/`) bleiben zum Vergleich.

---


Neu aufgebaut in SolidCraft, berechnet auf dem Server über den SolidCraft-MCP.

![Ansichten](docs/kitt_solidcraft_v2.png)

## Aufbau

Das Skript `solidcraft/gen_kitt_script.py` schreibt die SolidCraft-Befehle in sechs Stufen
(`stage1_…json` bis `stage6_…json`, zusammen `kitt_body.json`):

1. **Außenquerschnitte**: 14 KITT-Querschnitte quer zum Auto (gerade Seiten, Schulterkante, gewölbtes Dach)
2. **Innenquerschnitte**: Außenkontur der Original-Karosse (`model_files/v2.2.0/bodyonepiece.stl`) plus 0,4 mm Luft, dazu die um die Wand verkleinerte KITT-Kontur
3. **Haut**: Loft durch die Außenquerschnitte
4. **Innenraum**: beide Innen-Lofts ausgeschnitten, Wand 2,2 mm, Boden offen
5. **Radausschnitte** vorn und hinten wie beim Original
6. **Öffnungen**: Scannerschlitz 56 x 5 mm in der Nase, Kamerafenster Ø 10 mm am Fuß der Frontscheibe, Lautsprechergitter (55 Löcher Ø 3 mm) in der Heckscheibe

Koordinaten wie die Original-Karosse: x quer, y längs (vorn y = 6), z hoch (Unterkante z = 41).

## Bauen auf dem Server

```sh
python3 gen_kitt_script.py                     # schreibt stage*.json und kitt_body.json
solidcraft-cli run kitt_body.json --out kitt_body.step --out kitt_body.3mf --save kitt_body.sc
```

oder Stufe für Stufe über den MCP (`batch {"path": ".../stage1_outer_sections.json"}` usw.).

## Prüfung

- Wasserdicht, 152 x 265 x 113 mm, 181 cm³ Material.
- Gegen die Original-STL geschnitten: Überlappung nur an den Stirnwänden vorn (y 7–8,6) und hinten (y 268–270), wo das Original selbst Material hat. Im Innenraum ist alles frei.

## Offen

- Fensterlinien und T-Tops als Gravur
- Innenhalter für Kamera (DFR1154), Lautsprecher (Visaton SC 5.9) und WS2812-Streifen
- Befestigung: die Original-Karosse hat keine Löcher; Clips wie beim Original prüfen
