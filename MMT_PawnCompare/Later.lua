-- MMT Pawn Compare: a Baganator category "Later upgrades" (M.db.laterCategory, off by default).
--
-- Gear in this character's bags that it can't wear yet - its required level is above the
-- character's, or it is mail / plate before level 40 for the classes that learn it then -
-- but that is an upgrade for one of this character's Pawn scales (any scale, against what
-- it is compared against: worn gear or the set chosen in Equipment Sets) goes into the
-- category. Once the character can wear it, it leaves the category again.
--
-- Baganator has no API to put items into a category, so this works like Quality of
-- life's "MMT Role Items": the category is made once through Baganator's own import
-- (Baganator.API.ImportString), and its list of added items
-- (BAGANATOR_CONFIG.Profiles[<profile>].category_modifications[<category>].addedItems
-- ["i:<itemID>"]) is kept to exactly the later upgrades of this character; then
-- Baganator's public refresh functions redraw the bags. Items put into the category by
-- hand are taken out again on the next check.

local _, mod = ...
local MMT = MMT
local M = mod.M

local CATEGORY = "Later upgrades"
local SOURCE = "mmt_laterupgrades"
local LATE_GAIN = 0.05   -- a gain below this is no upgrade

local later = { checks = 0, items = 0, waiting = 0 }
mod.later = later

local function Api() return rawget(_G, "Baganator") and Baganator.API or nil end

function mod.BaganatorLoaded()
    return Api() ~= nil
end

local function Profile()
    local cfg = rawget(_G, "BAGANATOR_CONFIG")
    local name = rawget(_G, "BAGANATOR_CURRENT_PROFILE")
    local p = type(cfg) == "table" and type(cfg.Profiles) == "table" and cfg.Profiles[name]
    return type(p) == "table" and p or nil
end

local function CategorySrc(p)
    for src, c in pairs(type(p.custom_categories) == "table" and p.custom_categories or {}) do
        if type(c) == "table" and c.name == CATEGORY then return src end
    end
end

local function Refresh()
    local api = Api()
    if not api then return end
    if api.RequestLayoutUpdate then pcall(api.RequestLayoutUpdate) end
    if api.RequestItemButtonsRefresh then pcall(api.RequestItemButtonsRefresh) end
end

-- the category, made through Baganator's own import (as its "Export categories" builds it)
local function MakeCategory()
    local api, E = Api(), C_EncodingUtil
    if not (api and api.ImportString and E and E.SerializeCBOR and E.CompressString and E.EncodeBase64) then return false end
    local export = { version = 3, addon = "Baganator", kind = "categories",
        categories = { { name = CATEGORY, search = "", source = SOURCE } },
        modifications = { { source = SOURCE } } }
    local ok, s = pcall(function() return "BGR!1!" .. E.EncodeBase64(E.CompressString(E.SerializeCBOR(export))) end)
    if not ok then return false end
    later.made = (later.made or 0) + 1
    return pcall(api.ImportString, s, CATEGORY)
end

---------------------------------------------------------------------------
-- Which items
---------------------------------------------------------------------------
local function MinLevel(link)
    local info = (C_Item and C_Item.GetItemInfo) or GetItemInfo
    if not info then return nil end
    return tonumber((select(5, info(link))))
end

-- why the character can't wear it yet (nil: it can, or the item isn't loaded: false)
local function NotYet(link)
    local me = MMT.PlayerFull()
    local need = MinLevel(link)
    if need == nil then return false end
    local lvl = UnitLevel("player") or 0
    if need > lvl then return ("needs level %d"):format(need) end
    local ok, why = mod.CanWearNow(me, link)
    if not ok then return why end
    return nil
end

-- true: a later upgrade for this character; false: not; nil: can't tell yet (not loaded)
function mod.IsLaterUpgrade(link)
    local loc = mod.EquipLoc(link)
    if not (loc and mod.SLOTS[loc]) then return false end
    local me = MMT.PlayerFull()
    if not me or not mod.CanUse(me, link) then return false end
    local why = NotYet(link)
    if why == false then return nil end
    if not why then return false end
    local rec = mod.ScalesOf(me)
    if not rec or #rec.scales == 0 then return false end
    local stats = mod.ItemStats(link)
    if not stats then return nil end
    -- every scale of the character (not only the first one shown), against its comparison
    local comps = mod.Comparisons(me, rec, true)
    local loading = false
    for _, c in ipairs(comps) do
        for _, scale in ipairs(c.scales) do
            if not mod.SpecSkips(scale, link) then
                local gain = mod.Gain(me, loc, stats, scale, c.set)
                if gain == "loading" then loading = true
                elseif type(gain) == "number" and gain > LATE_GAIN then return true end
            end
        end
    end
    if loading then return nil end
    return false
end

