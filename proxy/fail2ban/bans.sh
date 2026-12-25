#!/bin/sh
# Schreibt je Regel von fail2ban, wie viele Adressen gerade gesperrt sind, für Grafana. Keine Adressen, nur Zahlen.
# Läuft jede Minute als root über cron, siehe proxy/README.md. Aufruf: bans.sh /pfad/zu/output/bans.txt
set -eu
export LC_ALL=C

target=$1
jails=$(fail2ban-client status | sed -n 's/.*Jail list:[[:space:]]*//p' | tr -d ,)
counts=$(for jail in $jails; do
    count=$(fail2ban-client status "$jail" | sed -n 's/.*Currently banned:[[:space:]]*//p')
    echo "$jail $count"
done)
# Als Besitzer des Ordners schreiben, damit root dort keinem Link folgt.
echo "$counts" | runuser -u "$(stat -c %U "$(dirname "$target")")" -- \
    sh -c 'cat > "$1.new" && mv "$1.new" "$1"' sh "$target"
