"""MMT_PawnCompare/Loot.lua: master loot to the member an item is the biggest upgrade for, by the
Pawn scale chosen per character (Loot Distribution's MMT.RegisterLootChooser hook)."""
import os, sys
from lupa.lua51 import LuaRuntime
os.chdir(sys.argv[1])

lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute(r'''
-- items: id = { equipLoc, classID, subClassID, minLevel, stats }
ITEMS = {
  [100] = { "INVTYPE_CHEST", 4, 1, 1, { Intellect = 10 } },     -- cloth chest
  [101] = { "INVTYPE_CHEST", 4, 1, 1, { Intellect = 5 } },
  [102] = { "INVTYPE_CHEST", 4, 1, 1, { Intellect = 8 } },
  [103] = { "INVTYPE_CHEST", 4, 1, 1, { Intellect = 5.1 } },    -- +2% over 101
  [110] = { "INVTYPE_CHEST", 4, 4, 1, { Strength = 20 } },      -- plate chest
  [111] = { "INVTYPE_CHEST", 4, 4, 1, { Strength = 10, Stamina = 4 } },
  [120] = { "INVTYPE_FINGER", 4, 0, 40, { Intellect = 6, Strength = 6 } },  -- ring, level 40
  [121] = { "INVTYPE_FINGER", 4, 0, 1, { Intellect = 3 } },
  [122] = { "INVTYPE_FINGER", 4, 0, 1, { Intellect = 4 } },
  [130] = { "INVTYPE_CHEST", 4, 1, 1, { Spirit = 10 } },         -- nobody values Spirit
  [140] = { "INVTYPE_WEAPON", 2, 7, 1, { Strength = 10 } },     -- one-hand swords
  [141] = { "INVTYPE_WEAPON", 2, 7, 1, { Strength = 4 } },
  [142] = { "INVTYPE_WEAPONMAINHAND", 2, 0, 1, { Strength = 6 } },
  [143] = { "INVTYPE_WEAPON", 2, 7, 1, { Dps = 30 } },         -- only damage
  [200] = { nil, 7, 0, 1, { } },                                  -- trade good
}
local function Item(link) return ITEMS[tonumber(tostring(link):match("item:(%d+)"))] end
C_Item = { GetItemInfoInstant = function(link)
  local i = Item(link); if not i then return nil end
  return 1, "", "", i[1], 1, i[2], i[3]
end }
function GetItemInfo(link) local i = Item(link); if i then return "x", link, 3, 30, i[4] end end
function UnitLevel() return 60 end

EQUIP = {}
MMTDB = { moduleData = { ItemCompare = { equipment = EQUIP } } }
MMT = { IsSecret = function() return false end, IsSelf = function() return false end, IsOnline = function() return true end,
  status = {}, db = { team = {} } }
MEMBERS = { "Mage-A", "Warr-B", "Priest-C" }
function MMT.SortedMembers() return MEMBERS end
function MMT.FirstName(k) return (k:match("^[^-]+")) end
function MMT.Repr(k) return tostring(k) end
function MMT.Print() end
CHOOSERS = {}
function MMT.RegisterLootChooser(c) CHOOSERS[#CHOOSERS + 1] = c end
''')

mod = lua.eval(r'''function()
  local m = {}
  ON = {}
  m.M = { enabled = true, db = { lootByUpgrade = true, lootMinGain = 1, lootScale = {}, bopChat = true }, store = {}, Debug = function() end,
    On = function(_, e, fn) ON[e] = fn end }
  m.PawnReady = function() return true end
  SCALES = {}
  m.ScalesOf = function(key) return SCALES[key] end
  return m
end''')()
for f in ["Score.lua", "Proficiency.lua", "Loot.lua"]:
    lua.eval('function(src, name, m) assert(loadstring(src, name))("x", m) end')(
        open('MMT_PawnCompare/' + f, encoding='utf-8').read(), f, mod)

