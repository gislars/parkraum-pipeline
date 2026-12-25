-- Erkennt Hindernisse im Parkstreifen. Größen und Abstände stehen in parameters.toml.
local units = require("units")

local obstacles = {}

local TWO_WHEELERS = { bicycle_parking = true, motorcycle_parking = true, bicycle_rental = true }
local OTHER_FACILITIES = { small_electric_vehicle_parking = true, mobility_hub = true }
local LANE_POSITIONS = { lane = true, street_side = true, shoulder = true, kerb_extension = true }

-- Reihenfolge zählt: Der erste Treffer bestimmt die Art.
local KINDS = {
    { "amenity", "small_electric_vehicle_parking" },
    { "amenity", "mobility_hub" },
    { "amenity", "loading_ramp" },
    { "amenity", "recycling" },
    { "leisure", "parklet" },
    { "leisure", "outdoor_seating", "parklet" },
    { "highway", "traffic_sign" },
    { "barrier", "barrier_board" },
    { "barrier", "bollard" },
    { "barrier", "collision_protection" },
    { "man_made", "street_cabinet" },
    { "natural", "tree" },
    { "highway", "street_lamp" },
}

local function kind_of(tags)
    if TWO_WHEELERS[tags.amenity] then
        return "two_wheeler"
    end
    for _, entry in ipairs(KINDS) do
        if tags[entry[1]] == entry[2] then
            return entry[3] or entry[2]
        end
    end
    return tags.advertising and "advertising" or "default"
end

-- Abstellanlagen und Mobilitätsstationen gibt es auch auf dem Gehweg;
-- nur diese Positionen belegen Parkraum.
local function is_in_lane(tags)
    local amenity = tags.amenity
    if not TWO_WHEELERS[amenity] and not OTHER_FACILITIES[amenity] then
        return false
    end
    local position = tags[amenity .. ":position"] or tags.position
        or (amenity == "motorcycle_parking" and tags.parking) or ""
    for value in position:gmatch("[^;%s]+") do
        if LANE_POSITIONS[value] then
            return true
        end
    end
    return false
end

--- Liefert Art und Anzahl der Plätze eines Hindernisses, sonst nil.
function obstacles.parse(tags)
    local mark = tags["obstacle:parking"]
    if mark == "no" or tags.amenity == "parking" then
        return nil
    end
    local is_marked = mark == "yes" or tags.amenity == "loading_ramp"
    if not (
        is_marked
        or is_in_lane(tags)
        or tags.leisure == "parklet"
        or tags.outdoor_seating == "parklet"
        or tags["area:highway"] == "prohibited"
    ) then
        return nil
    end
    return {
        kind = kind_of(tags),
        is_marked = is_marked,
        capacity = units.to_count(tags.capacity),
    }
end

return obstacles
