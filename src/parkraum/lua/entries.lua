-- Wege, die keine Straße sind, auf die aber Fahrzeuge einbiegen: Feldwege, Feuerwehrzufahrten und
-- Gehwege mit Freigabe für Kfz.
local entries = {}

local PATHS = { footway = true, path = true, cycleway = true }

local PERMITTED = {
    yes = true, permissive = true, private = true, designated = true, destination = true,
    delivery = true, customers = true, permit = true, agricultural = true, forestry = true,
}

local function is_permitted(value)
    for part in (value or ""):gmatch("[^;%s]+") do
        if PERMITTED[part] then
            return true
        end
    end
    return false
end

function entries.is_entry(tags)
    if tags.area == "yes" or not (PATHS[tags.highway] or tags.highway == "track") then
        return false
    end
    if tags.emergency == "yes" or tags.emergency == "designated" then
        return true
    end
    local vehicles = tags.motorcar or tags.motor_vehicle
    if tags.highway == "track" then
        return (vehicles or tags.vehicle or tags.access) ~= "no"
    end
    return is_permitted(vehicles)
end

return entries
