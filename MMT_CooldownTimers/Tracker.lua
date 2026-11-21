-- MMT Cooldowns: who used what.
--
-- This client (WoW: Forever runs on the modern client) does not let addons
-- register COMBAT_LOG_EVENT_UNFILTERED, so team members are followed through
-- their party/raid unit instead: UNIT_SPELLCAST_SUCCEEDED starts the entry's
-- cooldown with the duration from the list. Spells like Nature's Swiftness
-- start when their buff is gone from the caster (UNIT_AURA); until then they
-- glow. Only members in your group can be seen this way, and nothing is sent
-- between the clients for this.
--
-- Your own character: the game's cooldown API, exact and with talents.

local _, mod = ...
local MMT = MMT
local M = mod.M

local GCD = 1.6
local PENDING_MAX = 120   -- a buff we never saw fade: start the cooldown anyway

mod.cds = {}              -- [teamKey][entryKey] = { start, dur } or { pending = GetTime(), dur }

---------------------------------------------------------------------------
-- Lookup: cast name -> entries
---------------------------------------------------------------------------
local index = {}          -- [castName] = { entry, ... }
local missing = false     -- some names weren't cached yet

function mod.BuildIndex()
    wipe(index)
    missing = false
    for _, list in pairs(M.db.lists or {}) do
        for _, e in ipairs(list) do
            local name = mod.CastName(e)
            if name then
                index[name] = index[name] or {}
                table.insert(index[name], e)
            else
                -- the game loads spell data lazily (unknown right after login): ask for it;
                -- the index is built again when a cast comes in while something was missing
                missing = true
                if e.t == "s" and C_Spell and C_Spell.RequestLoadSpellData then pcall(C_Spell.RequestLoadSpellData, e.id) end
            end
        end
    end
end

M:On("GET_ITEM_INFO_RECEIVED", function()
    if missing then mod.BuildIndex() end
end)

---------------------------------------------------------------------------
-- Group units -> team keys
---------------------------------------------------------------------------
local function UnitKey(unit)
    local _, _, key = MMT.SplitUnit(unit)
    return key and MMT.Resolve(key) or nil
end

M:Listen("TEAM_CHANGED", function() mod.Refresh() end)

local function EntryForMember(key, name)
    if not index[name] then return nil end
    for _, e in ipairs(mod.EntriesFor(key)) do
        if mod.CastName(e) == name then return e end
    end
end

local function GroupUnit(unit)
    return unit and (unit:find("^party%d") or unit:find("^raid%d")) and true or false
end

-- the length of a member's cooldown: what their client last told us (talents and
-- other reductions included, M.store.durs, Share.lua), else the list's seconds
function mod.MemberDuration(key, e)
    local d = M.store.durs and M.store.durs[key] and M.store.durs[key][mod.EntryKey(e)]
    if type(d) == "number" and d > 0 then return d end
    return e.cd or 0
end

-- own casts of tracked entries: [entryKey] = GetTime() of the cast. Used only
-- while the game hides the cooldown ("secret", in combat on this client):
-- the timer then runs from the cast instead of staying "ready"
local ownCast = {}
local ownDur = {}         -- [entryKey] = real length last read from the game

local function OwnCast(spellID)
    if not spellID or MMT.IsSecret(spellID) then return end
    local spellName = mod.SpellInfo(spellID)
    if not spellName or MMT.IsSecret(spellName) then return end
    if not index[spellName] and missing then mod.BuildIndex() end
    if not index[spellName] then return end
    local key = MMT.PlayerFull()
    local e = key and EntryForMember(key, spellName)
    if not e then return end
    ownCast[mod.EntryKey(e)] = GetTime()
    mod.Refresh()
    if mod.ShareCheck then mod.ShareCheck() end
end

