"""MMT_PawnCompare/Sets.lua: compare against an equipment set instead of what is worn, and a
Pawn scale tied to a set (tooltips, Loot by Upgrade), plus sharing the sets with the team."""
import os, sys
from lupa.lua51 import LuaRuntime
os.chdir(sys.argv[1])

lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute(r'''
-- Lua 5.1 has no bit library; WoW does
bit = {}
function bit.band(a, b) local r, p = 0, 1; while a > 0 and b > 0 do if a % 2 == 1 and b % 2 == 1 then r = r + p end; a, b, p = math.floor(a / 2), math.floor(b / 2), p * 2 end; return r end
function bit.rshift(a, n) return math.floor(a / 2 ^ n) end
function bit.lshift(a, n) return a * 2 ^ n end

ITEMS = {
  [100] = { "INVTYPE_CHEST", 4, 1, 1, { Intellect = 10 } },
  [101] = { "INVTYPE_CHEST", 4, 1, 1, { Intellect = 5 } },
  [102] = { "INVTYPE_CHEST", 4, 1, 1, { Intellect = 20 } },   -- the set's chest, in the bags
  [103] = { "INVTYPE_CHEST", 4, 1, 1, { Stamina = 20 } },     -- tank set chest
  [120] = { "INVTYPE_FINGER", 4, 0, 1, { Intellect = 3 } },
  [121] = { "INVTYPE_FINGER", 4, 0, 1, { Intellect = 6 } },
  [140] = { "INVTYPE_HEAD", 4, 1, 1, { Intellect = 4 } },
}
local function Item(link) return ITEMS[tonumber(tostring(link):match("item:(%d+)"))] end
C_Item = { GetItemInfoInstant = function(link)
  local i = Item(link); if not i then return nil end
  return 1, "", "", i[1], 1, i[2], i[3]
end }
function GetItemInfo(link) local i = Item(link); if i then return "x", link, 3, 30, i[4] end end
function UnitLevel() return 60 end
function UnitClass() return "Mage", "MAGE" end
function GetTime() return NOW end
NOW = 1000
function time() return 1 end

-- this character: wears chest 101 and rings 120 / 121, has 102 (and 103) in bag 0
WORN = { [5] = "|cffffffff|Hitem:101::::::::60|h[a]|h|r", [11] = "|Hitem:120:0|h[r]|h", [12] = "|Hitem:121:0|h[r]|h" }
BAGS = { [0] = { [1] = "|Hitem:102:1234:::::::60|h[b]|h", [2] = "|Hitem:103|h[t]|h" } }
function GetInventoryItemLink(_, slot) return WORN[slot] end
C_Container = { GetContainerItemLink = function(bag, slot) return BAGS[bag] and BAGS[bag][slot] end,
  GetContainerNumSlots = function(bag) return BAGS[bag] and 16 or 0 end }
NUM_BAG_SLOTS = 4
local P, BG = 0x00100000, 0x00200000
function BagLoc(bag, slot) return P + BG + bag * 256 + slot end
function WornLoc(slot) return P + slot end
SETS = {}   -- id -> { name, worn, ids = {[slot] = id}, locs = {[slot] = location} }
C_EquipmentSet = {
  GetEquipmentSetIDs = function() local t = {}; for id in pairs(SETS) do t[#t + 1] = id end; table.sort(t); return t end,
  GetEquipmentSetInfo = function(id) local s = SETS[id]; return s.name, 0, id, s.worn, 0, 0 end,
  GetItemIDs = function(id) return SETS[id].ids end,
  GetItemLocations = function(id) return SETS[id].locs end,
}

EQUIP = {}
MMTDB = { moduleData = { ItemCompare = { equipment = EQUIP } } }
SENT, FIRED = {}, {}
MMT = { IsSecret = function() return false end, IsOnline = function() return true end, status = {}, db = { team = {} } }
function MMT.IsSelf(k) return k == "Me-R" end
function MMT.PlayerFull() return "Me-R" end
MEMBERS = { "Me-R", "Alt-R" }
function MMT.SortedMembers() return MEMBERS end
function MMT.FirstName(k) return (k:match("^[^-]+")) end
function MMT.Repr(k) return tostring(k) end
function MMT.Print() end
function MMT.Fire(e) FIRED[#FIRED + 1] = e end
function MMT.SendAddon(msg, channel, target) SENT[#SENT + 1] = { msg = msg, to = target } end
function MMT.SendToTeam(msg) SENT[#SENT + 1] = { msg = msg } end
C_Timer = { After = function(_, fn) fn() end }
''')

