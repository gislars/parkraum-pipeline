-- Baulich angelegte Radwege rechts neben der Fahrbahn (StVO § 12 Absatz 3 Nummer 1).
local cycleways = {}

-- `separate` heißt: als eigene Linie erfasst, das ist fast immer ein baulicher Radweg.
local TRACKS = { track = true, separate = true }
local FORWARD_ONLY = { yes = true, ["true"] = true, ["1"] = true }
local BACKWARD_ONLY = { ["-1"] = true, reverse = true }

local function has_track(tags, side)
    return TRACKS[tags["cycleway:" .. side] or tags["cycleway:both"] or tags.cycleway] or false
end

--- Liefert für links und rechts, ob dort Fahrzeuge mit dem Radweg zu ihrer Rechten fahren.
function cycleways.tracks(tags)
    local forward_only = FORWARD_ONLY[tags.oneway]
        or (tags.oneway == nil and tags.junction == "roundabout")
    return has_track(tags, "left") and not forward_only,
        has_track(tags, "right") and not BACKWARD_ONLY[tags.oneway]
end

return cycleways