-- Group members' casts during boss encounters (no addon messages get through then): can this
-- client read them? Counted per encounter; said in chat at its end while MMT debug is on, and
-- in /mmt debug dump. readable > 0: their cooldowns can follow live from the casts.
local bossCasts = { inBoss = false, events = 0, secretId = 0, secretName = 0, readable = 0, names = {}, last = nil }
mod.bossCasts = bossCasts
M:On("ENCOUNTER_START", function(_, name)
    bossCasts.inBoss, bossCasts.boss = true, (not MMT.IsSecret(name)) and name or "?"
    bossCasts.events, bossCasts.secretId, bossCasts.secretName, bossCasts.readable = 0, 0, 0, 0
    wipe(bossCasts.names)
end)
M:On("ENCOUNTER_END", function()
    if not bossCasts.inBoss then return end
    bossCasts.inBoss = false
    local names = {}
    for n in pairs(bossCasts.names) do names[#names + 1] = n end
    table.sort(names)
    bossCasts.last = ("boss %s: group casts seen %d, spell hidden %d, name hidden %d, readable %d%s"):format(
        tostring(bossCasts.boss), bossCasts.events, bossCasts.secretId, bossCasts.secretName, bossCasts.readable,
        #names > 0 and (" (" .. table.concat(names, ", ") .. ")") or "")
    M:Debug("%s", bossCasts.last)
    if MMTDB and MMTDB.debug then MMT.Print("Cooldowns: %s", bossCasts.last) end
end)
local function CountBossCast(unit, spellID)
    if not bossCasts.inBoss or unit == "player" or not GroupUnit(unit) then return end
    bossCasts.events = bossCasts.events + 1
    if not spellID or MMT.IsSecret(spellID) then bossCasts.secretId = bossCasts.secretId + 1 return end
    local n = mod.SpellInfo(spellID)
    if not n or MMT.IsSecret(n) then bossCasts.secretName = bossCasts.secretName + 1 return end
    bossCasts.readable = bossCasts.readable + 1
    bossCasts.names[n] = true
end

-- a group member cast something
M:On("UNIT_SPELLCAST_SUCCEEDED", function(unit, _, spellID)
    if unit == "player" then return OwnCast(spellID) end
    pcall(CountBossCast, unit, spellID)
    if not GroupUnit(unit) or not spellID or MMT.IsSecret(spellID) then return end
    local spellName = mod.SpellInfo(spellID)
    if not spellName or MMT.IsSecret(spellName) then return end
    if not index[spellName] and missing then mod.BuildIndex() end   -- spell data arrived since
    if not index[spellName] then return end
    local key = UnitKey(unit)
    if not key or MMT.IsSelf(key) then return end
    local e = EntryForMember(key, spellName)
    if not e then return end
    local ek = mod.EntryKey(e)
    mod.cds[key] = mod.cds[key] or {}
    if e.t == "i" then
        M.store.seen = M.store.seen or {}
        M.store.seen[key] = M.store.seen[key] or {}
        M.store.seen[key][ek] = true
    end
    -- their client's message about this use came first: its real length stays
    local had = mod.cds[key][ek]
    if had and had.msg and GetTime() - had.msg < 5 then return end
    local dur = mod.MemberDuration(key, e)
    if mod.IsAfterBuff(spellName) then
        mod.cds[key][ek] = { pending = GetTime(), dur = dur, buff = spellName }
    else
        mod.cds[key][ek] = { start = GetTime(), dur = dur }
    end
    M:Debug("%s used %s", MMT.Repr(key), spellName)
    mod.Refresh()
end)

-- "after buff" spells: the cooldown starts when the buff is gone from the
-- caster (or after 3 s if the buff never showed up)
local function HasBuff(unit, name)
    for i = 1, 40 do
        local n = mod.Buff(unit, i)
        if not n then return false end
        if n == "secret" then return nil end   -- can't tell right now
        if n == name then return true end
    end
    return false
end

local function CheckPending(unit)
    local key = UnitKey(unit)
    local cds = key and mod.cds[key]
    if not cds then return end
    local now = GetTime()
    for ek, c in pairs(cds) do
        if c.pending and c.buff then
            local has = HasBuff(unit, c.buff)
            if has then
                c.seen = true
            elseif has == false and (c.seen or now - c.pending > 3) then
                cds[ek] = { start = now, dur = c.dur }
                mod.Refresh()
            end
        end
    end
end

-- buffs of tracked spells (Berserking, Evasion, ...) come and go: auras change many times a
-- second in a group, so these redraws are gathered into one every half second
local auraQueued = false
M:On("UNIT_AURA", function(unit)
    if GroupUnit(unit) then CheckPending(unit) end
    if M.db.showBuffs and (unit == "player" or GroupUnit(unit)) and not auraQueued then
        auraQueued = true
        C_Timer.After(0.5, function() auraQueued = false; mod.Refresh() end)
    end
end)

---------------------------------------------------------------------------
-- The buff a tracked spell or item put on its user (same name as the cast)
---------------------------------------------------------------------------
local unitOf = {}   -- [teamKey] = group unit

local function MapUnits()
    wipe(unitOf)
    if IsInRaid() then
        for i = 1, 40 do local u = "raid" .. i; local k = UnitExists(u) and UnitKey(u); if k then unitOf[k] = u end end
    else
        for i = 1, 4 do local u = "party" .. i; local k = UnitExists(u) and UnitKey(u); if k then unitOf[k] = u end end
    end
end
M:On("GROUP_ROSTER_UPDATE", MapUnits)
M:On("PLAYER_ENTERING_WORLD", MapUnits)
M:Listen("TEAM_CHANGED", MapUnits)

-- start, duration of a timed aura called name on unit, or nil: helpful first,
-- then harmful (a few self "buffs" are debuffs, e.g. Death Wish)
-- (third value: the aura's spell ID, when the read gives it)
local function AuraTime(read, unit, name)
    for i = 1, 40 do
        local n, _, _, dur, expiration, _, spellId = read(unit, i)
        if not n or n == "secret" then return nil, true end
        if n == name then
            if dur and dur > 0 and expiration then return expiration - dur, dur, spellId end
            return nil, false
        end
    end
    return nil, true
end

local function UnitBuffTime(unit, name)
    local start, dur, id = AuraTime(mod.Buff, unit, name)
    if start then return start, dur, id end
    if dur == false then return nil end   -- found as a buff without a timer
    start, dur, id = AuraTime(mod.Debuff, unit, name)
    if start then return start, dur, id end
    return nil
end
mod.UnitBuffTime = UnitBuffTime

-- the spell IDs an entry's buff is known by (Live.lua: the game draws it in combat by these):
-- learned whenever the buff is read (M.store.buffIds[entryKey] = { [id] = true }, every rank seen),
-- plus the spell's own ID / the item's use spell (most buffs share the cast's ID)
mod.buffIdsGen = 0
local function NoteBuffId(e, id)
    if type(id) ~= "number" or MMT.IsSecret(id) then return end
    M.store.buffIds = M.store.buffIds or {}
    local ek = mod.EntryKey(e)
    local set = M.store.buffIds[ek]
    if not set then set = {}; M.store.buffIds[ek] = set end
    if not set[id] then set[id] = true; mod.buffIdsGen = mod.buffIdsGen + 1 end
end

function mod.BuffIds(e)
    local ids, any = {}, false
    local learned = M.store.buffIds and M.store.buffIds[mod.EntryKey(e)]
    for id in pairs(learned or {}) do ids[id], any = true, true end
    if e.t == "s" then
        ids[e.id], any = true, true
    else
        local _, sid = mod.ItemSpell(e.id)
        sid = tonumber(sid)
        if sid and not MMT.IsSecret(sid) then ids[sid], any = true, true end
    end
    return any and ids or nil
end

-- the group unit of a member ("player" for this character), nil outside the group
function mod.UnitOf(key)
    if MMT.IsSelf(key) then return "player" end
    local unit = unitOf[key]
    if unit and UnitExists(unit) then return unit end
end

-- the buff's length, learned whenever it is read (M.store.buffDur[entryKey]): while the game
-- hides auras (combat) the buff is timed from the cast with it - Death Wish and the like,
-- which the game's own aura widget (Live.lua) doesn't always draw
local function NoteBuffDur(e, dur)
    if type(dur) ~= "number" or dur <= 0 or MMT.IsSecret(dur) then return end
    M.store.buffDur = M.store.buffDur or {}
    M.store.buffDur[mod.EntryKey(e)] = dur
end

function mod.BuffDur(e) return M.store.buffDur and M.store.buffDur[mod.EntryKey(e)] end

-- when member key last used entry e (this session), or nil
local function LastUse(key, e)
    local ek = mod.EntryKey(e)
    if MMT.IsSelf(key) then return ownCast[ek] end
    local c = mod.cds[key] and mod.cds[key][ek]
    return c and (c.start or c.pending) or nil
end

-- start, duration of the buff entry e gave member key right now, or nil
function mod.ActiveBuff(key, e)
    local name = mod.CastName(e)
    if not name then return nil end
    local unit = MMT.IsSelf(key) and "player" or unitOf[key]
    if unit and UnitExists(unit) then
        local start, dur, id = UnitBuffTime(unit, name)
        if id then NoteBuffId(e, id) end
        if start then NoteBuffDur(e, dur) return start, dur end
        -- the game hides auras: from the last use and the learned length
        if mod.AurasHidden() then
            local cast, d = LastUse(key, e), mod.BuffDur(e)
            if cast and d and GetTime() < cast + d then return cast, d end
        end
        return nil
    end
    -- outside the group: the time their client sent with the use message
    local c = mod.cds[key] and mod.cds[key][mod.EntryKey(e)]
    if c and c.buffStart and c.buffStart + c.buffDur > GetTime() then return c.buffStart, c.buffDur end
end

---------------------------------------------------------------------------
-- State of one entry for one member: state, start, duration
---------------------------------------------------------------------------
local lastOwn = {}   -- [entryKey] = last readable state (the game hides cooldowns at times)

-- own spell not learned yet / item not carried: shown as ready unless hidden
local function Unknown()
    if M.db.hideUnknown then return nil end
    return "ready"
end

local function OwnState(e)
    local start, dur, enabled
    if e.t == "s" then
        local name = mod.SpellName(e.id)
        if not name then return nil end
        start, dur, enabled = mod.SpellCooldown(name)
        if start == nil then return Unknown() end   -- not learned by this character
        if start == "secret" then
            local ek = mod.EntryKey(e)
            -- used since the last readable state: the timer runs from that cast
            local cast, l = ownCast[ek], lastOwn[ek]
            if cast and not (l and l[1] == "cd" and l[2] and l[2] >= cast - 0.5) then
                local d = ownDur[ek] or e.cd or 0
                if d > GCD and GetTime() - cast < d then return "cd", cast, d end
            end
            if l then
                if l[1] == "cd" and l[2] and l[3] and GetTime() >= l[2] + l[3] then return "ready" end
                return l[1], l[2], l[3]
            end
            return "ready"
        end
    else
        local count = (C_Item and C_Item.GetItemCount or GetItemCount)(e.id)
        local equipped = (C_Item and C_Item.IsEquippedItem or IsEquippedItem)(e.id)
        if (count or 0) == 0 and not equipped then return Unknown() end
        local fn = (C_Container and C_Container.GetItemCooldown) or GetItemCooldown
        start, dur, enabled = fn(e.id)
    end
    local state
    if enabled == 0 or enabled == false then state = "active"
    elseif start and start > 0 and dur and dur > GCD then state = "cd"
    else state = "ready" end
    lastOwn[mod.EntryKey(e)] = { state, start, dur }
    if state == "cd" and e.t == "s" then ownDur[mod.EntryKey(e)] = dur end
    if state == "cd" then return state, start, dur end
    return state
end

-- returns state ("ready" | "cd" | "active") or nil when the entry isn't shown for this member
mod.OwnState = OwnState


-- Preview (mod.preview, this session only): every team member as if in your
-- group, with made-up states that stay the same between redraws - to set up
-- the look and position without the team around.
local function Hash(s)
    local h = 5381
    for i = 1, #s do h = (h * 33 + s:byte(i)) % 2147483647 end
    return h
end
mod.PreviewHash = Hash

-- mode: nil / false = off, "REAL" = the team as it is, "MIXED" = made-up classes,
-- "ALL" = made-up characters, one of every class (ListKeys.lua)
function mod.SetPreview(mode)
    if mode == true then mode = "REAL" end
    mod.preview = (mode == "REAL" or mode == "MIXED" or mode == "ALL") and mode or nil
    if mod.BuildIndex then mod.BuildIndex() end
    mod.Refresh()
end

function mod.State(key, e)
    if mod.testUntil and GetTime() < mod.testUntil then return "cd", mod.testUntil - 10, 10 end
    if mod.preview then
        local h = Hash(key .. ":" .. mod.EntryKey(e))
        local dur = e.cd and e.cd > 0 and e.cd or 120
        if h % 3 == 0 then return "ready" end
        local left = 1 + h % dur                         -- somewhere in its cooldown
        return "cd", GetTime() - (dur - left), dur
    end
    if MMT.IsSelf(key) then return OwnState(e) end
    -- a spell this member hasn't learned yet (their client told us, Known.lua)
    if M.db.hideUnknown and mod.Unlearned and mod.Unlearned(key, e) then return nil end
    local ek = mod.EntryKey(e)
    if e.t == "i" and M.db.hideUnseenItems then
        local seen = M.store.seen and M.store.seen[key]
        if not (seen and seen[ek]) then return nil end
    end
    local c = mod.cds[key] and mod.cds[key][ek]
    if not c then return "ready" end
    local now = GetTime()
    if c.pending then
        if now - c.pending > PENDING_MAX then
            mod.cds[key][ek] = { start = c.pending, dur = c.dur }
            return mod.State(key, e)
        end
        return "active"
    end
    if c.start + c.dur > now then return "cd", c.start, c.dur end
    mod.cds[key][ek] = nil
    return "ready"
end

function mod.Test()
    mod.testUntil = GetTime() + 10
    mod.Refresh()
    C_Timer.After(10.1, mod.Refresh)
end

---------------------------------------------------------------------------
-- Redraw on own cooldown changes (throttled)
---------------------------------------------------------------------------
local queued = false
function mod.Refresh()
    if queued then return end
    queued = true
    C_Timer.After(0.15, function()
        queued = false
        if M.enabled then
            mod.window:Refresh()
            if mod.Guesting() then MMTIconBars.Refresh("MMTBuffs") end   -- our icons on its bars
        end
    end)
end

M:On("SPELL_UPDATE_COOLDOWN", mod.Refresh)
M:On("BAG_UPDATE_COOLDOWN", mod.Refresh)
M:On("SPELLS_CHANGED", mod.Refresh)
M:On("GROUP_ROSTER_UPDATE", mod.Refresh)
M:On("PLAYER_EQUIPMENT_CHANGED", mod.Refresh)
M:Listen("STATUS_CHANGED", mod.Refresh)