mod = lua.eval(r'''function()
  local m = {}
  ON, LISTEN, BEAT = {}, {}, {}
  m.M = { enabled = true, db = { lootByUpgrade = true, lootMinGain = 1, lootScale = {}, compareSet = {}, setScale = {} },
    store = {}, Debug = function() end,
    On = function(_, e, fn) ON[e] = ON[e] or {}; table.insert(ON[e], fn) end,
    Listen = function(_, e, fn) LISTEN[e] = LISTEN[e] or {}; table.insert(LISTEN[e], fn) end,
    Heartbeat = function(_, k, fn) BEAT[k] = fn end }
  m.PawnReady = function() return true end
  SCALES = {}
  m.ScalesOf = function(key) return SCALES[key] end
  local function esc(s) return (s:gsub("[^%w %-_.()']", function(c) return ("%%%02X"):format(c:byte()) end)) end
  local function unesc(s) return (s:gsub("%%(%x%x)", function(h) return string.char(tonumber(h, 16)) end)) end
  m.Escape, m.Unescape = esc, unesc
  return m
end''')()
for f in ["Sets.lua", "Score.lua", "Proficiency.lua", "Loot.lua"]:
    lua.eval('function(src, name, m) assert(loadstring(src, name))("x", m) end')(
        open('MMT_PawnCompare/' + f, encoding='utf-8').read(), f, mod)

