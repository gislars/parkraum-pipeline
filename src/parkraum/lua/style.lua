-- osm2pgsql-Flex-Style: legt nur Rohdaten ab, gerechnet wird in SQL.
package.path = osm2pgsql.config_dir .. "/?.lua;" .. package.path

local parking = require("parking")
local obstacles = require("obstacles")
local cycleways = require("cycleways")
local entries = require("entries")
local units = require("units")

local SCHEMA = "osm"

local ROAD_TYPES = {
    primary = true, primary_link = true,
    secondary = true, secondary_link = true,
    tertiary = true, tertiary_link = true,
    residential = true, living_street = true, pedestrian = true,
    road = true, unclassified = true, service = true,
}

-- Kacheln, in denen sich etwas geändert hat; osm2pgsql meldet sie nur für EPSG:3857.
local expired = osm2pgsql.define_expire_output({
    maxzoom = 15, schema = SCHEMA, table = "expired",
})

local function geometry(kind)
    return {
        column = "geom", type = kind, projection = 3857, not_null = true,
        expire = { { output = expired } },
    }
end

local road = osm2pgsql.define_way_table("road", {
    { column = "highway", type = "text", not_null = true },
    { column = "under_construction", type = "bool", not_null = true },
    { column = "service", type = "text" },
    { column = "name", type = "text" },
    { column = "oneway", type = "text" },
    { column = "operator_type", type = "text" },
    { column = "surface", type = "text" },
    { column = "width_m", type = "real" },
    { column = "has_track_left", type = "bool", not_null = true },
    { column = "has_track_right", type = "bool", not_null = true },
    geometry("linestring"),
}, { schema = SCHEMA })

local parking_side = osm2pgsql.define_way_table("parking_side", {
    { column = "is_staggered", type = "bool", not_null = true },
    { column = "side", type = "text", not_null = true },
    { column = "status", type = "text", not_null = true },
    { column = "position", type = "text" },
    { column = "orientation", type = "text" },
    { column = "strip_width_m", type = "real" },
    { column = "capacity", type = "integer" },
    { column = "fee", type = "text" },
    { column = "fee_conditional", type = "text" },
    { column = "access", type = "text" },
    { column = "zone", type = "text" },
    { column = "maxstay", type = "text" },
    { column = "restriction", type = "text" },
    { column = "restriction_conditional", type = "text" },
    { column = "access_conditional", type = "text" },
    { column = "maxstay_conditional", type = "text" },
    { column = "disabled", type = "text" },
    { column = "management", type = "text" },
    { column = "restrictions", type = "text", sql_type = "text[]" },
    { column = "restrictions_temporary", type = "text", sql_type = "text[]" },
    { column = "access_type", type = "text" },
}, { schema = SCHEMA })

-- Parkflächen und einzelne Stellplätze an der Straße, auch als Punkt.
local parking_area = osm2pgsql.define_table({
    name = "parking_area",
    schema = SCHEMA,
    ids = { type = "any", type_column = "osm_type", id_column = "osm_id" },
    columns = {
        { column = "position", type = "text", not_null = true },
        { column = "location", type = "text" },
        { column = "orientation", type = "text" },
        { column = "capacity", type = "integer" },
        { column = "est_capacity", type = "integer" },
        { column = "is_taxi_rank", type = "bool", not_null = true },
        { column = "is_space", type = "bool", not_null = true },
        { column = "street_name", type = "text" },
        { column = "operator_type", type = "text" },
        { column = "fee", type = "text" },
        { column = "fee_conditional", type = "text" },
        { column = "access", type = "text" },
        { column = "zone", type = "text" },
        { column = "maxstay", type = "text" },
        { column = "restriction", type = "text" },
        { column = "restriction_conditional", type = "text" },
        { column = "access_conditional", type = "text" },
        { column = "maxstay_conditional", type = "text" },
        { column = "disabled", type = "text" },
        { column = "management", type = "text", not_null = true },
        { column = "restrictions", type = "text", sql_type = "text[]", not_null = true },
        { column = "restrictions_temporary", type = "text", sql_type = "text[]", not_null = true },
        { column = "access_type", type = "text", not_null = true },
        geometry("geometry"),
    },
})

-- Parkplätze, Garagen und einzelne Stellplätze abseits der Straße.
local parking_lot = osm2pgsql.define_table({
    name = "parking_lot",
    schema = SCHEMA,
    ids = { type = "any", type_column = "osm_type", id_column = "osm_id" },
    columns = {
        { column = "kind", type = "text", not_null = true },
        { column = "name", type = "text" },
        { column = "operator_type", type = "text" },
        { column = "levels", type = "integer" },
        { column = "capacity", type = "integer" },
        { column = "est_capacity", type = "integer" },
        { column = "fee", type = "text" },
        { column = "fee_conditional", type = "text" },
        { column = "access", type = "text" },
        { column = "zone", type = "text" },
        { column = "maxstay", type = "text" },
        { column = "restriction", type = "text" },
        { column = "restriction_conditional", type = "text" },
        { column = "access_conditional", type = "text" },
        { column = "maxstay_conditional", type = "text" },
        { column = "disabled", type = "text" },
        { column = "management", type = "text", not_null = true },
        { column = "restrictions", type = "text", sql_type = "text[]", not_null = true },
        { column = "restrictions_temporary", type = "text", sql_type = "text[]", not_null = true },
        { column = "access_type", type = "text", not_null = true },
        geometry("geometry"),
    },
})

