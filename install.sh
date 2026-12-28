#!/bin/sh
# weston-rail-web installieren (Debian 13)
set -e
[ "$(id -u)" = 0 ] || { echo "Bitte als root ausfuehren (sudo)."; exit 1; }
apt-get install -y python3
# guacd ist seit 11/2024 nicht mehr in Debian; bei Bedarf aus den Quellen bauen
# Ein guacd ohne tools/guacd-surface-commands.patch zeigt nur ein schwarzes
# Bild; auch das wird neu gebaut
patch="$(dirname "$0")/tools/guacd-surface-commands.patch"
if ! command -v guacd >/dev/null 2>&1 ||
   ! cmp -s "$patch" /usr/local/share/weston-rail-web/guacd.patch; then
	echo "guacd fehlt oder ist zu alt - wird gebaut (tools/install-guacd.sh)"
	sh "$(dirname "$0")/tools/install-guacd.sh"
fi
install -d /usr/local/lib/weston-rail-web
cp -r weston-rail-web.py static /usr/local/lib/weston-rail-web/
chmod 755 /usr/local/lib/weston-rail-web/weston-rail-web.py
install -m 644 weston-rail-web.service /usr/local/lib/systemd/system/weston-rail-web.service 2>/dev/null ||
	install -D -m 644 weston-rail-web.service /usr/local/lib/systemd/system/weston-rail-web.service
systemctl daemon-reload
echo "Fertig. Starten mit: systemctl enable --now weston-rail-web"
