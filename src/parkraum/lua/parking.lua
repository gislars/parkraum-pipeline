-- Wertet das Tagging-Schema parking:<side>=* für beide Straßenseiten aus.
-- Reine Logik ohne osm2pgsql, damit sie einzeln testbar bleibt.
local conditions = require("conditions")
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

-- Arten von Parkplätzen abseits der Straße, nach parking=* und building=*.
local LOT_KINDS = {
    surface = "surface", underground = "underground", rooftop = "rooftop",
    ["multi-storey"] = "multi_storey",
    garage = "garage", garages = "garage", garage_boxes = "garage",
    carport = "carport", carports = "carport",
}
local LOT_BUILDINGS = {
    garage = "garage", garages = "garage", carport = "carport", parking = "multi_storey",
}

local PROHIBITIONS = { no_parking = true, no_standing = true, no_stopping = true }

-- Attribute, die unverändert übernommen werden: Spalte -> Tag-Endung
local PLAIN_ATTRIBUTES = {
    fee = "fee",
    fee_conditional = "fee:conditional",
    access = "access",
    zone = "zone",
    access_conditional = "access:conditional",
    maxstay = "maxstay",
    maxstay_conditional = "maxstay:conditional",
    disabled = "disabled",
    restriction = "restriction",
    restriction_conditional = "restriction:conditional",
}

local function side_reader(tags, side, issues)
    -- Ein Tag der Seite geht vor. Gemeldet wird nur, wenn sich `parking:*` selbst widerspricht:
    -- Eine andere Gebühr oder Ausrichtung auf einer Seite ist eine übliche Ausnahme.
    local is_reported = false
    return function(suffix)
        local ending = suffix and (":" .. suffix) or ""
        local own = tags["parking:" .. side .. ending]
        local both = tags["parking:both" .. ending]
        if suffix == nil and own ~= nil and both ~= nil and own ~= both and not is_reported then
            is_reported = true
            table.insert(issues, {
                side = side,
                code = "side_and_both",
                detail = "parking:" .. side .. "=" .. own
                    .. " widerspricht parking:both=" .. both,
            })
        end
        return own or both
    end
end

-- Liest Ausrichtung und Kapazität, gleich für Straßenseiten und Parkflächen.
local function read_shape(result, position, read, issues)
    local orientation = read("orientation")
    local capacity = read("capacity")
    result.capacity = units.to_count(capacity)
    if ORIENTATIONS[orientation] then
        result.orientation = orientation
    elseif orientation == nil and DEFAULTS_TO_PARALLEL[position] then
        result.orientation = "parallel"
        -- Mit eigener Kapazität oder im Parkverbot ändert die Ausrichtung keine Stellplatzzahl.
        if result.capacity == nil and result.status ~= "no_parking" then
            table.insert(issues, {
                side = result.side,
                code = "orientation_assumed",
                detail = "orientation fehlt, parallel angenommen",
            })
        end
    elseif result.status ~= "no_parking" then
        table.insert(issues, {
            side = result.side,
            code = "orientation_unusable",
            detail = "orientation=" .. tostring(orientation) .. " ist nicht auswertbar",
        })
    end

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
        or (read("access") == "no" and not conditions.is_open_for_cars(read))
        or read("taxi") == "designated"
        or read("restriction:taxi") ~= nil
        or PROHIBITIONS[read("restriction")] == true
end

local function add_conditions(result, read, operator_type, is_off_street)
    for column, value in pairs(conditions.classify(read, operator_type, is_off_street)) do
        result[column] = value
    end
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
    add_conditions(result, read, read("operator:type") or tags["operator:type"])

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
    -- Zu eng für beide Seiten zugleich: Es wird mal links, mal rechts geparkt (ADR 0017).
    local is_staggered = tags["parking:both:staggered"] == "yes" and #sides == #SIDES
    for _, side in ipairs(sides) do
        is_staggered = is_staggered and side.status == "parking"
    end
    for _, side in ipairs(sides) do
        side.is_staggered = is_staggered
    end
    return sides, issues
end

-- Tiefgaragen und andere Ebenen unter dem Gelände. `layer` allein genügt nicht: Das hat auch eine
-- Straße in einer Unterführung.
local function is_underground(tags)
    return tags.location == "underground" or (tags.level or ""):find("^%-") ~= nil
end

