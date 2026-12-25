-- Verlauf der Erfassung je Gebiet (ADR 0027). Steht nicht in core.sql, denn die Vergangenheit lässt
-- sich aus dem laufenden Bestand nicht neu berechnen.
create table if not exists meta.history (
    place_id text not null, -- wie core.statistics.id
    day date not null,
    none_km numeric not null, -- Straßenseiten ohne Angabe
    old_km numeric not null, -- nur im alten Schema erfasst (parking:lane)
    new_km numeric not null, -- im heutigen Schema erfasst
    primary key (place_id, day)
);
