-- Teilt Parkregeln in Klassen ein (ADR 0014). Gleich für Straßenseiten und Parkflächen.
-- `read(name)` liefert den Wert eines Tags ohne parking:<side>.
local conditions = {}

-- access-Werte, mit denen grundsätzlich jeder parken darf.
local OPEN = { yes = true, designated = true, permissive = true, destination = true }

local NO_ZONE = { [""] = true, no = true, none = true }

-- private=* nennt den Kreis der Berechtigten.
local PRIVATE_GROUPS = { residents = true, employees = true, commercial = true }

-- Fahrzeuge, für die ein sonst gesperrter Platz freigegeben sein kann. Behinderte,
-- Taxis und Carsharing haben eigene Klassen.
local VEHICLES = {
    "motorcar", "motorcycle", "motorhome", "goods", "hgv", "bus", "tourist_bus", "emergency",
}

local RESTRICTIONS = {
    loading_only = "loading", loading = "loading", charging_only = "charging",
    no_parking = "no_parking", no_standing = "no_standing", no_stopping = "no_stopping",
}

-- Feste Reihenfolge, damit gleiche Regeln immer gleich aussehen.
local ORDER = {
    "loading", "charging", "disabled", "disabled_private", "taxi", "car_sharing",
    "time_limited", "vehicle_restriction", "access_restriction",
    "no_parking", "no_standing", "no_stopping",
}

-- Die Werte eines Tags wie "no @ (Mo-Fr 08:00-18:00); yes @ (Su)" als Menge {no, yes}.
local function timed_values(text)
    local found = {}
    text = (text or ""):lower()
    for value in text:gmatch("([%a_]+)%s*@") do
        found[value] = true
    end
    if not text:find("@", 1, true) and text:match("^[%a_]+") then
        found[text:match("^[%a_]+")] = true  -- das @ fehlt manchmal
    end
    return found
end

local function is_free_for(value)
    return value == "yes" or value == "designated"
end

local function is_timed_duration(text)
    text = ";" .. (text or "")
    return text:find(";%s*%d[^@;(]*@") ~= nil
end

local function add_restrictions(target, values)
    for value in pairs(values) do
        if RESTRICTIONS[value] then
            target[RESTRICTIONS[value]] = true
        end
    end
end

local function in_order(set)
    local list = {}
    for _, name in ipairs(ORDER) do
        if set[name] then
            table.insert(list, name)
        end
    end
    return list
end

-- Ob eine Klasse schon erklärt, für wen der Platz gedacht ist. Höchstparkdauer und Fahrzeugart
-- tun das nicht.
local function names_users(set)
    for _, name in ipairs(in_order(set)) do
        if name ~= "time_limited" and name ~= "vehicle_restriction" then
            return true
        end
    end
    return false
end

local function has_vehicle(read, suffix, matches)
    for _, vehicle in ipairs(VEHICLES) do
        if matches(read(vehicle .. suffix)) then
            return true
        end
    end
    return false
end

local function management(read, has_zone)
    local fee = read("fee")
    local is_charged = fee == "yes" or timed_values(read("fee:conditional")).yes == true
    if is_charged then
        return has_zone and "mixed" or "paid"
    elseif has_zone and (read("access") == "private" or read("private") == "residents") then
        return "residents"
    elseif fee == "no" and not has_zone then
        return "free"
    end
    return "unknown"
end

-- parking_space=disabled sagt dasselbe wie disabled=designated, wenn nichts anderes dasteht.
local function disabled_value(read)
    local value = read("disabled")
    if value == nil and read("disabled:conditional") == nil
        and read("parking_space") == "disabled" then
        return "designated"
    end
    return value
end

local function permanent(read, base)
    local set, access = {}, read("access")
    local restriction = read("restriction") or ""
    if not restriction:find("@", 1, true) then
        local values = {}
        for value in restriction:gmatch("[%a_]+") do
            values[value] = true
        end
        add_restrictions(set, values)
    end

    if read("parking_space") == "charging" then
        set.charging = true
    end

    local disabled = disabled_value(read)
    set.disabled = disabled == "designated" or (disabled == "yes" and access == "no")
    set.disabled_private = disabled == "private"
    set.taxi = read("taxi") == "designated"
    set.car_sharing = read("car_sharing") == "designated"
    set.vehicle_restriction = access == "no" and has_vehicle(read, "", is_free_for)

    local maxstay = read("maxstay") or ""
    set.time_limited = maxstay:find("^%d") ~= nil and not maxstay:find("@", 1, true)

    -- Gesperrt und nur für andere Fahrzeuge als Pkw frei, zum Beispiel für die Feuerwehr,
    -- steht ein Platz nicht allen offen. parking_rule nennt ihn dann reserved.
    local is_for_cars = access == "no" and is_free_for(read("motorcar"))
    set.access_restriction = access ~= nil and not OPEN[access] and base ~= "residents"
        and not is_for_cars and not names_users(set)
    return set
end

local function temporary(read, has_zone)
    local set = {}
    add_restrictions(set, timed_values(read("restriction:conditional")))
    local restriction = read("restriction") or ""
    if restriction:find("@", 1, true) then
        add_restrictions(set, timed_values(restriction))
    end

    local access = timed_values(read("access:conditional"))
    add_restrictions(set, access)
    local disabled = timed_values(read("disabled:conditional"))
    set.disabled = disabled.designated or (disabled.yes and access.no)
    set.disabled_private = disabled.private
    set.taxi = timed_values(read("taxi:conditional")).designated
    set.car_sharing = timed_values(read("car_sharing:conditional")).designated
    set.time_limited = is_timed_duration(read("maxstay:conditional"))
        or is_timed_duration(read("maxstay"))
    set.vehicle_restriction = access.no and (
        has_vehicle(read, "", is_free_for)
        or has_vehicle(read, ":conditional", function(text)
            local values = timed_values(text)
            return values.designated or values.yes
        end)
    )

    local is_restricted = access.no or access.customers or access.permit
        or (access.private and not has_zone)
    set.access_restriction = is_restricted and next(in_order(set)) == nil
    return set
end

local function access_type(read, operator_type, is_off_street)
    local access = read("access")
    if access == nil then
        return (is_off_street or operator_type == "private") and "other" or "public"
    elseif OPEN[access] then
        return "public"
    elseif access == "customers" or read("motorcar") == "customers" then
        return "customers"
    elseif access == "private" then
        local group = read("private")
        return PRIVATE_GROUPS[group] and group or "private"
    elseif access == "no" and (
        has_vehicle(read, "", is_free_for)
        or is_free_for(disabled_value(read)) or read("disabled") == "private"
        or read("car_sharing") == "designated"
    ) then
        return "public"
    end
    return "other"
end

--- Ob ein mit access=no gesperrter Platz für bestimmte Pkw freigegeben ist.
function conditions.is_open_for_cars(read)
    local motorcar, disabled = read("motorcar"), read("disabled")
    return is_free_for(motorcar) or motorcar == "private" or motorcar == "customers"
        or is_free_for(disabled) or disabled == "private"
        or read("car_sharing") == "designated"
end

--- Liefert Bewirtschaftung, dauerhafte und zeitweise Einschränkungen und Zugang.
--- Abseits der Straße gilt ein Platz ohne access nicht als öffentlich.
function conditions.classify(read, operator_type, is_off_street)
    local has_zone = not NO_ZONE[read("zone") or ""]
    local base = management(read, has_zone)
    return {
        management = base,
        restrictions = in_order(permanent(read, base)),
        restrictions_temporary = in_order(temporary(read, has_zone)),
        access_type = access_type(read, operator_type, is_off_street),
    }
end

return conditions
