-- Lage der OSM-Knoten im Bestand (ADR 0041). Die täglichen Änderungen gelten für ganz Deutschland,
-- auch wenn nur ein Ausschnitt importiert ist. basis steht für Import und Regionen: Die erste
-- Messung ist der Vergleich.
create table if not exists meta.raw_extent (
    measured_at timestamptz primary key default clock_timestamp(),
    basis text not null,
    region_nodes bigint not null, -- in einer Region
    margin_nodes bigint not null, -- bis 5 km davor
    outside_nodes bigint not null -- weiter weg
);
