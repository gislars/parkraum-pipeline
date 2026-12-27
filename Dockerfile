FROM debian:trixie-slim AS base
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates gdal-bin osm2pgsql osmium-tool python3 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.12.8 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./

# Für Tests: Quellcode wird eingehängt, Entwicklungswerkzeuge sind dabei.
FROM base AS dev
RUN uv sync --frozen --no-cache --no-install-project
ENV PYTHONPATH=/app/src
USER 1000:1000

FROM base AS runtime
COPY src ./src
# Die QGIS-Stile im Export nutzen die Farben der Website.
COPY web/site/colors.mjs ./src/parkraum/
RUN uv sync --frozen --no-cache --no-dev --no-editable
USER 1000:1000
ENTRYPOINT ["parkraum"]