print(lua.eval(r'''function(m)
  m.ItemStats = function(link) local i = ITEMS[tonumber(tostring(link):match("item:(%d+)"))]; return i and i[5], true end
  local db = m.M.db
  local out = {}
  local function check(name, got, want)
    if got ~= want then error(("%s: got %s, want %s"):format(name, tostring(got), tostring(want))) end
    out[#out + 1] = name
  end
  local function fire(e, ...) for _, fn in ipairs(ON[e] or {}) do fn(...) end end
  local function listen(e, ...) for _, fn in ipairs(LISTEN[e] or {}) do fn(...) end end
  local frost = { name = "Frost", values = { Intellect = 1 } }
  local tank = { name = "Tank", values = { Stamina = 1, Intellect = 0.1 } }
  SCALES["Me-R"] = { scales = { frost, tank } }
  SCALES["Alt-R"] = { scales = { { name = "Holy", values = { Intellect = 1 } }, { name = "Shadow", values = { Intellect = 2 } } } }
  MMT.status = { ["Me-R"] = { class = "MAGE", level = 60 }, ["Alt-R"] = { class = "PRIEST", level = 60 } }

  -- defaults: nothing changes
  check("no sets: none known", #m.SetsOf("Me-R"), 0)
  check("no sets: no heartbeat hash", BEAT.pcq(), nil)
  check("default: worn chest", m.CompareLink("Me-R", 5), WORN[5])
  check("default: no set scale", m.SetScale("Me-R"), nil)
  check("default: all scales", #m.ScalesFor("Me-R", SCALES["Me-R"]), 2)

  -- sets from the game: location in the bags, worn ring, an ignored slot, a moved item
  SETS[1] = { name = "Caster", worn = false,
    ids = { [5] = 102, [11] = 120, [12] = 121, [1] = 140 },
    locs = { [5] = BagLoc(0, 1), [11] = WornLoc(11), [12] = WornLoc(12), [1] = BagLoc(0, 9), [3] = 1 } }
  SETS[2] = { name = "Tank", worn = true, ids = { [5] = 103 }, locs = { [5] = BagLoc(0, 7) } }   -- 103 moved to slot 2
  fire("EQUIPMENT_SETS_CHANGED")
  local sets = m.SetsOf("Me-R")
  check("two sets, by name", #sets, 2)
  check("first set", sets[1].name, "Caster")
  check("bag item read with enchant", sets[1].items[5], "102:1234:::::::60")
  check("worn ring", sets[1].items[12], "121:0")
  check("item not found: no slot", sets[1].items[1], nil)
  check("ignored slot: nothing", sets[1].items[3], nil)
  check("moved item found by its ID", sets[2].items[5], "103")
  check("worn flag", sets[2].worn, true)
  check("heartbeat carries a hash", type(BEAT.pcq()), "number")

  -- the same through EquipmentManager_GetLocationData (newer clients)
  EquipmentManager_GetLocationData = function(loc)
    local rest = loc - P - BG
    return { isPlayer = true, isBags = true, bag = math.floor(rest / 256), slot = rest % 256 }
  end
  SETS[2].locs[5] = BagLoc(0, 2)
  fire("BAG_UPDATE_DELAYED")
  check("location data: bag item", m.SetsOf("Me-R")[2].items[5], "103")
  EquipmentManager_GetLocationData = nil

  -- the worn set's scale counts while no set is chosen to compare against
  db.setScale["Me-R"] = { Tank = "Tank" }
  check("worn set: tied scale", m.SetScale("Me-R"), tank)
  check("worn set: tooltips show only it", #m.ScalesFor("Me-R", SCALES["Me-R"]), 1)
  check("worn set: still compared to what is worn", m.CompareLink("Me-R", 5), WORN[5])
  check("loot judged by the tied scale", m.LootScale("Me-R"), tank)
  db.lootScale["Me-R"] = "Frost"
  check("tied scale beats the loot tab's choice", m.LootScale("Me-R"), tank)
  db.setScale["Me-R"] = { Tank = "Gone" }
  check("tied scale that no longer exists: loot tab's", m.LootScale("Me-R"), frost)
  db.setScale["Me-R"] = {}
  db.lootScale["Me-R"] = nil

  -- compare against a set
  db.compareSet["Me-R"] = "Caster"
  check("set item instead of the worn one", m.CompareLink("Me-R", 5), "item:102:1234:::::::60")
  check("slot the set lacks: worn", m.CompareLink("Me-R", 1), WORN[1])
  local gain, old, empty = m.Gain("Me-R", "INVTYPE_CHEST", ITEMS[100][5], frost)
  check("gain against the set's chest", gain, -10)
  check("old = set's chest", old, 20)
  db.compareSet["Me-R"] = nil
  gain, old = m.Gain("Me-R", "INVTYPE_CHEST", ITEMS[100][5], frost)
  check("off again: against the worn chest", gain, 5)
  db.compareSet["Me-R"] = "No such set"
  check("set gone: worn", m.CompareLink("Me-R", 5), WORN[5])
  db.compareSet["Me-R"] = "Caster"
  -- the compared set's scale wins over the worn set's
  db.setScale["Me-R"] = { Caster = "Frost", Tank = "Tank" }
  local sc, set = m.SetScale("Me-R")
  check("compare set's scale", sc, frost)
  check("active set", set.name, "Caster")

  -- loot ranking uses the set: 100 (Int 10) is a downgrade against the set's 102 (Int 20)
  local list = m.LootRanking("item:100", { "Me-R" })
  check("loot: no upgrade against the set", list[1].counts, false)
  db.compareSet["Me-R"] = nil
  db.setScale["Me-R"] = nil
  list = m.LootRanking("item:100", { "Me-R" })
  check("loot: upgrade against the worn chest", list[1].counts, true)

  -- sharing: another member's sets, asked for only when they matter here
  local payload = m.EncodeSets(m.SetsOf("Me-R"))
  local back = m.DecodeSets(payload)
  check("encode / decode: names", back[1].name .. "," .. back[2].name, "Caster,Tank")
  check("encode / decode: items", back[1].items[5], "102:1234:::::::60")
  check("encode / decode: worn", back[2].worn, true)
  SENT = {}
  listen("XP_RECEIVED", "Alt-R", "Alt", { ext = { pcq = "123" } })
  check("not used for Alt: not asked", #SENT, 0)
  m.SetsPageOpen(true)
  m.RequestSets()
  check("settings page open: asked", SENT[1] and SENT[1].msg, "PCMP_QREQ")
  check("asked by whisper", SENT[1].to, "Alt")
  m.RequestSets()
  check("asked once a minute", #SENT, 1)
  m.SetsPageOpen(false)

  -- the reply arrives in chunks
  local sets2 = { { name = "Healing gear", items = { [5] = "102:55" } }, { name = "Shadow", worn = true, items = { [5] = "101" } } }
  local data = "999#" .. m.EncodeSets(sets2)
  local parts = {}
  for i = 1, #data, 10 do parts[#parts + 1] = data:sub(i, i + 9) end
  for i, p in ipairs(parts) do listen("TEAM_MESSAGE", "Alt-R", "Alt", ("PCMP_Q:42:%d:%d:%s"):format(i, #parts, p)) end
  local alt = m.SetsOf("Alt-R")
  check("received sets", alt and #alt, 2)
  check("name with a space", alt[1].name, "Healing gear")
  check("stored account-wide", m.M.store.sets["Alt-R"].sets, alt)
  EQUIP["Alt-R"] = { items = { [5] = "100" } }
  check("Alt: worn chest by default", m.CompareLink("Alt-R", 5), "item:100")
  db.compareSet["Alt-R"] = "Healing gear"
  check("Alt: the set's chest", m.CompareLink("Alt-R", 5), "item:102:55")
  db.setScale["Alt-R"] = { Shadow = "Shadow" }
  db.compareSet["Alt-R"] = nil
  check("Alt: worn set's scale", m.SetScale("Alt-R").name, "Shadow")
  check("Alt: loot by it", m.LootScale("Alt-R").name, "Shadow")

  -- a changed hash: asked again (the choice for Alt is in use)
  SENT = {}
  NOW = NOW + 61
  listen("XP_RECEIVED", "Alt-R", "Alt", { ext = { pcq = "124" } })
  check("in use: asked after a change", SENT[1] and SENT[1].msg, "PCMP_QREQ")

  -- asked for ours: sent in chunks
  SENT = {}
  listen("TEAM_MESSAGE", "Alt-R", "Alt", "PCMP_QREQ")
  check("sent our sets", #SENT >= 1 and SENT[1].msg:match("^PCMP_Q:") ~= nil, true)
  check("to the one who asked", SENT[1].to, "Alt")

  -- every set: one comparison per set, each with its tied scale; loot by the best of them
  db.compareSet["Me-R"] = m.EVERY_SET
  db.setScale["Me-R"] = { Caster = "Frost", Tank = "Tank" }
  check("every set: no single compare set", m.CompareSet("Me-R"), nil)
  local comps = m.Comparisons("Me-R", SCALES["Me-R"])
  check("every set: one per set", #comps, 2)
  check("every set: Caster with Frost", comps[1].set.name .. ":" .. comps[1].scales[1].name, "Caster:Frost")
  check("every set: Tank with Tank", comps[2].set.name .. ":" .. comps[2].scales[1].name, "Tank:Tank")
  check("every set: Caster's chest", m.CompareLink("Me-R", 5, comps[1].set), "item:102:1234:::::::60")
  check("every set: Tank's chest", m.CompareLink("Me-R", 5, comps[2].set), "item:103")
  check("every set: no set given = worn", m.CompareLink("Me-R", 5), WORN[5])
  -- 103 (Sta 20) vs Caster 102 (Int 20, Frost): -100%; vs Tank's 103 itself: 0 -> nothing counts
  ITEMS[104] = { "INVTYPE_CHEST", 4, 1, 1, { Stamina = 30 } }   -- Tank: 20 -> 30 = +50%
  local u = m.LootUpgrade("Me-R", "item:104", "INVTYPE_CHEST", ITEMS[104][5])
  check("every set: best set wins", u.set.name, "Tank")
  check("every set: its scale", u.scale.name, "Tank")
  check("every set: percent", math.floor(u.pct + 0.5), 50)
  check("every set: text names the set", m.UpgradeText(u), "+50% Tank (Tank)")
  u = m.LootUpgrade("Me-R", "item:100", "INVTYPE_CHEST", ITEMS[100][5])
  -- Int 10: Caster (Frost) 20 -> 10 = -50%, Tank (Tank) 20 -> 1 = -95%: the smaller loss
  check("every set: no upgrade anywhere, best of them", u.set.name, "Caster")
  -- a set without a tied scale: the loot tab's scale
  db.setScale["Me-R"] = { Tank = "Tank" }
  db.lootScale["Me-R"] = "Frost"
  comps = m.Comparisons("Me-R", SCALES["Me-R"])
  check("untied set: all scales in tooltips", #comps[1].scales, 2)
  u = m.LootUpgrade("Me-R", "item:102", "INVTYPE_CHEST", ITEMS[102][5])
  check("untied set: loot tab's scale", u.scale.name, "Frost")
  db.compareSet["Me-R"], db.setScale["Me-R"], db.lootScale["Me-R"] = nil, nil, nil
  check("off again: one comparison, worn", m.Comparisons("Me-R", SCALES["Me-R"])[1].set, nil)

  -- no Equipment Manager on the client: nothing breaks, nothing changes
  local C = C_EquipmentSet
  C_EquipmentSet = nil
  fire("PLAYER_EQUIPMENT_CHANGED")
  check("no API: no sets", #m.SetsOf("Me-R"), 0)
  db.compareSet["Me-R"] = "Caster"
  check("no API: worn", m.CompareLink("Me-R", 5), WORN[5])
  C_EquipmentSet = C
  return ("pawn sets: %d checks ok"):format(#out)
end''')(mod))
