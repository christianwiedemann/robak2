#!/usr/bin/env bash
# Installiert solidcraft-cli und den HTTP-Builddienst auf Debian 12+ (oder Ubuntu 22.04+).
# Aufruf im Ordner mit diesen Dateien:  sudo ./install.sh [VERSION]
set -euo pipefail
VERSION="${1:-0.67.1}"
case "$(uname -m)" in
  x86_64) ARCH=x86_64 ;;
  aarch64|arm64) ARCH=aarch64 ;;
  *) echo "Architektur $(uname -m) nicht unterstützt" >&2; exit 1 ;;
esac
HERE="$(cd "$(dirname "$0")" && pwd)"

apt-get update -qq
apt-get install -y -qq nodejs curl ca-certificates

# 1) solidcraft-cli (headless, ohne Oberfläche, nur glibc >= 2.35 nötig)
URL="https://github.com/tangency-labs/solidcraft/releases/download/v${VERSION}/solidcraft-cli-${VERSION}-linux-${ARCH}.tar.gz"
TMP="$(mktemp -d)"
echo "Lade $URL"
curl -fL --progress-bar -o "$TMP/cli.tgz" "$URL"
tar -xzf "$TMP/cli.tgz" -C "$TMP"
install -d /opt/solidcraft
install -m 755 "$TMP/solidcraft-cli-${VERSION}-linux-${ARCH}/solidcraft-cli" /opt/solidcraft/solidcraft-cli
ln -sf /opt/solidcraft/solidcraft-cli /usr/local/bin/solidcraft-cli
rm -rf "$TMP"
solidcraft-cli --version

# 2) Dienstnutzer und Dienst
id solidcraft >/dev/null 2>&1 || useradd --system --home /nonexistent --shell /usr/sbin/nologin solidcraft
install -d /opt/solidcraft-server
rm -f /opt/solidcraft-server/solidcraft_server.py
install -m 644 "$HERE/solidcraft-server.mjs" "$HERE/viewer.html" /opt/solidcraft-server/
rm -rf /opt/solidcraft-server/vendor && cp -r "$HERE/vendor" /opt/solidcraft-server/vendor
if [ ! -f /etc/solidcraft-server.env ]; then
  install -m 640 -o root -g solidcraft "$HERE/solidcraft-server.env" /etc/solidcraft-server.env
  TOKEN="$(node -e 'console.log(require("crypto").randomBytes(32).toString("base64url"))')"
  sed -i "s/^SOLIDCRAFT_TOKEN=.*/SOLIDCRAFT_TOKEN=${TOKEN}/" /etc/solidcraft-server.env
  echo "Neuer Token: $TOKEN   (steht in /etc/solidcraft-server.env)"
fi
install -m 644 "$HERE/solidcraft-server.service" /etc/systemd/system/solidcraft-server.service
systemctl daemon-reload
systemctl enable solidcraft-server
systemctl restart solidcraft-server
sleep 1
curl -fsS http://127.0.0.1:8088/health && echo && echo "Fertig. Logs: journalctl -u solidcraft-server -f"