print(lua.eval(r'''function(m)
  -- item stats from the table above (Pawn's parsing is not part of this test)
  m.ItemStats = function(link) local i = ITEMS[tonumber(tostring(link):match("item:(%d+)"))]; return i and i[5], true end
  local db = m.M.db
  local function wear(key, items) local t = {}; for slot, id in pairs(items) do t[slot] = tostring(id) end; EQUIP[key] = { items = t } end
  local function reset()
    MMT.status = { ["Mage-A"] = { class = "MAGE", level = 60 }, ["Warr-B"] = { class = "WARRIOR", level = 60 },
      ["Priest-C"] = { class = "PRIEST", level = 60 } }
    SCALES["Mage-A"] = { scales = { { name = "Frost", values = { Intellect = 1 } } } }
    SCALES["Warr-B"] = { scales = { { name = "Arms", values = { Strength = 1 } }, { name = "Tank", values = { Stamina = 2, Strength = 0.5 } } } }
    SCALES["Priest-C"] = { scales = { { name = "Holy", values = { Intellect = 1 } } } }
    wear("Mage-A", { [5] = 101, [11] = 121, [12] = 122 })   -- chest Int 5, rings Int 3 / 4
    wear("Warr-B", { [5] = 111 })
    wear("Priest-C", { [5] = 102, [11] = 122, [12] = 122 }) -- chest Int 8
    db.lootByUpgrade, db.lootMinGain, db.lootScale = true, 1, {}
  end
  local function best(id, cands) return m.BestLootRecipient("item:" .. id, cands or MEMBERS) end
  local out = {}
  local function check(name, got, want)
    if got ~= want then error(("%s: got %s, want %s"):format(name, tostring(got), tostring(want))) end
    out[#out + 1] = name
  end

  reset()
  -- biggest upgrade in percent: Mage +100% (5 -> 10) beats Priest +25% (8 -> 10)
  local key, reason = best(100)
  check("biggest % upgrade", key, "Mage-A")
  check("reason names % and scale", reason, "Pawn: +100% Frost")
  -- only the candidates Loot Distribution offers (Mage too far away / bags full)
  check("only candidates", best(100, { "Warr-B", "Priest-C" }), "Priest-C")
  -- an empty slot beats any percentage
  EQUIP["Priest-C"].items[5] = nil
  check("empty slot first", best(100), "Priest-C")
  -- no equipment known for a member: left out
  EQUIP["Priest-C"] = nil
  check("unknown equipment left out", best(100), "Mage-A")

  reset()
  -- class can't use plate: the warrior gets it, even though the mage's scale ignores it
  check("plate to the warrior", best(110), "Warr-B")
  -- per-character scale: with "Tank" the warrior's old chest (10 Str, 4 Sta = 13) vs 20 Str (10) is a downgrade
  db.lootScale["Warr-B"] = "Tank"
  local k, why = best(110)
  check("chosen scale counts", k, nil)
  check("upgrade for nobody", why, "an upgrade for nobody")
  -- a scale name that no longer exists: back to the first scale
  db.lootScale["Warr-B"] = "Gone"
  check("missing scale falls back to the first", best(110), "Warr-B")

  reset()
  -- minimum gain: +2% is not enough with 5%, enough with 1%
  db.lootMinGain = 5
  check("below minimum gain", best(103, { "Mage-A" }), nil)
  db.lootMinGain = 1
  check("above minimum gain", best(103, { "Mage-A" }), "Mage-A")

  reset()
  -- ring: compared against the weaker ring; level 40 needed
  -- Mage: weaker ring Int 3 -> 6 = +100%; Priest: rings Int 4 -> 6 = +50%; Warrior: no rings = empty slot
  check("empty ring slot first", best(120), "Warr-B")
  MMT.status["Warr-B"].level = 30
  check("below required level left out", best(120), "Mage-A")

  reset()
  -- ties: team order (Priest first in this team order)
  wear("Mage-A", { [5] = 102 })
  MEMBERS = { "Priest-C", "Mage-A", "Warr-B" }
  check("tie: team order", best(100), "Priest-C")
  MEMBERS = { "Mage-A", "Warr-B", "Priest-C" }
  check("tie: team order (other order)", best(100), "Mage-A")

  reset()
  check("nobody values it", best(130), nil)
  local k2, why2 = best(200)
  check("not equippable", k2, nil)
  check("not equippable reason", why2, "not equippable")

  -- ranking for /mmtpc loot: best first, the warrior (plate only? no: cloth is fine) and reasons
  local list, skipped = m.LootRanking("item:110", MEMBERS)
  check("ranking: warrior first", list[1].key, "Warr-B")
  check("ranking: mage left out", skipped["Mage-A"], "class can't use it")

  -- M.TeamUpgrades for other modules (Disenchant Loot's junk check)
  reset()
  local up = m.M.TeamUpgrades("item:100")
  check("team upgrades: mage and priest", table.concat(up, ","), "Mage-A,Priest-C")
  check("team upgrades: nobody", #m.M.TeamUpgrades("item:130"), 0)
  check("team upgrades: not gear", #m.M.TeamUpgrades("item:200"), 0)
  m.M.enabled = false; check("team upgrades: module off", m.M.TeamUpgrades("item:100"), nil); m.M.enabled = true
  -- online members only: an offline one doesn't count
  m.M.db.upgradesOnline = true
  local isOnline = MMT.IsOnline
  MMT.IsOnline = function(k) return k ~= "Priest-C" end
  check("team upgrades: offline left out", table.concat(m.M.TeamUpgrades("item:100"), ","), "Mage-A")
  m.M.db.upgradesOnline = false
  check("option off: offline counts", table.concat(m.M.TeamUpgrades("item:100"), ","), "Mage-A,Priest-C")
  m.M.db.upgradesOnline = true
  MMT.IsOnline = isOnline

  -- after Loot Distribution's BOP line: who in the group it is the biggest upgrade for
  reset()
  SENT, TIMERS = {}, {}
  C_Timer = { After = function(_, fn) TIMERS[#TIMERS + 1] = fn end }
  function SendChatMessage(msg, channel) SENT[#SENT + 1] = channel .. ":" .. msg end
  function IsInRaid() return false end
  function UnitName() return "Me" end
  function UnitInParty() return true end
  function UnitInRaid() return false end
  MMT.RealName = function(k) return k end
  MMT.Resolve = function(s) return s == "Me" and "Me-R" or nil end
  local isSelf = MMT.IsSelf
  MMT.IsSelf = function(k) return k == "Me-R" end
  check("listens to party chat", type(ON.CHAT_MSG_PARTY), "function")
  ON.CHAT_MSG_PARTY("MMT: item:100 is BOP. Master Looter > please assign", "Me")
  for _, fn in ipairs(TIMERS) do fn() end
  check("one line", #SENT, 1)
  check("best first, by how much and the scale", SENT[1], "PARTY:Pawn: " .. m.BopLine("item:100"):sub(7))
  check("names the mage and the priest", SENT[1]:find("Mage") ~= nil and SENT[1]:find("Priest") ~= nil, true)
  check("percent shown", SENT[1]:find("%%") ~= nil, true)
  SENT, TIMERS = {}, {}
  ON.CHAT_MSG_PARTY("MMT: item:100 is BOP. Master Looter > please assign", "Someone")
  check("someone else's line: nothing", #TIMERS, 0)
  ON.CHAT_MSG_PARTY("hello item:100", "Me")
  check("other chat: nothing", #TIMERS, 0)
  ON.CHAT_MSG_PARTY("MMT: item:130 is BOP. Master Looter > please assign", "Me")
  for _, fn in ipairs(TIMERS) do fn() end
  check("upgrade for nobody", SENT[1], "PARTY:Pawn: an upgrade for nobody in the group")
  SENT, TIMERS = {}, {}
  ON.CHAT_MSG_PARTY("MMT: item:200 is BOP. Master Looter > please assign", "Me")
  check("not gear: nothing said", #TIMERS, 0)
  db.bopChat = false
  ON.CHAT_MSG_PARTY("MMT: item:100 is BOP. Master Looter > please assign", "Me")
  check("option off: nothing", #TIMERS, 0)
  db.bopChat = true
  MMT.IsSelf = isSelf

  -- the hook in Loot Distribution
  check("registered once", #CHOOSERS, 1)
  local c = CHOOSERS[1]
  check("chooser name", c.name, "PawnCompare")
  check("active while on", c.active(), true)
  check("choose picks", (c.choose("item:100", { "Mage-A", "Priest-C" }, { isQuest = false })), "Mage-A")
  check("quest items left to the rules", (c.choose("item:100", MEMBERS, { isQuest = true })), nil)
  db.lootByUpgrade = false
  check("off: not active", c.active(), false)
  db.lootByUpgrade = true
  m.PawnReady = function() return false end
  check("no Pawn: not active", c.active(), false)
  m.RegisterLoot()
  check("RegisterLoot again does nothing", #CHOOSERS, 1)
  -- a one-hander for a member with a weapon in each hand: the gain over each hand
  reset()
  wear("Warr-B", { [16] = 142, [17] = 141 })   -- main hand Str 6, off hand Str 4
  local arms = SCALES["Warr-B"].scales[1]
  local gain, old, empty, hands = m.Gain("Warr-B", "INVTYPE_WEAPON", ITEMS[140][5], arms)
  check("one-hander: weaker hand", gain, 6)
  check("one-hander: not empty", empty, false)
  check("main hand gain", hands and hands.mh, 4)
  check("off hand gain", hands and hands.oh, 6)
  wear("Warr-B", { [16] = 142 })               -- nothing in the off hand
  gain, old, empty, hands = m.Gain("Warr-B", "INVTYPE_WEAPON", ITEMS[140][5], arms)
  check("one weapon: no hands split", hands, nil)
  -- weapons the scale gives nothing for are not an empty slot
  wear("Mage-A", { [16] = 143, [17] = 143 })
  gain, old, empty = m.Gain("Mage-A", "INVTYPE_WEAPON", ITEMS[143][5], SCALES["Mage-A"].scales[1])
  check("worthless weapon: old 0", old, 0)
  check("worthless weapon: not empty", empty, false)
  wear("Mage-A", {})
  gain, old, empty = m.Gain("Mage-A", "INVTYPE_WEAPON", ITEMS[140][5], SCALES["Mage-A"].scales[1])
  check("no weapon: empty", empty, true)
  return ("pawn loot: %d checks ok"):format(#out)
end''')(mod))

