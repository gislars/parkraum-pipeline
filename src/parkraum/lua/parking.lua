-- Wertet das Tagging-Schema parking:<side>=* für beide Straßenseiten aus.
-- Reine Logik ohne osm2pgsql, damit sie einzeln testbar bleibt.
local units = require("units")

local parking = {}

local SIDES = { "left", "right" }

local ORIENTATIONS = { parallel = true, diagonal = true, perpendicular = true }

-- Positionen, bei denen ohne Angabe längs geparkt wird.
local DEFAULTS_TO_PARALLEL = { lane = true, street_side = true }

-- Parkflächen direkt an der Straße, im Gegensatz zu Parkplätzen und Garagen.
local AREA_POSITIONS = {
    lane = true, street_side = true, on_kerb = true, half_on_kerb = true, shoulder = true,
}

local PROHIBITIONS = { no_parking = true, no_standing = true, no_stopping = true }

-- Attribute, die unverändert übernommen werden: Spalte -> Tag-Endung
local PLAIN_ATTRIBUTES = {
    fee = "fee",
    fee_conditional = "fee:conditional",
    access = "access",
    zone = "zone",
    maxstay = "maxstay",
    restriction = "restriction",
    restriction_conditional = "restriction:conditional",
}

local function side_reader(tags, side, issues)
    -- Ein Tag der Seite geht vor; widerspricht parking:both, wird das gemeldet.
    return function(suffix)
        local ending = suffix and (":" .. suffix) or ""
        local own = tags["parking:" .. side .. ending]
        local both = tags["parking:both" .. ending]
        if own ~= nil and both ~= nil and own ~= both then
            table.insert(issues, {
                side = side,
                code = "side_and_both",
                detail = "parking:" .. side .. ending .. "=" .. own
                    .. " widerspricht parking:both" .. ending .. "=" .. both,
            })
        end
        return own or both
    end
end

-- Liest Ausrichtung und Kapazität, gleich für Straßenseiten und Parkflächen.
local function read_shape(result, position, read, issues)
    local orientation = read("orientation")
    if ORIENTATIONS[orientation] then
        result.orientation = orientation
    elseif orientation == nil and DEFAULTS_TO_PARALLEL[position] then
        result.orientation = "parallel"
        table.insert(issues, {
            side = result.side,
            code = "orientation_assumed",
            detail = "orientation fehlt, parallel angenommen",
        })
    else
        table.insert(issues, {
            side = result.side,
            code = "orientation_unusable",
            detail = "orientation=" .. tostring(orientation) .. " ist nicht auswertbar",
        })
    end

    local capacity = read("capacity")
    result.capacity = units.to_count(capacity)
    if capacity ~= nil and result.capacity == nil then
        table.insert(issues, {
            side = result.side,
            code = "capacity_unusable",
            detail = "capacity=" .. capacity .. " ist keine Anzahl",
        })
    end
end

local function is_prohibited(position, read)
    return position == "no"
        or read("access") == "no"
        or read("taxi") == "designated"
        or read("restriction:taxi") ~= nil
        or PROHIBITIONS[read("restriction")] == true
end

local function parse_side(tags, side, issues)
    local read = side_reader(tags, side, issues)
    local position = read(nil)

    -- Separat erfasste Flächen tragen ihre Attribute selbst.
    if position == "separate" then
        return { side = side, status = "separate", position = position }
    end

    local prohibited = is_prohibited(position, read)
    if position == nil and not prohibited then
        return nil
    end

    local result = { side = side, position = position }
    for column, suffix in pairs(PLAIN_ATTRIBUTES) do
        result[column] = read(suffix)
    end

    result.status = prohibited and "no_parking" or "parking"
    if position == nil or position == "no" then
        return result
    end

    -- Auch wo Parken verboten ist, etwa am Taxistand, belegt der Streifen Platz.
    result.strip_width_m = units.to_meters(read("width"))
    read_shape(result, position, read, issues)
    return result
end

--- Liefert die erfassten Straßenseiten und gefundene Tagging-Probleme.
function parking.parse(tags)
    local sides, issues = {}, {}
    for _, side in ipairs(SIDES) do
        local result = parse_side(tags, side, issues)
        if result then
            table.insert(sides, result)
        end
    end
    return sides, issues
end

--- Liefert die Attribute einer straßennahen Parkfläche, sonst nil.
function parking.parse_area(tags)
    local position = tags.parking
    if tags.amenity ~= "parking" or not AREA_POSITIONS[position] then
        return nil, {}
    end
    local function read(name)
        return tags[name]
    end
    local result, issues = {
        position = position,
        location = tags.location,
        disabled = tags.disabled,
        is_taxi_rank = tags.taxi == "designated",
    }, {}
    for column, name in pairs(PLAIN_ATTRIBUTES) do
        result[column] = read(name)
    end
    read_shape(result, position, read, issues)
    return result, issues
end

return parking
