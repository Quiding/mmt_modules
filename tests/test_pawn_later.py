"""MMT_PawnCompare/Later.lua: Baganator category "Later upgrades" - bag gear this character
can't wear yet (level) that is an upgrade for one of its Pawn scales."""
import os, sys
from lupa.lua51 import LuaRuntime
os.chdir(sys.argv[1])

lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute(r'''
-- items: id = { equipLoc, classID, subClassID, minLevel, stats }
ITEMS = {
  [100] = { "INVTYPE_CHEST", 4, 1, 50, { Intellect = 20 } },  -- cloth, level 50, upgrade
  [101] = { "INVTYPE_CHEST", 4, 1, 1, { Intellect = 5 } },    -- worn chest
  [102] = { "INVTYPE_CHEST", 4, 1, 50, { Intellect = 2 } },   -- level 50, worse
  [103] = { "INVTYPE_CHEST", 4, 1, 20, { Intellect = 30 } },  -- wearable now, upgrade
  [104] = { "INVTYPE_CHEST", 4, 3, 1, { Intellect = 30 } },   -- mail, level 1 (mail from 40 for a hunter)
  [105] = { "INVTYPE_CHEST", 4, 4, 50, { Intellect = 30 } },  -- plate: class can't use it
  [200] = { nil, 7, 0, 1, {} },                               -- trade good
  [106] = { "INVTYPE_CHEST", 4, 1, 50, { Intellect = 20 } },  -- not loaded yet
}
UNLOADED = { [106] = true }
local function Item(link) return ITEMS[tonumber(tostring(link):match("item:(%d+)"))] end
C_Item = { GetItemInfoInstant = function(link)
  local i = Item(link); if not i then return nil end
  return 1, "", "", i[1], 1, i[2], i[3]
end }
function GetItemInfo(link)
  local id = tonumber(tostring(link):match("item:(%d+)"))
  local i = ITEMS[id]
  if i and not UNLOADED[id] then return "x", link, 3, 30, i[4] end
end
LEVEL = 30
function UnitLevel() return LEVEL end
CLASS = "MAGE"
function UnitClass() return "x", CLASS end
WORN = { [5] = "item:101" }
function GetInventoryItemLink(_, slot) return WORN[slot] end
BAG = {}
C_Container = { GetContainerItemLink = function(bag, slot) return bag == 0 and BAG[slot] or nil end,
  GetContainerNumSlots = function(bag) return bag == 0 and 10 or 0 end }
TIMERS = {}
C_Timer = { After = function(_, fn) TIMERS[#TIMERS + 1] = fn end }
function GetTime() return 0 end

MMT = { IsSecret = function() return false end, IsOnline = function() return true end, status = {}, db = { team = {} } }
function MMT.IsSelf(k) return k == "Me-R" end
function MMT.PlayerFull() return "Me-R" end
function MMT.SortedMembers() return { "Me-R" } end
function MMT.FirstName(k) return (k:match("^[^-]+")) end
function MMT.Repr(k) return tostring(k) end
function MMT.Fire() end

-- Baganator: profile, import makes the category, refresh counted
REFRESH = 0
BAGANATOR_CURRENT_PROFILE = "DEFAULT"
BAGANATOR_CONFIG = { Profiles = { DEFAULT = { custom_categories = {}, category_modifications = {
  other = { addedItems = { ["i:100"] = true } } } } } }
Baganator = { API = {
  ImportString = function(s, name)
    IMPORTED = s
    BAGANATOR_CONFIG.Profiles.DEFAULT.custom_categories["c1"] = { name = name, search = "" }
  end,
  RequestLayoutUpdate = function() REFRESH = REFRESH + 1 end,
  RequestItemButtonsRefresh = function() end,
} }
C_EncodingUtil = { SerializeCBOR = function(t) return "cbor" end, CompressString = function(s) return s end,
  EncodeBase64 = function(s) return s end }
''')

mod = lua.eval(r'''function()
  local m = {}
  ON, LISTEN = {}, {}
  m.M = { enabled = true, db = { laterCategory = true, allScales = false, specFit = true, compareSet = {}, scaleSet = {} },
    store = {}, Debug = function() end,
    On = function(_, e, fn) ON[e] = ON[e] or {}; table.insert(ON[e], fn) end,
    Listen = function(_, e, fn) LISTEN[e] = LISTEN[e] or {}; table.insert(LISTEN[e], fn) end,
    Heartbeat = function() end }
  m.PawnReady = function() return true end
  SCALES = { ["Me-R"] = { scales = { { name = "Fire", values = { Stamina = 1 } }, { name = "Frost", values = { Intellect = 1 } } } } }
  m.ScalesOf = function(key) return SCALES[key] end
  m.Escape = function(s) return s end
  m.Unescape = function(s) return s end
  return m
end''')()
for f in ["Sets.lua", "Score.lua", "Proficiency.lua", "Later.lua"]:
    lua.eval('function(src, name, m) assert(loadstring(src, name))("x", m) end')(
        open('MMT_PawnCompare/' + f, encoding='utf-8').read(), f, mod)

