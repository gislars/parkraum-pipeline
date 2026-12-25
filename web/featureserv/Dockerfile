# pg_featureserv selbst gebaut: Das fertige Image enthält veraltete Bibliotheken (ADR 0031).
FROM golang:1.27.5-alpine3.25@sha256:8a75a689dd0c842764e6df05ff6d8a06fd2c2824f3668352f747bef28e6b39fa AS build
ENV CGO_ENABLED=0
# hadolint ignore=DL3018
RUN apk add --no-cache patch
WORKDIR /src
RUN wget -q -O /tmp/source.tgz https://github.com/CrunchyData/pg_featureserv/archive/bb9dbbff147bf057dbf48c4a33f130eaf1ca0275.tar.gz \
    && echo "9c0911f7dec67fa1d7775b8376ac07ccdc48a12f194006220d44b8193f4419c1  /tmp/source.tgz" > /tmp/sum \
    && sha256sum -c /tmp/sum \
    && tar xzf /tmp/source.tgz --strip-components=1
# Aktuelle Bibliotheken statt der im Projekt festgelegten, mit Prüfsummen in go.sum
COPY go.mod go.sum source.patch ./
# Anpassungen an aktuelle Versionen von kin-openapi und pgx, die Ausgabe bleibt gleich
RUN patch -p1 < source.patch \
    && go build -trimpath -ldflags "-s -w" -o /out/pg_featureserv . \
    && cp -r assets LICENSE.md /out/

# Ohne Betriebssystem, also auch ohne dessen Lücken
FROM scratch
COPY --from=build /out /app
USER 1001
WORKDIR /app
EXPOSE 9000
ENTRYPOINT ["/app/pg_featureserv"]
