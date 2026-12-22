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

local road = osm2pgsql.define_way_table("road", {
    { column = "highway", type = "text", not_null = true },
    { column = "service", type = "text" },
    { column = "name", type = "text" },
    { column = "oneway", type = "text" },
    { column = "operator_type", type = "text" },
    { column = "surface", type = "text" },
    { column = "width_m", type = "real" },
    { column = "geom", type = "linestring", projection = 4326, not_null = true },
}, { schema = SCHEMA })

local parking_side = osm2pgsql.define_way_table("parking_side", {
    { column = "side", type = "text", not_null = true },
    { column = "status", type = "text", not_null = true },
    { column = "position", type = "text" },
    { column = "orientation", type = "text" },
    { column = "capacity", type = "integer" },
    { column = "fee", type = "text" },
    { column = "fee_conditional", type = "text" },
    { column = "access", type = "text" },
    { column = "zone", type = "text" },
    { column = "maxstay", type = "text" },
    { column = "restriction", type = "text" },
    { column = "restriction_conditional", type = "text" },
}, { schema = SCHEMA })

local tag_issue = osm2pgsql.define_way_table("tag_issue", {
    { column = "side", type = "text", not_null = true },
    { column = "code", type = "text", not_null = true },
    { column = "detail", type = "text", not_null = true },
}, { schema = SCHEMA })

local crossing = osm2pgsql.define_node_table("crossing", {
    { column = "highway", type = "text", not_null = true },
    { column = "crossing", type = "text" },
    { column = "crossing_ref", type = "text" },
    { column = "buffer_marking", type = "text" },
    { column = "kerb_extension", type = "text" },
    { column = "signal_direction", type = "text" },
    { column = "geom", type = "point", projection = 4326, not_null = true },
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

function osm2pgsql.process_way(object)
    local tags = object.tags
    if not ROAD_TYPES[tags.highway] or tags.area == "yes" then
        return
    end

    road:insert({
        highway = tags.highway,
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
    for _, issue in ipairs(issues) do
        tag_issue:insert(issue)
    end
end