print(lua.eval(r'''function(m)
  m.ItemStats = function(link)
    local id = tonumber(tostring(link):match("item:(%d+)"))
    if UNLOADED[id] then return nil end
    local i = ITEMS[id]; return i and i[5], true
  end
  local out = {}
  local function check(name, got, want)
    if got ~= want then error(("%s: got %s, want %s"):format(name, tostring(got), tostring(want))) end
    out[#out + 1] = name
  end
  local p = BAGANATOR_CONFIG.Profiles.DEFAULT
  local function added() local t = {}; for k in pairs(p.category_modifications.c1 and p.category_modifications.c1.addedItems or {}) do t[#t + 1] = k end; table.sort(t); return table.concat(t, ",") end

  check("level 50 upgrade: later", m.IsLaterUpgrade("item:100"), true)
  check("level 50 but worse: no", m.IsLaterUpgrade("item:102"), false)
  check("wearable now: no", m.IsLaterUpgrade("item:103"), false)
  check("class can't use it: no", m.IsLaterUpgrade("item:105"), false)
  check("not gear: no", m.IsLaterUpgrade("item:200"), false)
  check("not loaded: can't tell", m.IsLaterUpgrade("item:106"), nil)
  -- the second scale counts too, even with only the first shown in tooltips (Fire, the first, values no Intellect)
  check("not only the first scale", m.M.db.allScales == false and m.IsLaterUpgrade("item:100"), true)

  -- the category: made on the first pass with something to show, then kept to the later upgrades
  BAG = { "item:100", "item:102", "item:103", "item:200" }
  check("first pass changes", m.LaterSync(), true)
  check("category made by import", IMPORTED ~= nil, true)
  check("only the later upgrade", added(), "i:100")
  check("out of the category it was put into by hand", p.category_modifications.other.addedItems["i:100"], nil)
  check("bags redrawn", REFRESH > 0, true)
  check("second pass: nothing to do", m.LaterSync(), false)
  -- put in by hand: taken out again
  p.category_modifications.c1.addedItems["i:103"] = true
  m.LaterSync()
  check("hand-added item taken out", added(), "i:100")
  -- the character reaches the level: back to its usual category
  LEVEL = 50
  m.LaterSync()
  check("level reached: out", added(), "")
  LEVEL = 30
  m.LaterSync()
  check("back in", added(), "i:100")
  -- item still loading: looked at again later
  BAG = { "item:100", "item:106" }
  TIMERS = {}
  m.LaterSync()
  check("loading: waiting counted", m.later.waiting, 1)
  check("loading: another look planned", #TIMERS, 1)
  UNLOADED[106] = nil
  TIMERS[1]()
  check("loaded: in too", added(), "i:100,i:106")

  -- mail before 40 for a hunter: later too
  CLASS = "HUNTER"
  check("mail before 40: later", m.IsLaterUpgrade("item:104"), true)
  LEVEL = 40
  check("mail at 40: now", m.IsLaterUpgrade("item:104"), false)
  LEVEL, CLASS = 30, "MAGE"

  -- the scale's own set counts (Equipment Sets): against a set chest of Int 25, 100 (Int 20) is no upgrade
  m.SetsOf = function() return { { name = "Caster", items = { [5] = "103" } } } end
  m.M.db.compareSet["Me-R"] = "Caster"
  check("against the set: no upgrade", m.IsLaterUpgrade("item:100"), false)
  m.M.db.compareSet["Me-R"] = nil

  -- switched off: the category emptied, nothing kept
  m.M.db.laterCategory = false
  m.LaterClear()
  check("off: emptied", added(), "")
  check("off: no pass", m.LaterSync(), false)
  check("off: still empty", added(), "")
  m.M.db.laterCategory = true

  -- /mmtpc later: why each item the character can't wear yet is or isn't a later upgrade
  PRINTED = {}
  MMT.Print = function(fmt, ...) PRINTED[#PRINTED + 1] = fmt:format(...) end
  BAG = { "item:100", "item:102", "item:103" }
  m.LaterReport()
  local all = table.concat(PRINTED, " | ")
  check("report: option on", all:find("Later upgrades |cff55ff55on", 1, true) ~= nil, true)
  check("report: 100 later", all:find("item:100: needs level 50 - |cff55ff55later upgrade", 1, true) ~= nil, true)
  check("report: 102 no upgrade", all:find("item:102: needs level 50 - no upgrade for any scale", 1, true) ~= nil, true)
  check("report: 103 wearable, not listed", all:find("item:103", 1, true), nil)

  -- no Baganator: nothing
  local B = Baganator
  Baganator = nil
  check("no Baganator: nothing", m.LaterSync(), false)
  Baganator = B
  return ("pawn later upgrades: %d checks ok"):format(#out)
end''')(mod))
