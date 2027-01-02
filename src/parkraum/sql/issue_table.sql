-- Verlauf der Hinweise für die Datenpflege (ADR 0041). Steht nicht in core.sql, denn er muss eine
-- Neuberechnung überstehen. Region „Alle“ zählt jeden Hinweis einmal, auch bei Überlappung.
create table if not exists meta.issue_open (
    region text not null,
    osm_type text not null,
    osm_id bigint not null,
    side text not null, -- leer statt null, sonst fehlte der Schlüssel
    code text not null,
    cell_x integer not null,
    cell_y integer not null,
    primary key (region, osm_type, osm_id, side, code)
);

-- Nach welchen Regeln und Regionen eine Kachel zuletzt aufgenommen wurde
create table if not exists meta.issue_cell (
    x integer not null,
    y integer not null,
    basis text not null,
    primary key (x, y)
);

create table if not exists meta.issue_change (
    recorded_at timestamptz not null,
    region text not null,
    code text not null,
    change text not null check (change in ('new', 'closed')),
    -- osm: Daten geändert. rules: neue Regeln, neue Regionen oder die erste Aufnahme
    cause text not null check (cause in ('osm', 'rules')),
    amount integer not null,
    primary key (recorded_at, region, code, change, cause)
);
