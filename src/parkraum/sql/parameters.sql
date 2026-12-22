create table param (
    srid integer not null,
    min_segment_m double precision not null,
    junction_clearance_m double precision not null,
    junction_reach_m double precision not null,
    min_driveway_radius_m double precision not null
);

create table param_road_width (
    road_class text primary key,
    width_m double precision not null check (width_m > 0)
);

create table param_vehicle (
    orientation text primary key,
    spacing_m double precision not null check (spacing_m > 0),
    footprint_m double precision not null check (footprint_m > 0),
    angle_deg double precision not null
);

create table param_crossing (
    crossing_type text primary key,
    radius_m double precision not null check (radius_m > 0)
);
