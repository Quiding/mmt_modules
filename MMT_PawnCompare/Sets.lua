-- MMT Pawn Compare: equipment sets (the game's Equipment Manager, C_EquipmentSet).
--
-- Two choices per character, both empty by default (= compare against what is worn,
-- with the scales as before):
--   M.db.compareSet[teamKey] = set name   upgrade checks (Item Compare's tooltips, the
--                                         team list in the item tooltip, Loot by Upgrade,
--                                         M.TeamUpgrades) measure an item against that
--                                         set's item in the slot, not the worn one. A slot
--                                         the set leaves empty or ignores, or a set item
--                                         that can't be found: the worn item, as before.
--   M.db.setScale[teamKey][set name] = scale name
--                                         the Pawn scale used while comparing against that
--                                         set, or while it is worn (no compareSet).
--
-- The game only tells a character its own sets, so every client shares them like the
-- scales: the heartbeat carries "pcq=<hash>", a member whose hash changed is asked
-- (PCMP_QREQ) once it matters here (a choice is made for them, or the settings page is
-- open), and the sets travel in chunks (PCMP_Q:<id>:<part>:<total>:<data>). Stored
-- account-wide in M.store.sets[teamKey] = { sets = { {name, worn, items = {[slot] = itemString}} }, hash, time }.

local _, mod = ...
local MMT = MMT
local M = mod.M

local CHUNK = 200
local REQUEST_COOLDOWN = 60
local LAST_SLOT = 19

---------------------------------------------------------------------------
-- This character's sets, from the game
---------------------------------------------------------------------------
local function ItemID(link)
    return link and tonumber(link:match("item:(%-?%d+)")) or nil
end

local function ItemString(link)
    return link and link:match("item:([%-%d:]+)") or nil
end

local function ContainerLink(bag, slot)
    local fn = (C_Container and C_Container.GetContainerItemLink) or GetContainerItemLink
    return fn and fn(bag, slot) or nil
end

local function NumSlots(bag)
    local fn = (C_Container and C_Container.GetContainerNumSlots) or GetContainerNumSlots
    return fn and fn(bag) or 0
end

-- the item a set location points at: { isPlayer, isBank, isBags, slot, bag } decoded
-- like Blizzard's EquipmentManager (bit flags), without its Unpack function, whose
-- returns differ between clients
local function LocationLink(location)
    if type(location) ~= "number" or location <= 1 then return nil end   -- -1 missing, 0 empty, 1 ignored
    local player, bank, bags, slot, bag
    if EquipmentManager_GetLocationData then
        local ok, d = pcall(EquipmentManager_GetLocationData, location)
        if not (ok and d) then return nil end
        player, bank, bags, slot, bag = d.isPlayer, d.isBank, d.isBags, d.slot, d.bag
    elseif bit then
        local P = ITEM_INVENTORY_LOCATION_PLAYER or 0x00100000
        local BAGS = ITEM_INVENTORY_LOCATION_BAGS or 0x00200000
        local BANK = ITEM_INVENTORY_LOCATION_BANK or 0x00400000
        local OFFSET = ITEM_INVENTORY_BAG_BIT_OFFSET or 8
        player, bags, bank = bit.band(location, P) ~= 0, bit.band(location, BAGS) ~= 0, bit.band(location, BANK) ~= 0
        local rest = location - (player and P or 0) - (bags and BAGS or 0) - (bank and BANK or 0)
        if bags then
            bag = bit.rshift(rest, OFFSET)
            slot = rest - bit.lshift(bag, OFFSET)
        else
            slot = rest
        end
    else
        return nil
    end
    if bags then return bag and slot and ContainerLink(bag, slot) end
    if player or bank then return slot and GetInventoryItemLink("player", slot) end
end

-- an item with this ID worn or in the bags (the set's location is out of date)
local function FindByID(id)
    for slot = 1, LAST_SLOT do
        local l = GetInventoryItemLink("player", slot)
        if ItemID(l) == id then return l end
    end
    for bag = 0, NUM_BAG_SLOTS or 4 do
        for slot = 1, NumSlots(bag) do
            local l = ContainerLink(bag, slot)
            if ItemID(l) == id then return l end
        end
    end
end

local function ReadOwn()
    local C = C_EquipmentSet
    if not (C and C.GetEquipmentSetIDs and C.GetEquipmentSetInfo) then return {} end
    local ok, ids = pcall(C.GetEquipmentSetIDs)
    if not ok or type(ids) ~= "table" then return {} end
    local sets = {}
    for _, setID in ipairs(ids) do
        local ok2, name, _, _, worn = pcall(C.GetEquipmentSetInfo, setID)
        if ok2 and type(name) == "string" and name ~= "" then
            local itemIDs = C.GetItemIDs and select(2, pcall(C.GetItemIDs, setID))
            local locations = C.GetItemLocations and select(2, pcall(C.GetItemLocations, setID))
            itemIDs = type(itemIDs) == "table" and itemIDs or {}
            locations = type(locations) == "table" and locations or {}
            local items = {}
            for slot = 1, LAST_SLOT do
                local id = tonumber(itemIDs[slot])
                local link = LocationLink(locations[slot])
                if link and id and id > 0 and ItemID(link) ~= id then link = nil end   -- moved since
                if not link and id and id > 0 then link = FindByID(id) end
                items[slot] = ItemString(link)
            end
            sets[#sets + 1] = { name = name, worn = worn and true or nil, items = items }
        end
    end
    table.sort(sets, function(a, b) return a.name < b.name end)
    return sets
end

---------------------------------------------------------------------------
-- Encoding: sets "~", fields "^" (name, worn, "slot=itemString;..."), like Scales.lua
---------------------------------------------------------------------------
local function Encode(sets)
    local parts = {}
    for _, s in ipairs(sets) do
        local items = {}
        for slot = 1, LAST_SLOT do
            if s.items[slot] then items[#items + 1] = slot .. "=" .. s.items[slot] end
        end
        parts[#parts + 1] = mod.Escape(s.name) .. "^" .. (s.worn and "1" or "0") .. "^" .. table.concat(items, ";")
    end
    return table.concat(parts, "~")
end

local function Decode(data)
    local sets = {}
    for part in (data or ""):gmatch("[^~]+") do
        local name, worn, items = part:match("^([^%^]*)%^([^%^]*)%^(.*)$")
        if name and name ~= "" then
            local t = {}
            for slot, s in items:gmatch("(%d+)=([%-%d:]+)") do t[tonumber(slot)] = s end
            sets[#sets + 1] = { name = mod.Unescape(name), worn = worn == "1" or nil, items = t }
        end
    end
    return sets
end

local function Hash(sets)
    local s = Encode(sets)
    local h = 5381
    for i = 1, #s do h = (h * 33 + s:byte(i)) % 2147483647 end
    return h
end

mod.EncodeSets, mod.DecodeSets = Encode, Decode   -- (tests)

---------------------------------------------------------------------------
-- Records: own (read again after a change in the game), the team's (stored)
---------------------------------------------------------------------------
local own, ownDirty = nil, true

local function Own()
    if ownDirty or not own then
        local sets = ReadOwn()
        own = { sets = sets, hash = #sets > 0 and Hash(sets) or nil }
        ownDirty = false
    end
    return own
end

for _, e in ipairs({ "EQUIPMENT_SETS_CHANGED", "PLAYER_EQUIPMENT_CHANGED", "BAG_UPDATE_DELAYED", "PLAYER_ENTERING_WORLD" }) do
    M:On(e, function() ownDirty = true end)
end
M:On("EQUIPMENT_SETS_CHANGED", function() MMT.Fire("PAWN_SCALES_CHANGED") end)

local function DB()
    M.store.sets = M.store.sets or {}
    return M.store.sets
end

-- the sets of a member: list of { name, worn, items = {[slot] = itemString} } (nil: not known)
function mod.SetsOf(key)
    if MMT.IsSelf(key) then return Own().sets end
    local rec = M.store and DB()[key]
    return rec and rec.sets
end

local function FindSet(key, name)
    if not name then return nil end
    for _, s in ipairs(mod.SetsOf(key) or {}) do
        if s.name == name then return s end
    end
end

-- M.db.compareSet[key] = EVERY: every set of the member, each with its own scale
local EVERY = "*EVERY*"
mod.EVERY_SET = EVERY

-- the one set chosen to compare against (nil: what is worn, every set, or the set doesn't exist now)
function mod.CompareSet(key)
    local name = M.db.compareSet and M.db.compareSet[key]
    if name == EVERY then return nil end
    return FindSet(key, name)
end

-- every set of the member, when "Every set" is chosen for them and their sets are known
function mod.EverySet(key)
    if not (M.db.compareSet and M.db.compareSet[key] == EVERY) then return nil end
    local sets = mod.SetsOf(key)
    return sets and #sets > 0 and sets or nil
end

-- the set whose scale counts: the one compared against, else the one worn now
function mod.ActiveSet(key)
    local s = mod.CompareSet(key)
    if s then return s, "compare" end
    for _, w in ipairs(mod.SetsOf(key) or {}) do
        if w.worn then return w, "worn" end
    end
end

-- the Pawn scale tied to the member's active set, nil if none (or it no longer exists)
function mod.SetScale(key)
    local set = mod.ActiveSet(key)
    local want = set and M.db.setScale and M.db.setScale[key] and M.db.setScale[key][set.name]
    local rec = want and mod.ScalesOf(key)
    for _, sc in ipairs(rec and rec.scales or {}) do
        if sc.name == want then return sc, set end
    end
end

-- the scales a member is shown with: the set's scale alone, else all of theirs
function mod.ScalesFor(key, rec)
    local sc = mod.SetScale(key)
    if sc then return { sc }, true end
    return rec and rec.scales or {}, false
end

-- the scale tied to one particular set of the member (nil: none, or it no longer exists)
function mod.TiedScale(key, set)
    local want = set and M.db.setScale and M.db.setScale[key] and M.db.setScale[key][set.name]
    local rec = want and mod.ScalesOf(key)
    for _, sc in ipairs(rec and rec.scales or {}) do
        if sc.name == want then return sc end
    end
end

-- what a member's upgrades are measured against: list of { set, scales, tied }.
-- Every set: one entry per set (its tied scale, else all scales); otherwise one entry,
-- the compare set (or nil = what is worn) with ScalesFor's scales.
function mod.Comparisons(key, rec)
    local every = mod.EverySet(key)
    local list = {}
    if every then
        for _, set in ipairs(every) do
            local sc = mod.TiedScale(key, set)
            list[#list + 1] = { set = set, scales = sc and { sc } or (rec and rec.scales or {}), tied = sc and true or false }
        end
    else
        local scales, tied = mod.ScalesFor(key, rec)
        list[1] = { set = mod.CompareSet(key), scales = scales, tied = tied }
    end
    return list
end

-- the item of a set in a slot, as "item:..." (nil: compare against what is worn).
-- set: that set; nil = the compare set chosen for the member
function mod.SetItemLink(key, slot, set)
    set = set or mod.CompareSet(key)
    local s = set and set.items[slot]
    if not s then return nil end
    return "item:" .. s, set
end

-- what an item is measured against in a slot: the set's item, else the worn one
function mod.CompareLink(key, slot, set)
    return mod.SetItemLink(key, slot, set) or mod.EquippedLink(key, slot)
end

---------------------------------------------------------------------------
-- Sharing
---------------------------------------------------------------------------
M:Heartbeat("pcq", function() return Own().hash end)

function mod.SendSets(target)
    local rec = Own()
    if not rec.hash then return end
    local payload = rec.hash .. "#" .. Encode(rec.sets)
    local id = tostring(math.random(100000, 999999))
    local total = math.max(1, math.ceil(#payload / CHUNK))
    M:Debug("sets to %s (%d bytes, %d parts)", target and MMT.Repr(target) or "team", #payload, total)
    for i = 1, total do
        local msg = ("PCMP_Q:%s:%d:%d:%s"):format(id, i, total, payload:sub((i - 1) * CHUNK + 1, i * CHUNK))
        C_Timer.After((i - 1) * 0.2, function()
            if target then MMT.SendAddon(msg, "WHISPER", target) else MMT.SendToTeam(msg, true) end
        end)
    end
end

-- a member's sets are worth asking for: a choice is made for them, or the settings page is open
local pageOpen = false
function mod.SetsPageOpen(open) pageOpen = open and true or false end

local function Wanted(key)
    if pageOpen then return true end
    return (M.db.compareSet and M.db.compareSet[key]) or (M.db.setScale and M.db.setScale[key] and next(M.db.setScale[key])) and true or false
end

local lastRequest, seen = {}, {}   -- seen[key] = { hash, sender } from the heartbeat
local function Request(key, sender)
    if lastRequest[key] and GetTime() - lastRequest[key] < REQUEST_COOLDOWN then return end
    lastRequest[key] = GetTime()
    M:Debug("sets request to %s", MMT.Repr(sender))
    MMT.SendAddon("PCMP_QREQ", "WHISPER", sender)
end

local function Check(key)
    local s = seen[key]
    if not s or MMT.IsSelf(key) then return end
    local rec = DB()[key]
    if (not rec or rec.hash ~= s.hash) and Wanted(key) then Request(key, s.sender) end
end

-- the settings page asks for every member whose sets changed
function mod.RequestSets()
    for key in pairs(seen) do Check(key) end
end

M:Listen("XP_RECEIVED", function(key, sender, s)
    if MMT.IsSelf(key) or not s.ext then return end
    local hash = tonumber(s.ext.pcq)
    if not hash then return end
    seen[key] = { hash = hash, sender = sender }
    Check(key)
end)

local buffers, lastReply = {}, {}
M:Listen("TEAM_MESSAGE", function(key, sender, text)
    if text == "PCMP_QREQ" then
        if lastReply[key] and GetTime() - lastReply[key] < 5 then return end
        lastReply[key] = GetTime()
        mod.SendSets(sender)
        return
    end
    local id, idx, total, chunk = text:match("^PCMP_Q:(%d+):(%d+):(%d+):(.*)$")
    if not id or MMT.IsSelf(key) then return end
    idx, total = tonumber(idx), tonumber(total)
    if total < 1 or total > 60 or idx < 1 or idx > total then return end
    local buf = buffers[key]
    if not buf or buf.id ~= id then
        buf = { id = id, total = total, got = 0, parts = {} }
        buffers[key] = buf
    end
    if not buf.parts[idx] then buf.parts[idx] = chunk; buf.got = buf.got + 1 end
    if buf.got < buf.total then return end
    buffers[key] = nil
    local h, data = table.concat(buf.parts):match("^(%d+)#(.*)$")
    if not h then return end
    local sets = Decode(data)
    DB()[key] = { sets = sets, hash = Hash(sets), time = time() }
    M:Debug("sets from %s: %d", MMT.Repr(sender), #sets)
    MMT.Fire("PAWN_SCALES_CHANGED", key)
end)
