-- osm2pgsql-Flex-Style: legt nur Rohdaten ab, gerechnet wird in SQL.
package.path = osm2pgsql.config_dir .. "/?.lua;" .. package.path

local parking = require("parking")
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
    geometry("linestring"),
}, { schema = SCHEMA })

local parking_side = osm2pgsql.define_way_table("parking_side", {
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
}, { schema = SCHEMA })

-- area_id ist die Way-ID oder die negative Relations-ID.
local parking_area = osm2pgsql.define_area_table("parking_area", {
    { column = "position", type = "text", not_null = true },
    { column = "location", type = "text" },
    { column = "orientation", type = "text" },
    { column = "capacity", type = "integer" },
    { column = "disabled", type = "text" },
    { column = "is_taxi_rank", type = "bool", not_null = true },
    { column = "fee", type = "text" },
    { column = "fee_conditional", type = "text" },
    { column = "access", type = "text" },
    { column = "zone", type = "text" },
    { column = "maxstay", type = "text" },
    { column = "restriction", type = "text" },
    { column = "restriction_conditional", type = "text" },
    geometry("geometry"),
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

function osm2pgsql.process_node(object)
    local tags = object.tags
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

local function insert_issues(issues)
    for _, issue in ipairs(issues) do
        tag_issue:insert(issue)
    end
end

local function insert_area(tags, geom)
    local area, issues = parking.parse_area(tags)
    if area and not geom:is_null() then
        area.geom = geom
        parking_area:insert(area)
        insert_issues(issues)
    end
end

function osm2pgsql.process_relation(object)
    local tags = object.tags
    if tags.type == "multipolygon" then
        insert_area(tags, object:as_multipolygon())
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
    end

    -- Baustellen zählen nur, wenn dort eine Straße entsteht, nicht etwa ein Gehweg.
    local under_construction = tags.highway == "construction"
    local highway = under_construction and tags.construction or tags.highway
    if not ROAD_TYPES[highway] or tags.area == "yes" then
        return
    end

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
        geom = object:as_linestring(),
    })

    local sides, issues = parking.parse(tags)
    for _, side in ipairs(sides) do
        parking_side:insert(side)
    end
    insert_issues(issues)
end
