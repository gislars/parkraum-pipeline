-- Rolle des Prüfdienstes: liest nur, was `health.py` und `metrics.py` abfragen (ADR 0026).
do $$
begin
    if not exists (select 1 from pg_roles where rolname = 'parkraum_monitor') then
        create role parkraum_monitor nologin;
        -- Verbindungen und lange Abfragen anderer Nutzer
        grant pg_read_all_stats to parkraum_monitor;
    end if;
end
$$;

grant usage on schema meta to parkraum_monitor;
grant select on table
meta.cell, meta.follow, meta.issue_change, meta.issue_open, meta.raw_extent, meta.region,
meta.run_stage
to parkraum_monitor;

-- Rechenzeit je Abfrage. Braucht shared_preload_libraries aus compose.yaml, sonst bleibt sie leer.
create extension if not exists pg_stat_statements schema meta;

-- Beim ersten Aufruf fehlt core noch, database.py führt diese Datei danach noch einmal aus.
do $$
begin
    if to_regclass('core.statistics') is not null then
        grant usage on schema core to parkraum_monitor;
        grant select on table core.statistics to parkraum_monitor;
    end if;
end
$$;

-- Jeder Import legt die Tabellen in osm neu an. Die Voreinstellung am Schema gilt auch für sie.
create schema if not exists osm;
grant usage on schema osm to parkraum_monitor;
alter default privileges in schema osm grant select on tables to parkraum_monitor;
do $$
begin
    if to_regclass('osm.osm2pgsql_properties') is not null then
        grant select on table osm.osm2pgsql_properties to parkraum_monitor;
    end if;
end
$$;