--- Liefert die Attribute einer Parkfläche oder eines Stellplatzes an der Straße, sonst nil.
function parking.parse_area(tags, is_point)
    local position = tags.parking
    local is_space = tags.amenity == "parking_space"
    if not (tags.amenity == "parking" or is_space) or not AREA_POSITIONS[position] then
        return nil, {}
    elseif is_point and tags.natural == "tree" then
        return nil, {}  -- Bäume tragen manchmal die Tags der Parkbucht, in der sie stehen.
    elseif is_underground(tags) then
        return nil, {}
    end
    local function read(name)
        return tags[name]
    end
    local result, issues = {
        position = position,
        location = tags.location,
        is_taxi_rank = tags.taxi == "designated",
        is_space = is_space,
        street_name = tags["street:name"],
        operator_type = tags["operator:type"],
        est_capacity = units.to_count(tags.est_capacity),
    }, {}
    for column, name in pairs(PLAIN_ATTRIBUTES) do
        result[column] = read(name)
    end
    add_conditions(result, read, tags["operator:type"])
    if is_point and tags.orientation == nil then
        -- Bei einem Punkt gilt dann die Ausrichtung des Parkstreifens.
        result.capacity = units.to_count(tags.capacity)
    else
        read_shape(result, position, read, issues)
    end
    return result, issues
end

local function lot_kind(tags)
    local building = LOT_BUILDINGS[tags.building]
    if tags.amenity == "parking_space" then
        return not AREA_POSITIONS[tags.parking] and "space" or nil
    elseif tags.amenity == "parking" then
        if AREA_POSITIONS[tags.parking] then
            return nil
        end
        return LOT_KINDS[tags.parking] or building or "surface"
    end
    return tags.amenity == nil and building or nil
end

--- Liefert einen Parkplatz, eine Garage oder einen Stellplatz abseits der Straße, sonst nil.
function parking.parse_lot(tags)
    local kind = lot_kind(tags)
    if kind == nil then
        return nil
    end
    local function read(name)
        return tags[name]
    end
    local result = {
        kind = kind,
        name = tags.name,
        operator_type = tags["operator:type"],
        levels = units.to_count(tags["building:levels"]),
        capacity = units.to_count(tags.capacity),
        est_capacity = units.to_count(tags.est_capacity),
    }
    for column, name in pairs(PLAIN_ATTRIBUTES) do
        result[column] = read(name)
    end
    add_conditions(result, read, tags["operator:type"], true)
    return result
end

-- Laternen mit Ladepunkt haben selten reservierte Plätze. ubitricity betreibt fast nur solche, oft
-- ohne ein Tag, das die Laterne nennt (ADR 0022).
local function is_street_lamp(tags)
    return tags.highway == "street_lamp" or tags.support == "street_lamp"
        or (tags.operator or tags.brand or ""):lower() == "ubitricity"
end

--- Liefert eine Ladesäule, an der jeder mit dem Auto laden darf, sonst nil.
function parking.parse_charging(tags)
    if tags.amenity ~= "charging_station" or is_street_lamp(tags) then
        return nil
    end
    local function read(name)
        return tags[name]
    end
    local for_cars = tags.motorcar or tags.motor_vehicle
    if conditions.classify(read).access_type ~= "public" or for_cars == "no" then
        return nil
    elseif for_cars == nil then
        -- Ohne Angabe zu Autos ist eine Säule für andere Fahrzeuge nur für diese gedacht.
        for _, vehicle in ipairs({ "bicycle", "scooter", "motorcycle", "boat", "hgv", "bus" }) do
            if tags[vehicle] == "yes" or tags[vehicle] == "designated" then
                return nil
            end
        end
    end
    if tags.indoor == "yes" or (tags.level or ""):find("^%-") then
        return nil
    end
    return { capacity = units.to_count(tags["capacity:motorcar"]) or units.to_count(tags.capacity) }
end

--- Liefert die Einfahrt einer Tiefgarage oder eines Parkhauses, sonst nil.
function parking.parse_entrance(tags)
    if tags.amenity ~= "parking_entrance" then
        return nil
    end
    local function read(name)
        return tags[name]
    end
    return {
        kind = LOT_KINDS[tags.parking],
        capacity = units.to_count(tags.capacity),
        access = tags.access,
        access_type = conditions.classify(read, tags["operator:type"], true).access_type,
    }
end

return parking