local parking_entrance = osm2pgsql.define_node_table("parking_entrance", {
    { column = "kind", type = "text" },
    { column = "capacity", type = "integer" },
    { column = "access", type = "text" },
    { column = "access_type", type = "text", not_null = true },
    geometry("point"),
}, { schema = SCHEMA })

-- Verwaltungsgrenzen, aus denen Regionen angelegt werden können.
local boundary = osm2pgsql.define_relation_table("boundary", {
    { column = "name", type = "text" },
    { column = "admin_level", type = "text" },
    { column = "geom", type = "multipolygon", projection = 3857, not_null = true },
}, { schema = SCHEMA })

local tag_issue = osm2pgsql.define_table({
    name = "tag_issue",
    schema = SCHEMA,
    ids = { type = "any", type_column = "osm_type", id_column = "osm_id" },
    columns = {
        { column = "side", type = "text" },
        { column = "code", type = "text", not_null = true },
        { column = "detail", type = "text", not_null = true },
    },
})

local crossing = osm2pgsql.define_node_table("crossing", {
    { column = "highway", type = "text", not_null = true },
    { column = "crossing", type = "text" },
    { column = "crossing_ref", type = "text" },
    { column = "buffer_marking", type = "text" },
    { column = "kerb_extension", type = "text" },
    { column = "signal_direction", type = "text" },
    geometry("point"),
}, { schema = SCHEMA })

-- Wendekreise und Wendeschleifen am Ende einer Straße.
local turning_place = osm2pgsql.define_node_table("turning_place", {
    { column = "kind", type = "text", not_null = true },
    geometry("point"),
}, { schema = SCHEMA })

-- Haltestellen: kind ist bus, tram oder sign (Zeichen 224 ohne Haltestellen-Tag).
local stop = osm2pgsql.define_node_table("stop", {
    { column = "kind", type = "text", not_null = true },
    geometry("point"),
}, { schema = SCHEMA })

local platform = osm2pgsql.define_way_table("platform", {
    geometry("geometry"),
}, { schema = SCHEMA })

-- Wege mit separaten Parkflächen, die nicht ausgewertet werden, etwa Feldwege. Nur damit die
-- Flächen dort nicht als „ohne Straße“ gemeldet werden.
local unrated_way = osm2pgsql.define_way_table("unrated_way", {
    geometry("linestring"),
}, { schema = SCHEMA })

-- Feldwege, Feuerwehrzufahrten und Gehwege mit Freigabe für Kfz, nur zum Freihalten der Einfahrt.
local entry = osm2pgsql.define_way_table("entry", {
    { column = "width_m", type = "real" },
    geometry("linestring"),
}, { schema = SCHEMA })

local obstacle = osm2pgsql.define_table({
    name = "obstacle",
    schema = SCHEMA,
    ids = { type = "any", type_column = "osm_type", id_column = "osm_id" },
    columns = {
        { column = "kind", type = "text", not_null = true },
        { column = "is_marked", type = "bool", not_null = true },
        { column = "capacity", type = "integer" },
        geometry("geometry"),
    },
})

-- Carsharing-Stationen, nur für die Meldung fehlender Stellplätze (ADR 0019).
local car_sharing = osm2pgsql.define_table({
    name = "car_sharing",
    schema = SCHEMA,
    ids = { type = "any", type_column = "osm_type", id_column = "osm_id" },
    columns = { geometry("geometry") },
})

-- Ladesäulen für Autos, als Punkt erfasst (ADR 0022).
local charging_station = osm2pgsql.define_node_table("charging_station", {
    { column = "capacity", type = "integer" },
    geometry("point"),
}, { schema = SCHEMA })

local function insert_car_sharing(tags, geom)
    if tags.amenity == "car_sharing" and not geom:is_null() then
        car_sharing:insert({ geom = geom })
    end
end

local function insert_obstacle(tags, geom)
    local found = obstacles.parse(tags)
    if found and not geom:is_null() then
        found.geom = geom
        obstacle:insert(found)
    end
end

-- Bahnsteige von U-Bahn und Eisenbahn zeigen nicht, auf welcher Straßenseite ein Bus oder eine
-- Straßenbahn hält. Oft liegen sie genau unter oder über der Haltestelle.
local function is_street_platform(tags)
    if tags.public_transport ~= "platform" and tags.highway ~= "platform" then
        return false
    end
    if tags.highway == "platform" or tags.bus == "yes" or tags.tram == "yes" then
        return true
    end
    local is_rail = tags.subway == "yes" or tags.train == "yes" or tags.light_rail == "yes"
    local is_below = (tags.layer or ""):find("^%-") or (tags.level or ""):find("^%-")
        or tags.location == "underground" or tags.tunnel == "yes"
    return not is_rail and not is_below
