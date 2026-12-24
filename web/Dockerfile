# Webserver vor Kacheln, API und Downloads. MapLibre liegt mit im Image, damit die Seite
# keine fremden Skripte lädt.
FROM alpine:3.22 AS maplibre
WORKDIR /tmp
RUN wget -q -O maplibre.tgz https://registry.npmjs.org/maplibre-gl/-/maplibre-gl-6.23.1.tgz \
    && echo "4737512e1c38a5ca48213669e895c8bf22ee18c967917900117f829d9aef08cd  maplibre.tgz" > sum \
    && sha256sum -c sum \
    && tar xzf maplibre.tgz \
    && mkdir /out \
    && cp package/LICENSE.txt package/dist/maplibre-gl.css package/dist/maplibre-gl.mjs \
        package/dist/maplibre-gl-shared.mjs package/dist/maplibre-gl-worker.mjs /out/ \
    && chmod -R a+rX /out

FROM nginxinc/nginx-unprivileged:1.31.7-alpine-slim@sha256:a8cb0f33d51fa107c96fd2bd3a71aaf564ec131e9d2bdf8700944f0ed8b170d7
# Das Basisimage erscheint seltener als die Sicherheitsupdates von Alpine.
USER root
# hadolint ignore=DL3017
RUN apk upgrade --no-cache
USER 101
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY site /srv/site
COPY --from=maplibre /out /srv/site/maplibre
