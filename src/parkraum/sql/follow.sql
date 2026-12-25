-- Protokoll der Durchgänge von `parkraum follow`, auch der gescheiterten und der ohne Neues.
create table if not exists meta.follow (
    id bigint generated always as identity primary key,
    started_at timestamptz not null,
    finished_at timestamptz not null default clock_timestamp(),
    error text
);