end

local function stop_kind(tags)
    if tags.highway == "bus_stop" then
        return "bus"
    elseif tags.railway == "tram_stop" then
        return "tram"
    elseif (tags.traffic_sign or ""):find("DE:224%f[%D]") then
        return "sign"
    end
    return nil
end

-- Listen als Array-Literal, wie PostgreSQL es liest.
local function with_arrays(row)
    for _, column in ipairs({ "restrictions", "restrictions_temporary" }) do
        row[column] = row[column] and "{" .. table.concat(row[column], ",") .. "}"
    end
    return row
end

local function insert_issues(issues)
    for _, issue in ipairs(issues) do
        tag_issue:insert(issue)
    end
end

local function insert_area(tags, geom, is_point)
    local area, issues = parking.parse_area(tags, is_point)
    if area and not geom:is_null() then
        area.geom = geom
        parking_area:insert(with_arrays(area))
        insert_issues(issues)
    end
end

local function insert_lot(tags, geom)
    local lot = parking.parse_lot(tags)
    if lot and not geom:is_null() then
        lot.geom = geom
        parking_lot:insert(with_arrays(lot))
    end
end

function osm2pgsql.process_node(object)
    local tags = object.tags
    insert_area(tags, object:as_point(), true)
    insert_lot(tags, object:as_point())
    local entrance = parking.parse_entrance(tags)
    if entrance then
        entrance.geom = object:as_point()
        parking_entrance:insert(entrance)
    end
    insert_obstacle(tags, object:as_point())
    insert_car_sharing(tags, object:as_point())
    local charging = parking.parse_charging(tags)
    if charging then
        charging.geom = object:as_point()
        charging_station:insert(charging)
    end
    local kind = stop_kind(tags)
    if kind then
        stop:insert({ kind = kind, geom = object:as_point() })
    end
    if tags.highway == "turning_circle" or tags.highway == "turning_loop" then
        turning_place:insert({ kind = tags.highway, geom = object:as_point() })
    end
    if tags.highway ~= "crossing" and tags.highway ~= "traffic_signals" then
        return
    end
    crossing:insert({
        highway = tags.highway,
        crossing = tags.crossing,
        crossing_ref = tags.crossing_ref,
        buffer_marking = tags["crossing:buffer_marking"],
        kerb_extension = tags["crossing:kerb_extension"],
        signal_direction = tags["traffic_signals:direction"],
        geom = object:as_point(),
    })
end

function osm2pgsql.process_relation(object)
    local tags = object.tags
    if tags.type == "multipolygon" then
        insert_area(tags, object:as_multipolygon())
        insert_lot(tags, object:as_multipolygon())
        insert_obstacle(tags, object:as_multipolygon())
        insert_car_sharing(tags, object:as_multipolygon())
    elseif tags.boundary == "administrative" then
        local geom = object:as_multipolygon()
        if not geom:is_null() then
            boundary:insert({ name = tags.name, admin_level = tags.admin_level, geom = geom })
        end
    end
end

function osm2pgsql.process_way(object)
    local tags = object.tags
    if object.is_closed then
        insert_area(tags, object:as_polygon())
        insert_lot(tags, object:as_polygon())
        insert_car_sharing(tags, object:as_polygon())
    end
    insert_obstacle(tags, object.is_closed and object:as_polygon() or object:as_linestring())

    if is_street_platform(tags) then
        local geom = object.is_closed and object:as_polygon() or object:as_linestring()
        if not geom:is_null() then
            platform:insert({ geom = geom })
        end
    end

    -- Baustellen zählen nur, wenn dort eine Straße entsteht, nicht etwa ein Gehweg.
    local under_construction = tags.highway == "construction"
    local highway = under_construction and tags.construction or tags.highway
    if not ROAD_TYPES[highway] or tags.area == "yes" then
        if entries.is_entry(tags) then
            entry:insert({ width_m = units.to_meters(tags.width), geom = object:as_linestring() })
        end
        for _, side in ipairs({ "both", "left", "right" }) do
            if highway and tags["parking:" .. side] == "separate" then
                unrated_way:insert({ geom = object:as_linestring() })
                break
            end
        end
        return
    end

    local has_track_left, has_track_right = cycleways.tracks(tags)
    road:insert({
        highway = highway,
        under_construction = under_construction,
        service = tags.service,
        name = tags.name,
        oneway = tags.oneway,
        operator_type = tags["operator:type"],
        surface = tags.surface,
        width_m = units.to_meters(tags["width:carriageway"])
            or units.to_meters(tags.width)
            or units.to_meters(tags.est_width),
        has_track_left = has_track_left,
        has_track_right = has_track_right,
        geom = object:as_linestring(),
    })

    local sides, issues = parking.parse(tags)
    for _, side in ipairs(sides) do
        parking_side:insert(with_arrays(side))
    end
    insert_issues(issues)
end
