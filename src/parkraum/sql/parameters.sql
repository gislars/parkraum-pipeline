create table param (
    min_segment_m double precision not null,
    junction_clearance_m double precision not null,
    junction_clearance_cycle_track_m double precision not null,
    junction_reach_m double precision not null,
    min_driveway_radius_m double precision not null,
    area_reach_m double precision not null,
    area_tie_m double precision not null,
    area_name_reach_m double precision not null,
    area_straight_m double precision not null,
    area_straight_share double precision not null,
    area_turn_min_cosine double precision not null,
    area_kerb_share double precision not null,
    area_row_min_depth double precision not null,
    area_row_max_depth double precision not null,
    area_notch_share double precision not null,
    area_end_share double precision not null,
    area_gap_min_m double precision not null,
    area_gap_max_m double precision not null,
    area_min_depth_m double precision not null,
    area_slant_max double precision not null,
    area_slant_min_gain double precision not null,
    area_shallow_share double precision not null,
    area_max_depth_m double precision not null,
    area_single_depth_m double precision not null,
    area_single_length_m double precision not null,
    area_angle_deg double precision not null,
    area_angle_min_deg double precision not null,
    area_angle_max_deg double precision not null,
    area_angle_edge_share double precision not null,
    area_overlap_share double precision not null,
    area_parts_share double precision not null,
    area_assumed_max_m double precision not null,
    area_parallel_max_m double precision not null,
    area_beyond_share double precision not null,
    area_centred_share double precision not null,
    separate_gap_m double precision not null,
    separate_min_m double precision not null,
    point_reach_m double precision not null,
    straight_min_cosine double precision not null,
    opposite_min_cosine double precision not null,
    split_min_cosine double precision not null,
    split_reach_m double precision not null,
    double_row_depth double precision not null,
    turning_circle_radius_m double precision not null,
    turning_loop_radius_m double precision not null,
    stop_clearance_m double precision not null,
    stop_reach_m double precision not null,
    stop_hint_reach_m double precision not null,
    platform_kerb_m double precision not null,
    obstacle_reach_m double precision not null,
    facility_reach_m double precision not null,
    obstacle_margin_m double precision not null,
    stand_width_m double precision not null,
    stand_capacity double precision not null check (stand_capacity > 0),
    max_stands double precision not null,
    -- Vier Stellen hat die Nummer eines Stellplatzes je Segment (070_space.sql).
    street_max_capacity double precision not null check (street_max_capacity < 10000),
    capacity_max_crowding double precision not null,
    capacity_min_difference double precision not null,
    capacity_min_space double precision not null,
    capacity_max_space double precision not null,
    capacity_row_min double precision not null,
    capacity_row_max_space double precision not null,
    capacity_min_depth_m double precision not null,
    min_lane_m double precision not null,
    car_sharing_reach_m double precision not null,
    charging_reach_m double precision not null,
    charging_capacity double precision not null,
    charging_max_capacity double precision not null,
    lot_road_m double precision not null,
    lot_small_m2 double precision not null,
    lot_medium_m2 double precision not null,
    lot_mapped_share double precision not null,
    lot_overlap_share double precision not null,
    lot_side_reach_m double precision not null,
    lot_side_share double precision not null,
    statistics_min_cover double precision not null,
    statistics_min_coverage double precision not null,
    cutout_width_m double precision not null,
    remnant_gap_m double precision not null,
    label_offset_m double precision not null,
    network_context_m double precision not null,
    network_connector_m double precision not null,
    network_junction_m double precision not null,
    network_median_m double precision not null,
    network_lane_min_m double precision not null,
    carriageway_gap_m double precision not null,
    carriageway_beside_share double precision not null,
    context_m double precision not null,
    -- metrisches Koordinatensystem dieser Berechnung, je nach Lage der Kacheln
    srid integer not null
);

create table param_road_width (
    road_class text primary key,
    width_m double precision not null check (width_m > 0)
);

create table param_vehicle (
    orientation text primary key,
    spacing_m double precision not null check (spacing_m > 0),
    footprint_m double precision not null check (footprint_m > 0),
    angle_deg double precision not null,
    depth_m double precision not null
);

create table param_crossing (
    crossing_type text primary key,
    radius_m double precision not null check (radius_m > 0)
);

create table param_obstacle (
    kind text primary key,
    radius_m double precision not null check (radius_m > 0)
);

create table param_strip_width (
    orientation text primary key,
    width_m double precision not null check (width_m > 0)
);

create table param_carriageway_share (
    position text primary key,
    share double precision not null check (share between 0 and 1)
);

create table param_lot_space (
    kind text primary key,
    area_m2 double precision not null check (area_m2 > 0)
);

create table param_area_space (
    kind text primary key,
    width_m double precision not null check (width_m > 0)
);

create table param_disabled_space (
    orientation text primary key,
    length_m double precision not null check (length_m > 0)
);
