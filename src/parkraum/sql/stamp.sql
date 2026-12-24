-- Datenstand als Kommentar an den Views der alten Schnittstelle: Der Kachelserver gibt ihn als
-- `description` aus, die Projektseite zeigt ihn als „Stand der Daten“.
do $$
declare
    name text;
begin
    for name in select table_name from information_schema.views where table_schema = 'processing'
    loop
        execute format(
            'comment on view processing.%I is %L',
            name,
            to_char(clock_timestamp() at time zone 'utc', 'YYYY-MM-DD HH24:MI:SS.US') || '+00'
        );
    end loop;
end
$$;
