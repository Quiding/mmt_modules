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
  m.M = { enabled = true, db = { lootByUpgrade = true, lootMinGain = 1, lootScale = {}, compareSet = {}, scaleSet = {}, allScales = true },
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
  check("default: one comparison", #m.Comparisons("Me-R", SCALES["Me-R"]), 1)
  check("default: against what is worn", m.Comparisons("Me-R", SCALES["Me-R"])[1].set, false)
  check("default: all scales", #m.Comparisons("Me-R", SCALES["Me-R"])[1].scales, 2)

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

  -- loot ranking uses the set: 100 (Int 10) is a downgrade against the set's 102 (Int 20)
  local list = m.LootRanking("item:100", { "Me-R" })
  check("loot: no upgrade against the set", list[1].counts, false)
  db.compareSet["Me-R"] = nil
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
  db.scaleSet["Alt-R"] = { Shadow = "Shadow" }
  db.compareSet["Alt-R"] = nil
  check("Alt: Shadow scale against the set Shadow", m.ScaleSet("Alt-R", "Shadow").name, "Shadow")
  check("Alt: Holy as the character (worn)", m.ScaleSet("Alt-R", "Holy"), false)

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

  -- a set per scale: Frost against what is worn, Tank against the set Tank (as asked:
  -- Enhancement against the gear worn, Restoration against the set Heal)
  db.scaleSet["Me-R"] = { Frost = "", Tank = "Tank" }
  local comps = m.Comparisons("Me-R", SCALES["Me-R"])
  check("per scale: two comparisons", #comps, 2)
  check("per scale: Frost against what is worn", comps[1].set, false)
  check("per scale: only Frost there", #comps[1].scales .. comps[1].scales[1].name, "1Frost")
  check("per scale: Tank against the set Tank", comps[2].set.name .. ":" .. comps[2].scales[1].name, "Tank:Tank")
  check("per scale: worn = worn chest", m.CompareLink("Me-R", 5, false), WORN[5])
  check("per scale: Tank's chest", m.CompareLink("Me-R", 5, comps[2].set), "item:103")
  -- "what is worn" for a scale beats the character's set
  db.compareSet["Me-R"] = "Caster"
  check("worn beats the character's set", m.ScaleSet("Me-R", "Frost"), false)
  check("character's set for a scale without a choice", (function() db.scaleSet["Me-R"] = { Tank = "Tank" }; return m.ScaleSet("Me-R", "Frost").name end)(), "Caster")
  comps = m.Comparisons("Me-R", SCALES["Me-R"])
  check("Caster for Frost, Tank for Tank", comps[1].set.name .. "," .. comps[2].set.name, "Caster,Tank")
  -- both scales on the same set: one comparison
  db.scaleSet["Me-R"] = { Tank = "Caster" }
  check("same set: one comparison", #m.Comparisons("Me-R", SCALES["Me-R"]), 1)
  -- a set that no longer exists: what is worn
  db.scaleSet["Me-R"] = { Tank = "Gone" }
  check("set gone: worn", m.ScaleSet("Me-R", "Tank"), false)
  -- only the first scale without "every scale"
  db.allScales = false
  check("first scale only", #m.Comparisons("Me-R", SCALES["Me-R"])[1].scales, 1)
  db.allScales = true
  -- loot: the loot scale against its own choice
  db.compareSet["Me-R"] = nil
  db.scaleSet["Me-R"] = { Tank = "Tank" }
  db.lootScale["Me-R"] = "Tank"
  ITEMS[104] = { "INVTYPE_CHEST", 4, 1, 1, { Stamina = 30 } }   -- Tank set: 20 -> 30 = +50%
  local u = m.LootUpgrade("Me-R", "item:104", "INVTYPE_CHEST", ITEMS[104][5])
  check("loot: against the loot scale's set", u.set.name, "Tank")
  check("loot: percent", math.floor(u.pct + 0.5), 50)
  check("loot: text names the set", m.UpgradeText(u), "+50% Tank (Tank)")
  db.scaleSet["Me-R"] = { Tank = "" }
  db.compareSet["Me-R"] = "Caster"
  u = m.LootUpgrade("Me-R", "item:104", "INVTYPE_CHEST", ITEMS[104][5])
  check("loot: worn for the loot scale, not the character's set", u.set, nil)
  check("loot: worn chest (Int 5 -> 0.5)", u.old, 0.5)
  db.compareSet["Me-R"], db.scaleSet["Me-R"], db.lootScale["Me-R"] = nil, nil, nil
  check("off again: one comparison, worn", m.Comparisons("Me-R", SCALES["Me-R"])[1].set, false)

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
