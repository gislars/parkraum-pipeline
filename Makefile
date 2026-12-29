.DEFAULT_GOAL := help
COMPOSE_TEST := docker compose -f compose.test.yaml
# Harte Grenze je Prüfung in Sekunden, nur lokal, siehe AGENTS.md. Danach bricht sie ab (Fehler 124).
LIMIT := $(if $(CI),,timeout 20)
PYTEST := pytest -p no:cacheprovider -n auto --maxprocesses 8 --dist loadgroup
REFERENCE = $(COMPOSE_TEST) build --quiet tests && $(COMPOSE_TEST) run --rm --user $(UID):$(GID) -v "$(CURDIR)/tests/reference:/app/tests/reference" tests
# Per Prüfsumme festgelegt: 2026 waren Trivy-Veröffentlichungen zeitweise manipuliert.
TRIVY := ghcr.io/aquasecurity/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36
PROMETHEUS = $(shell sed -n "s/^ *image: \(prom.prometheus.*\)/\1/p" compose.yaml)
PIPELINE := docker compose run --rm pipeline
PARTS := lint-python lint-sql lint-lua lint-docker lint-monitoring
export UID := $(shell id -u)
export GID := $(shell id -g)

.PHONY: help setup passwords roles up down import region history history-save history-load process update follow unfollow health monitor unmonitor metrics unmetrics export downloads serve unserve statistics status lint format unit test reference bench webtest readme security check $(PARTS)

help: ## Diese Übersicht
	@awk -F ':.*## ' '/^[a-z-]+:.*## /{printf "  %-12s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Einmalig: .env mit Zufallspasswort und Entwicklungsumgebung
	@test -f .env || { umask 077; sed "s/^DB_PASSWORD=.*/DB_PASSWORD=$$(openssl rand -hex 24)/" .env.example > .env; }
	@$(MAKE) --no-print-directory passwords
	uv sync --quiet
	docker compose --profile tools --profile web build --quiet

passwords: # Passwörter der Leserollen ergänzen, falls .env älter ist
	@grep -q "^READER_PASSWORD=." .env || { sed -i "/^READER_PASSWORD=/d" .env; echo "READER_PASSWORD=$$(openssl rand -hex 24)" >> .env; }
	@grep -q "^MONITOR_PASSWORD=." .env || { sed -i "/^MONITOR_PASSWORD=/d" .env; echo "MONITOR_PASSWORD=$$(openssl rand -hex 24)" >> .env; }
	@mkdir -p output/downloads

roles: passwords up # Leserollen mit ihren Passwörtern in der Datenbank anlegen
	@docker compose run --rm --build pipeline prepare

up: ## Datenbank starten
	docker compose up -d --wait db

down: ## Datenbank stoppen (Daten bleiben erhalten)
	docker compose down
	$(COMPOSE_TEST) down --volumes

import: up ## OSM-Datei laden: make import FILE=data/berlin.osm.pbf
	@test -n "$(FILE)" || { echo "Bitte Datei angeben: make import FILE=data/berlin.osm.pbf"; exit 2; }
	$(PIPELINE) import $(FILE)

region: up ## Regionen verwalten: make region ARGS="add berlin --relation 62422"
	$(PIPELINE) region $(or $(ARGS),list)

history: up ## Früheren Verlauf der Erfassung lesen: make history FILE=data/berlin.osh.pbf
	@test -n "$(FILE)" || { echo "Bitte Datei angeben: make history FILE=data/berlin.osh.pbf"; exit 2; }
	docker compose run --rm history history $(FILE) $(ARGS)

history-save: up ## Verlauf als CSV sichern, nach output/history.csv oder FILE=...
	$(PIPELINE) history-save $(or $(FILE),output/history.csv)

history-load: up ## Gesicherten Verlauf ergänzen: make history-load FILE=data/history.csv
	@test -n "$(FILE)" || { echo "Bitte Datei angeben: make history-load FILE=data/history.csv"; exit 2; }
	$(PIPELINE) history-load $(FILE)

process: up ## Neues und Geändertes berechnen; alles mit ARGS=--all
	$(PIPELINE) process $(ARGS)

update: up ## OSM-Änderungen einmal holen und einspielen
	$(PIPELINE) update $(ARGS)

follow: up ## Im Hintergrund dauerhaft aktuell bleiben
	docker compose up -d --build follow

unfollow: ## Dauerhafte Aktualisierung beenden
	docker compose stop follow

health: ## Einmal prüfen, ob Daten, Webserver und Festplatte in Ordnung sind
	@docker compose run --rm --no-deps pipeline health

monitor: roles ## Im Hintergrund dauerhaft prüfen und an HEALTHCHECK_URL melden
	docker compose up -d --build monitor

unmonitor: ## Überwachung beenden
	docker compose stop monitor

metrics: roles ## Verlauf und Diagramme auf http://localhost:3000
	docker compose --profile metrics up -d --build

unmetrics: ## Verlauf und Diagramme beenden, die Überwachung läuft weiter
	docker compose stop grafana prometheus node blackbox

