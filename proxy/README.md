# Reverse Proxy und Sperren auf dem Server

Vorlagen für einen Server mit nginx und fail2ban. Warum so, steht in [ADR 0030](../docs/adr/0030-missbrauch.md).
Pfade, Port und Namen der Protokolle vorher anpassen.

1. Webserver neu bauen: `make serve`. Er begrenzt erst, wenn der nächste Schritt die Adresse der Besucher liefert.
2. nginx: `nginx/parkraum-proxy.conf` nach `/etc/nginx/snippets/` kopieren und in jedem `server`-Block mit
   `include snippets/parkraum-proxy.conf;` an die Stelle von `location /` setzen. Eigene `limit_req` dort entfernen,
   sonst fehlen die abgewiesenen Anfragen im Dashboard. Dann `nginx -t` und `systemctl reload nginx`.
3. fail2ban: kopieren, prüfen, neu laden.

| Datei in `fail2ban/` | Ziel in `/etc/fail2ban/` |
|---|---|
| `filter-parkraum-scan.conf` | `filter.d/parkraum-scan.conf` |
| `filter-parkraum-limit.conf` | `filter.d/parkraum-limit.conf` |
| `jail-parkraum.conf` | `jail.d/parkraum.conf` |

4. Für das Diagramm „Gesperrte IP-Adressen“ in Grafana `fail2ban/bans.sh` nach `/usr/local/sbin/parkraum-bans`
   kopieren und als root diese Zeile nach `/etc/cron.d/parkraum-bans` schreiben, Pfad angepasst:

   ```
   * * * * * root /usr/local/sbin/parkraum-bans /pfad/zu/parkraum-pipeline/output/bans.txt
   ```

- Was ein Filter treffen würde, ohne zu sperren:
  `fail2ban-regex /var/log/nginx/vts_access.log /etc/fail2ban/filter.d/parkraum-scan.conf`
- Prüfen und laden: `fail2ban-client -t`, dann `fail2ban-client reload`
- Gesperrte Adressen: `fail2ban-client status parkraum-scan`
- Entsperren: `fail2ban-client set parkraum-scan unbanip <Adresse>`
