-- Liest Längenangaben aus OSM-Tags und liefert Meter.
local units = {}

local FACTORS = { [""] = 1, m = 1, cm = 0.01, ft = 0.3048 }

function units.to_meters(value)
    if value == nil then
        return nil
    end
    local number, unit = tostring(value):match("^%s*(%d+%.?%d*)%s*(%a*)%s*$")
    local factor = FACTORS[unit]
    if number == nil or factor == nil then
        return nil
    end
    local meters = tonumber(number) * factor
    if meters <= 0 then
        return nil
    end
    return meters
end

function units.to_count(value)
    if value == nil then
        return nil
    end
    -- Höchstens fünf Ziffern: größere Werte sind Tippfehler.
    local digits = tostring(value):match("^%s*(%d%d?%d?%d?%d?)%s*$")
    return digits and tonumber(digits)
end

return units