local function BagLinks()
    local link = (C_Container and C_Container.GetContainerItemLink) or GetContainerItemLink
    local num = (C_Container and C_Container.GetContainerNumSlots) or GetContainerNumSlots
    local t = {}
    if not (link and num) then return t end
    for bag = 0, NUM_BAG_SLOTS or 4 do
        for slot = 1, num(bag) or 0 do
            local l = link(bag, slot)
            if l then t[#t + 1] = l end
        end
    end
    return t
end

---------------------------------------------------------------------------
-- Keeping the category
---------------------------------------------------------------------------
local Schedule

-- one pass: true when the category changed
function mod.LaterSync()
    if not (M.enabled and M.db.laterCategory and Api()) then return false end
    local p = Profile()
    if not p then return false end
    later.checks = later.checks + 1
    local want, waiting = {}, 0
    for _, link in ipairs(BagLinks()) do
        local id = tonumber(link:match("item:(%d+)"))
        local yes = id and mod.IsLaterUpgrade(link)
        if yes then want[id] = true elseif yes == nil and id then waiting = waiting + 1 end
    end
    later.waiting = waiting
    if waiting > 0 then Schedule(5) end   -- items still loading: look again
    local src = CategorySrc(p)
    if not src then
        if not next(want) then return false end   -- made the first time it has something to show
        MakeCategory()
        p = Profile()
        src = p and CategorySrc(p)
        if not src then later.lastSkip = "Baganator didn't make the category"; return false end
    end
    local mods = p.category_modifications
    if type(mods) ~= "table" then mods = {}; p.category_modifications = mods end
    local m = mods[src]
    if type(m) ~= "table" then m = {}; mods[src] = m end
    if type(m.addedItems) ~= "table" then m.addedItems = {} end
    local changed, n = false, 0
    for k in pairs(m.addedItems) do
        local id = tonumber(tostring(k):match("^i:(%d+)$"))
        if not (id and want[id]) then m.addedItems[k] = nil; changed = true end
    end
    for id in pairs(want) do
        n = n + 1
        local k = "i:" .. id
        if not m.addedItems[k] then
            -- out of a category it was put into by hand, so it shows in ours
            for other, om in pairs(mods) do
                if other ~= src and type(om) == "table" and type(om.addedItems) == "table" then om.addedItems[k] = nil end
            end
            m.addedItems[k] = true
            changed = true
        end
    end
    later.items = n
    if changed then Refresh() end
    return changed
end

-- the option was switched off: the category is emptied (the category itself stays)
function mod.LaterClear()
    local p = Profile()
    local src = p and CategorySrc(p)
    local m = src and type(p.category_modifications) == "table" and p.category_modifications[src]
    if type(m) == "table" and type(m.addedItems) == "table" and next(m.addedItems) then
        m.addedItems = {}
        Refresh()
    end
    later.items = 0
end

local pending = false
function Schedule(delay)
    if pending then return end
    pending = true
    C_Timer.After(delay or 1, function()
        pending = false
        local ok, err = pcall(mod.LaterSync)
        if not ok then later.lastError = tostring(err) end
    end)
end
mod.LaterSchedule = Schedule

for _, e in ipairs({ "BAG_UPDATE_DELAYED", "PLAYER_LEVEL_UP", "PLAYER_EQUIPMENT_CHANGED", "PLAYER_ENTERING_WORLD", "EQUIPMENT_SETS_CHANGED" }) do
    M:On(e, function() if M.db.laterCategory then Schedule(1) end end)
end
M:Listen("PAWN_SCALES_CHANGED", function() if M.db.laterCategory then Schedule(1) end end)

-- "/mmtpc later": a check now, and for every bag item this character can't wear yet, why it
-- is or isn't a later upgrade
function mod.LaterReport()
    local p = Profile()
    local src = p and CategorySrc(p)
    MMT.Print("Pawn Compare: Later upgrades %s, Baganator %s, category %s.",
        M.db.laterCategory and "|cff55ff55on|r" or "|cffff5555off|r (Tooltips and Scales tab)",
        Api() and "found" or "|cffff5555not loaded|r", src and "made" or "not made yet")
    if M.db.laterCategory then pcall(mod.LaterSync) end
    local me = MMT.PlayerFull()
    local rec = me and mod.ScalesOf(me)
    if not rec or #rec.scales == 0 then MMT.Print("  No Pawn scales stored for this character yet.") end
    local n = 0
    for _, link in ipairs(BagLinks()) do
        local loc = mod.EquipLoc(link)
        if loc and mod.SLOTS[loc] then
            local why = NotYet(link)
            if why ~= nil then
                n = n + 1
                local yes = mod.IsLaterUpgrade(link)
                local res
                if why == false or yes == nil then res = "still loading"
                elseif yes then res = "|cff55ff55later upgrade|r"
                elseif not mod.CanUse(me, link) then res = "class can't use it"
                else res = "no upgrade for any scale" end
                MMT.Print("  %s: %s - %s", link, why == false and "?" or why, res)
            end
        end
    end
    if n == 0 then MMT.Print("  No gear in the bags that this character can't wear yet (level %d).", UnitLevel("player") or 0) end
    MMT.Print("  In the category: %d item(s).", later.items)
end
