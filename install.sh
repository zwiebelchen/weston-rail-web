#!/bin/sh
# weston-rail-web installieren (Debian 13)
set -e
[ "$(id -u)" = 0 ] || { echo "Bitte als root ausfuehren (sudo)."; exit 1; }
apt-get install -y python3
# guacd ist seit 11/2024 nicht mehr in Debian; bei Bedarf aus den Quellen bauen
# Ohne guacd-surface-commands.patch bleibt der Browser schwarz, ohne
# guacd-listen-fd.patch laeuft guacd nicht unter dem Konto des Benutzers;
# ein guacd ohne diese Aenderungen wird neu gebaut
if ! command -v guacd >/dev/null 2>&1 ||
   ! cat "$(dirname "$0")"/tools/guacd-*.patch | cmp -s - /usr/local/share/weston-rail-web/guacd.patch; then
	echo "guacd fehlt oder ist zu alt - wird gebaut (tools/install-guacd.sh)"
	sh "$(dirname "$0")/tools/install-guacd.sh"
fi
install -d /usr/local/lib/weston-rail-web
cp -r weston-rail-web.py static /usr/local/lib/weston-rail-web/
chmod 755 /usr/local/lib/weston-rail-web/weston-rail-web.py
install -m 644 weston-rail-web.service /usr/local/lib/systemd/system/weston-rail-web.service 2>/dev/null ||
	install -D -m 644 weston-rail-web.service /usr/local/lib/systemd/system/weston-rail-web.service
systemctl daemon-reload
# Fruehere Fassungen liessen einen guacd als root auf 127.0.0.1:4822 laufen,
# ueber den jeder Benutzer des Servers Dateien als root schreiben konnte.
# Erst nach daemon-reload: Die alte Unit des Webdienstes hing von ihm ab.
if grep -qs "legt die umgeleiteten Laufwerke" /etc/systemd/system/guacd.service; then
	systemctl disable --now guacd || true
	rm -f /etc/systemd/system/guacd.service
	systemctl daemon-reload
	echo "Der gemeinsame Dienst guacd (root) ist entfernt."
fi
echo "Fertig. Starten mit: systemctl enable --now weston-rail-web"
