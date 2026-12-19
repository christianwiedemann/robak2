# SolidCraft als HTTP-Builddienst auf Debian

Ein kleiner Node.js-Dienst (nur Bordmittel, keine npm-Pakete) nimmt ein SolidCraft-Befehlsskript per HTTP an,
baut es auf dem Server mit `solidcraft-cli` ohne Oberfläche und streamt die Datei zurück.
Dazu gibt es eine Ansichtsseite mit 3D-Vorschau in Rust/WebAssembly: Der Server rechnet das Modell,
der Browser zeichnet nur das fertige Netz.

Getestet am 18.12.2026 mit `solidcraft-cli 0.67.1` (linux-x86_64, headless, CPU-Rendering, keine GPU nötig).

## Was die CLI exportiert (getestet)

| Format | Endung | Ergebnis |
|---|---|---|
| STEP (AP242) | `step`, `stp` | geht |
| IGES | `iges`, `igs` | geht |
| STL | `stl` | geht (Feinheit über `quality` oder `chord`) |
| 3MF | `3mf` | geht |
| OBJ | `obj` | geht |
| glTF binär | `glb` | geht |
| OpenUSD | `usda`, `usdz` | geht |
| SolidCraft-Design | `sc` | geht |
| glTF (Text), BREP, DXF, PLY | | nicht über `--out` |

Dazu PNG-Vorschaubilder (`snapshot`) und ein Messbericht (Volumen, Masse, Bounding Box, Flächen).
Ein Würfel mit Verrundung braucht etwa 0,05 s für STEP und 0,6 s für ein feines STL.

## Voraussetzungen

- Debian 12 (bookworm) oder neuer, x86_64 oder arm64. Die CLI braucht glibc 2.35, Debian 11 ist zu alt.
- Node.js 20 oder neuer. `install.sh` installiert das Debian-Paket `nodejs`, weil der Dienst als eigener Systemnutzer läuft und ein Node im Home-Ordner nicht sieht.

## Installation

Den Ordner auf den Server kopieren und dort:

```sh
sudo ./install.sh            # installiert solidcraft-cli 0.67.1
sudo ./install.sh 0.68.0     # oder eine bestimmte Version
```

Das Skript

1. lädt das Headless-Paket `solidcraft-cli-<version>-linux-<arch>.tar.gz` von den GitHub-Releases nach `/opt/solidcraft/`,
2. legt den Systemnutzer `solidcraft` an,
3. installiert `nodejs` und kopiert Dienst, Ansichtsseite und Viewer nach `/opt/solidcraft-server/`,
4. schreibt `/etc/solidcraft-server.env` mit einem zufälligen Token (wird einmal angezeigt),
5. startet den systemd-Dienst `solidcraft-server` auf `127.0.0.1:8088`.

Logs: `journalctl -u solidcraft-server -f`. Update: `sudo ./install.sh <neue-version>`.

## Ansichtsseite

`http://127.0.0.1:8088/` im Browser öffnen, Token eintragen, Skript einfügen (oder als Datei laden) und **Bauen** drücken.
Der Server baut ein GLB, die Seite zeigt es in 3D (drehen mit der Maus, zoomen mit dem Mausrad) samt Maßen, Volumen und Masse.
Darunter gibt es Downloads für STEP, STL, 3MF und ein PNG. Parameter lassen sich je Zeile als `NAME=AUSDRUCK` überschreiben.

