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

# Nur wegen des Skriptmoduls, das dem kleinen Image fehlt. Beide Versionen müssen gleich sein.
FROM nginxinc/nginx-unprivileged:1.31.7-alpine@sha256:b5047b9b76845eac124358373c6852377c52e4b05834a47647e955dd91cb8f1e AS modules

FROM nginxinc/nginx-unprivileged:1.31.7-alpine-slim@sha256:a8cb0f33d51fa107c96fd2bd3a71aaf564ec131e9d2bdf8700944f0ed8b170d7
# Das Basisimage erscheint seltener als die Sicherheitsupdates von Alpine.
USER root
# hadolint ignore=DL3017,DL3018
RUN apk upgrade --no-cache \
    && apk add --no-cache libxml2 xz-libs \
    && sed -i '1i load_module modules/ngx_http_js_module.so;' /etc/nginx/nginx.conf
COPY --from=modules /usr/lib/nginx/modules/ngx_http_js_module.so /usr/lib/nginx/modules/
USER 101
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY limits.conf /etc/nginx/conf.d/
COPY tiles.js metrics.js /etc/nginx/js/
COPY site /srv/site
COPY --from=maplibre /out /srv/site/maplibre
