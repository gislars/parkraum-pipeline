-- Protokoll der Läufe; bleibt über alle Läufe hinweg erhalten.
create schema if not exists meta;

create table if not exists meta.run (
    id bigint generated always as identity primary key,
    started_at timestamptz not null default clock_timestamp(),
    finished_at timestamptz,
    status text not null default 'running',
    message text
);

create table if not exists meta.run_stage (
    run_id bigint not null references meta.run (id) on delete cascade,
    stage text not null,
    seconds double precision not null,
    primary key (run_id, stage)
);
