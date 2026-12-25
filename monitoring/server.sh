#!/bin/sh
# Zählt ausstehende Updates und prüft, ob der Server einen Neustart braucht, für das Dashboard „Server“.
# Braucht keine besonderen Rechte und läuft stündlich über cron, siehe README.
set -eu
export LC_ALL=C

target=$(dirname "$0")/../output/server.txt
pending=$(apt-get --simulate dist-upgrade)
{
    echo "updates $(echo "$pending" | grep -c '^Inst')"
    echo "security $(echo "$pending" | grep '^Inst' | grep -ci -- '-security')"
    if [ -e /run/reboot-required ]; then echo "reboot 1"; else echo "reboot 0"; fi
} > "$target.new"
mv "$target.new" "$target"
