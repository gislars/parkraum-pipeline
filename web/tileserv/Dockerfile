# pg_tileserv selbst gebaut: Das fertige Image enthält veraltete Bibliotheken (ADR 0031).
FROM golang:1.27.5-alpine3.25@sha256:8a75a689dd0c842764e6df05ff6d8a06fd2c2824f3668352f747bef28e6b39fa AS build
ENV CGO_ENABLED=0
# hadolint ignore=DL3018
RUN apk add --no-cache patch
WORKDIR /src
RUN wget -q -O /tmp/source.tgz https://github.com/CrunchyData/pg_tileserv/archive/b29698c22b0ce856289cfd093a7e33f64c114074.tar.gz \
    && echo "8edb62870d09f624c7f8a483467af4e2c094d718e957af52af983006b85fbf25  /tmp/source.tgz" > /tmp/sum \
    && sha256sum -c /tmp/sum \
    && tar xzf /tmp/source.tgz --strip-components=1
# Aktuelle Bibliotheken statt der im Projekt festgelegten, mit Prüfsummen in go.sum
COPY go.mod go.sum source.patch ./
# Ohne die Korrektur stürzt der Dienst ab, wenn er Ebenen neu einliest und zugleich Kacheln liefert.
RUN patch -p1 < source.patch \
    && go build -trimpath -ldflags "-s -w -X main.programVersion=b29698c" -o /out/pg_tileserv . \
    && cp -r assets LICENSE.md /out/

# Ohne Betriebssystem, also auch ohne dessen Lücken
FROM scratch
COPY --from=build /out /app
USER 1001
WORKDIR /app
EXPOSE 7800
ENTRYPOINT ["/app/pg_tileserv"]