Die 3D-Ansicht ist in Rust geschrieben (`viewer-rs/`, mit [three-d](https://github.com/asny/three-d)) und nach WebAssembly
kompiliert. Sie rechnet keine CAD-Geometrie, sie lädt nur das Dreiecksnetz und zeichnet es per WebGL2 mit CAD-artigen Kanten.
Die fertigen Dateien liegen in `vendor/`, ein Rust-Compiler ist auf dem Server nicht nötig. Neu bauen nur nach Änderungen: `viewer-rs/build.sh`.

Vom Mac aus, solange der Dienst nur lokal lauscht, per SSH-Tunnel:

```sh
ssh -L 8088:127.0.0.1:8088 cw
# dann im Browser: http://localhost:8088/
```

## Benutzung per HTTP

```sh
TOKEN=...   # aus /etc/solidcraft-server.env
URL=http://127.0.0.1:8088

# STEP bauen
curl -H "Authorization: Bearer $TOKEN" --data-binary @beispiel-box.json \
     "$URL/build?format=step&name=kitt-nase" -o kitt-nase.step

# Mehrere Formate auf einmal -> ZIP
curl -H "Authorization: Bearer $TOKEN" --data-binary @beispiel-box.json \
     "$URL/build?format=step&format=stl&format=3mf&quality=fine" -o teile.zip

# Parameter überschreiben (Skript muss sie mit parameters.add anlegen)
curl -H "Authorization: Bearer $TOKEN" --data-binary @beispiel-parameter.json \
     "$URL/build?format=stl&param=hoehe=35mm" -o hoch.stl

# Vorschaubild und Messbericht
curl -H "Authorization: Bearer $TOKEN" --data-binary @beispiel-box.json "$URL/snapshot?view=iso&width=1200&height=900" -o vorschau.png
curl -H "Authorization: Bearer $TOKEN" --data-binary @beispiel-box.json "$URL/measure"
```

### Endpunkte

| Methode | Pfad | Body | Antwort |
|---|---|---|---|
| GET | `/` | | Ansichtsseite (ohne Token, enthält keine Daten) |
| GET | `/health` | | Status und CLI-Version (ohne Token) |
| GET | `/formats` | | Liste der Formate |
| POST | `/build` | Skript-JSON | Datei, bei mehreren `format=` ein ZIP |
| POST | `/snapshot` | Skript-JSON | PNG |
| POST | `/measure` | Skript-JSON | JSON |

Query-Parameter: `format` (mehrfach), `name`, `param=NAME=AUSDRUCK` (mehrfach), `quality=standard|fine|finest`
oder `chord=<mm>` (nur STL/3MF/OBJ), bei `/snapshot` zusätzlich `view=iso|front|back|top|bottom|left|right`,
`width`, `height`, `transparent=1`, `grid=0`.

Fehler kommen als JSON. Schlägt ein Schritt fehl, antwortet der Dienst mit 422 und nennt den Schritt:

```json
{"error": "Build fehlgeschlagen", "exit_code": 1,
 "stderr": "error: step 2 (solid.extrude): Sketch1 has no closed profiles\n",
 "failed_step": {"step": 2, "command": "solid.extrude", "error": "Sketch1 has no closed profiles"}}
```

### Skriptformat

```json
{"commands": [
  {"command": "sketch.create", "params": {"plane": "XY"}},
  {"command": "sketch.rectangle.two_point", "params": {"p0": [0, 0], "p1": [40, 30]}},
  {"command": "solid.extrude", "params": {"distance": 20}},
  {"command": "solid.fillet", "params": {"edges": [[0, 0, 10]], "radius": 3}}
]}
```

Alle Befehle: `solidcraft-cli commands`, einer mit Schema: `solidcraft-cli commands --id solid.extrude`.
Die Modellier-Anleitung für KI-Agenten: `solidcraft-cli skill solidcraft-modeling`.

## Von außen erreichbar machen

Der Dienst lauscht standardmäßig nur auf `127.0.0.1`. Für Zugriff aus dem Netz am besten Caddy davor (TLS automatisch):

```
# /etc/caddy/Caddyfile
cad.example.de {
    reverse_proxy 127.0.0.1:8088
}
```

Nur im Heimnetz geht auch `SOLIDCRAFT_BIND=0.0.0.0` in `/etc/solidcraft-server.env` und
`sudo systemctl restart solidcraft-server`. Der Token ist dann Pflicht (der Dienst startet sonst nicht).

## Sicherheit

- Ohne gültigen Bearer-Token gibt es nur `/health`.
- Jeder Auftrag läuft in einem eigenen temporären Ordner, der danach gelöscht wird.
- Dateipfade in Skripten (z. B. `file.export`, `file.insert_step`) dürfen nur relativ sein. Absolute Pfade, `..` und `~` werden abgelehnt.
- systemd sperrt den Dienst zusätzlich ein (`ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`, 4 GB Speicherlimit).
- Höchstens `SOLIDCRAFT_MAX_JOBS` Builds gleichzeitig, jeder höchstens `SOLIDCRAFT_TIMEOUT` Sekunden, Skripte höchstens 5 MB.

## Optional: MCP-Server für KI-Agenten

Die CLI hat einen eigenen MCP-Server über HTTP, mit dem ein Agent (z. B. Claude) Teile Schritt für Schritt baut,
misst und exportiert. Er lauscht nur auf Loopback und braucht ebenfalls einen Token:

```sh
solidcraft-cli mcp --headless --http 127.0.0.1:8765 --http-session-designs \
  --http-token-file /etc/solidcraft-mcp.token --allow-path /srv/solidcraft
```

Den Token vorher anlegen (mindestens 16 Zeichen):
`openssl rand -hex 32 | tr -d '\n' | sudo tee /etc/solidcraft-mcp.token >/dev/null && sudo chmod 600 /etc/solidcraft-mcp.token`

Endpunkt: `http://127.0.0.1:8765/mcp` mit `Authorization: Bearer <token>`. Von außen per Caddy
(wie oben) oder SSH-Tunnel (`ssh -L 8765:127.0.0.1:8765 server`). Ebenfalls getestet.

## Dateien

- `solidcraft-server.mjs`: der Dienst (Node.js)
- `viewer.html`: die Ansichtsseite
- `vendor/`: die kompilierte 3D-Ansicht (WebAssembly)
- `viewer-rs/`: Quelltext der 3D-Ansicht (Rust)
- `install.sh`: Installation auf Debian
- `solidcraft-server.service`: systemd-Unit
- `solidcraft-server.env`: Konfiguration (Vorlage)
- `beispiel-box.json`, `beispiel-parameter.json`: Testskripte