# gear the spec or level wouldn't wear (specFit)
print(lua.eval(r'''function(m)
  local db = m.M.db
  ITEMS[150] = { "INVTYPE_SHIELD", 4, 6, 1, { Strength = 10 } }
  ITEMS[151] = { "INVTYPE_2HWEAPON", 2, 1, 1, { Strength = 20 } }
  ITEMS[152] = { "INVTYPE_CHEST", 4, 3, 1, { Strength = 10 } }
  MMT.status = { ["Sham-D"] = { class = "SHAMAN", level = 30 }, ["Warr-B"] = { class = "WARRIOR", level = 60 } }
  local enh, fury, resto = { name = "Shaman: Enhancement" }, { name = "Warrior: Fury" }, { name = "Shaman: Restoration" }
  local function w(key, id, scale) return m.WouldntWear(key, "item:" .. id, scale) end
  db.specFit = true
  assert(w("Sham-D", 152) == "mail from level 40", "mail below 40: " .. tostring(w("Sham-D", 152)))
  MMT.status["Sham-D"].level = 40
  assert(w("Sham-D", 152) == nil, "mail at 40")
  assert(w("Sham-D", 150, enh) == "no shield for this spec", "shield for Enhancement")
  assert(w("Sham-D", 150, resto) == nil, "shield for Restoration")
  assert(w("Warr-B", 151, fury) == "no two-hander for this spec", "2H for Fury")
  assert(w("Warr-B", 151, { name = "Warrior: Arms" }) == nil, "2H for Arms")
  assert(w("Warr-B", 150, fury) == "no shield for this spec", "shield for Fury")
  assert(w("Warr-B", 150, { name = "Warrior: Protection" }) == nil, "shield for Protection")
  assert(m.SpecSkips({ name = "Druid: Feral (Tank)" }, "item:151") == nil, "2H for a feral tank druid")
  -- Forever: druids use polearms, rogues one-handed axes (as Pawn has it)
  ITEMS[154] = { "INVTYPE_2HWEAPON", 2, 6, 1, { Agility = 20 } }
  ITEMS[155] = { "INVTYPE_WEAPON", 2, 0, 1, { Agility = 10 } }
  MMT.status["Druid-E"] = { class = "DRUID", level = 60 }
  MMT.status["Rogue-F"] = { class = "ROGUE", level = 60 }
  assert(m.CanUse("Druid-E", "item:154") == true, "polearm for a druid")
  assert(m.CanUse("Rogue-F", "item:155") == true, "1H axe for a rogue")
  assert(m.CanUse("Rogue-F", "item:154") == false, "no polearm for a rogue")
  assert(m.CanUse("Druid-E", "item:151") == false, "no 2H axe for a druid")
  assert(m.SpecSkips({ name = "Warrior: Tank" }, "item:151") == "no two-hander for this spec", "2H for a warrior tank")
  assert(m.SpecSkips({ name = "Ferret hunter" }, "item:150") == nil, "ret inside a word")
  ITEMS[153] = { "INVTYPE_HOLDABLE", 4, 0, 1, { Intellect = 10 } }
  assert(w("Sham-D", 153, enh) == "no off-hand item for this spec", "off-hand for Enhancement")
  assert(w("Sham-D", 153, resto) == nil, "off-hand for Restoration")
  assert(w("Sham-D", 153, { name = "Druid: Feral" }) == "no off-hand item for this spec", "off-hand for Feral")
  assert(w("Warr-B", 153) == "no off-hand item for this class", "off-hand for a warrior")
  assert(w("Sham-D", 153) == nil, "off-hand for a shaman, no scale")
  -- the loot ranking leaves them out with the reason
  SCALES["Warr-B"] = { scales = { { name = "Warrior: Fury", values = { Strength = 1 } } } }
  EQUIP["Warr-B"] = { items = { [16] = "141" } }
  local list, skipped = m.LootRanking("item:151", { "Warr-B" })
  assert(#list == 0 and skipped["Warr-B"] == "no two-hander for this spec", "ranking: " .. tostring(skipped["Warr-B"]))
  db.specFit = false
  assert(w("Warr-B", 151, fury) == nil, "setting off")
  return "spec / level fit ok"
end''')(mod))