export: up ## GeoPackages nach output/ schreiben; eine Region mit ARGS="--region berlin"
	$(PIPELINE) export $(ARGS)

downloads: up ## Alle Regionen für den Webserver nach output/downloads schreiben
	$(PIPELINE) downloads $(ARGS)

serve: roles ## Karte, Kacheln, API und Downloads auf http://localhost:8080
	docker compose --profile web up -d --build --wait

unserve: ## Webserver, Kacheln und API beenden
	docker compose --profile web stop web tiles features

statistics: up ## Kennzahlen je Region und Verwaltungsgebiet
	$(PIPELINE) statistics

status: up ## Läufe und Kennzahlen
	$(PIPELINE) status

lint: ## Stil, Typen, SQL, Lua und Dockerfile prüfen
	@$(LIMIT) $(MAKE) --no-print-directory --jobs --output-sync=target $(PARTS)

lint-python:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy

lint-sql:
	uv run sqlfluff lint --processes 4 src/parkraum/sql

lint-lua:
	docker run --rm -v "$(CURDIR):/data:ro" ghcr.io/lunarmodules/luacheck:v1.2.0 --no-cache src/parkraum/lua

lint-docker:
	docker run --rm -i hadolint/hadolint:v2.12.0-alpine hadolint --ignore DL3008 - < Dockerfile
	for file in web/Dockerfile web/tileserv/Dockerfile web/featureserv/Dockerfile; do \
		docker run --rm -i hadolint/hadolint:v2.12.0-alpine < $$file || exit 1; done

lint-monitoring:
	docker run --rm -v "$(CURDIR)/monitoring:/etc/prometheus:ro" --entrypoint promtool $(PROMETHEUS) check config /etc/prometheus/prometheus.yml
	docker run --rm -v "$(CURDIR)/monitoring:/etc/prometheus:ro" --entrypoint promtool $(PROMETHEUS) test rules /etc/prometheus/alerts.test.yml

format: ## Python und SQL automatisch formatieren
	uv run ruff check --fix .
	uv run ruff format .
	uv run sqlfluff fix src/parkraum/sql

unit: ## Schnelle Tests ohne Datenbank
	$(LIMIT) uv run pytest -m "not integration"

test: ## Alle Tests mit Abdeckung in Containern; einzelne mit ARGS="-k name"
	@# Bei einzelnen Tests läuft die Datenbank weiter, der nächste Lauf startet dann schneller.
	$(COMPOSE_TEST) up --detach --quiet-pull db & $(COMPOSE_TEST) build --quiet tests && wait
	$(COMPOSE_TEST) run --rm tests $(if $(ARGS),$(LIMIT) pytest -p no:cacheprovider,$(PYTEST)) $(or $(ARGS),--cov --cov-report=term-missing:skip-covered); status=$$?; $(if $(ARGS),,$(COMPOSE_TEST) down --volumes;) exit $$status

reference: ## Sollwerte neu schreiben, wenn sich Ergebnisse absichtlich ändern
	$(REFERENCE) python -m tests.reference.neukoelln tests/reference/neukoelln.json; status=$$?; $(COMPOSE_TEST) down --volumes; exit $$status
	git diff --stat -- tests/reference

bench: ## Rechenzeit je Stufe mit den Richtwerten vergleichen
	$(REFERENCE) python -m tests.reference.bench $(ARGS); status=$$?; $(COMPOSE_TEST) down --volumes; exit $$status

webtest: ## Webserver, Kacheln, API, Limits und Sperren mit einem kleinen Netz prüfen
	tests/web.sh

readme: ## Die Schritte aus dem README in einer Kopie ausführen
	tests/readme.sh

security: ## Abhängigkeiten, Docker-Images, Workflows und Zugangsdaten prüfen
	uv export --quiet --frozen --no-emit-project --format requirements-txt | uvx pip-audit --disable-pip --require-hashes -r /dev/stdin
	git ls-files -co --exclude-standard -z | xargs -0 tar cf - | docker run --rm -i --entrypoint sh zricethezav/gitleaks:v8.21.2 -c 'mkdir /tmp/s && tar xf - -C /tmp/s && gitleaks detect --no-git --redact -s /tmp/s'

	uvx zizmor==1.33.1 --offline --quiet .github
	docker build --quiet --target runtime --tag parkraum-scan . > /dev/null
	docker build --quiet --tag parkraum-web-scan web > /dev/null
	docker build --quiet --tag parkraum-tiles-scan web/tileserv > /dev/null
	docker build --quiet --tag parkraum-features-scan web/featureserv > /dev/null
	for image in parkraum-scan parkraum-web-scan parkraum-tiles-scan parkraum-features-scan; do \
		docker save $$image | docker run --rm -i -v parkraum-trivy:/root/.cache --entrypoint sh $(TRIVY) -c \
		'cat > /tmp/image.tar && trivy image --input /tmp/image.tar --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 --no-progress --quiet' \
		|| exit 1; done

check: lint test webtest security readme ## Alles prüfen, vor jedem Commit
