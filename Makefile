.DEFAULT_GOAL := help
COMPOSE_TEST := docker compose -f compose.test.yaml
PIPELINE := docker compose run --rm pipeline
export UID := $(shell id -u)
export GID := $(shell id -g)

.PHONY: help setup up down import region process update follow unfollow export status lint format unit test security check

help: ## Diese Übersicht
	@awk -F ':.*## ' '/^[a-z]+:.*## /{printf "  %-10s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Einmalig: .env mit Zufallspasswort und Entwicklungsumgebung
	@test -f .env || { umask 077; sed "s/^DB_PASSWORD=.*/DB_PASSWORD=$$(openssl rand -hex 24)/" .env.example > .env; }
	uv sync --quiet
	docker compose --profile tools build --quiet

up: ## Datenbank starten
	docker compose up -d --wait db

down: ## Datenbank stoppen (Daten bleiben erhalten)
	docker compose down

import: up ## OSM-Datei laden: make import FILE=data/berlin.osm.pbf
	@test -n "$(FILE)" || { echo "Bitte Datei angeben: make import FILE=data/berlin.osm.pbf"; exit 2; }
	$(PIPELINE) import $(FILE)

region: up ## Regionen verwalten: make region ARGS="add berlin --relation 62422"
	$(PIPELINE) region $(or $(ARGS),list)

process: up ## Neues und Geändertes berechnen; alles mit ARGS=--all
	$(PIPELINE) process $(ARGS)

update: up ## OSM-Änderungen einmal holen und einspielen
	$(PIPELINE) update $(ARGS)

follow: up ## Im Hintergrund dauerhaft aktuell bleiben
	docker compose up -d follow

unfollow: ## Dauerhafte Aktualisierung beenden
	docker compose stop follow

export: up ## GeoPackages nach output/ schreiben; eine Region mit ARGS="--region berlin"
	$(PIPELINE) export $(ARGS)

status: up ## Läufe und Kennzahlen
	$(PIPELINE) status

lint: ## Stil, Typen, SQL, Lua und Dockerfile prüfen
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run sqlfluff lint src/parkraum/sql
	docker run --rm -v "$(CURDIR):/data:ro" ghcr.io/lunarmodules/luacheck:v1.2.0 --no-cache src/parkraum/lua
	docker run --rm -i hadolint/hadolint:v2.12.0-alpine hadolint --ignore DL3008 - < Dockerfile

format: ## Python und SQL automatisch formatieren
	uv run ruff check --fix .
	uv run ruff format .
	uv run sqlfluff fix src/parkraum/sql

unit: ## Schnelle Tests ohne Datenbank
	uv run pytest -m "not integration"

test: ## Alle Tests mit Abdeckung in Containern
	$(COMPOSE_TEST) build --quiet tests
	$(COMPOSE_TEST) run --rm tests; status=$$?; $(COMPOSE_TEST) down --volumes; exit $$status

security: ## Abhängigkeiten auf Lücken, Arbeitsverzeichnis auf Zugangsdaten prüfen
	uv export --quiet --frozen --no-emit-project --format requirements-txt | uvx pip-audit --disable-pip --require-hashes -r /dev/stdin
	git ls-files -co --exclude-standard -z | xargs -0 tar cf - | docker run --rm -i --entrypoint sh zricethezav/gitleaks:v8.21.2 -c 'mkdir /tmp/s && tar xf - -C /tmp/s && gitleaks detect --no-git --redact -s /tmp/s'

check: lint test security ## Alles, was auch die CI prüft
