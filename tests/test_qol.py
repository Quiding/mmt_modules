"""MMT_QoL: two clients, Anna and Bob, each with stand-ins for Dejunk (its saved
state + DejunkApi listener, and its in-memory list copy that it saves over the
state) and Baganator (its profile config + API). Changes on one reach the
other, changes taken are not sent back, bulk changes aren't sent.
ForeverAuras: a stand-in ForeverAurasAPI (GetAuras / ExportAura / DecodeAuraString /
ImportAura, refusing while another import window is open or in combat): one aura, a
group in two parts delivered out of order, "all" to the team, ask / straight import,
waiting for an open import window and for combat, "only the FTL leader".
EllesmereUI: a stand-in with its profile export / interactive import / full account
functions: a profile in parts, a busy import page, the full account always asked and
confirmed in its own popup, straight import without ask.
SmartBuff: its alert function hooked, once a minute per target + buff, shown on the
leader / everyone / nowhere."""
import os, sys
from lupa.lua51 import LuaRuntime
os.chdir(sys.argv[1])

STUBS = r'''
local function copy(t) if type(t) ~= "table" then return t end local r = {} for k, v in pairs(t) do r[k] = copy(v) end return r end
EVENTS, LISTEN, SENT, PRINTS, DIALOG, REFRESHED, IMPORTED, SLASHED = {}, {}, {}, {}, nil, 0, nil, nil
LOADED = { Dejunk = true, Baganator = true }
MMT = {
  CopyTable = copy, IsSecret = function() return false end, UI = {},
  ConfigHelpers = { COL_W = 330, COL2_X = 366, PAGE_W = 698 },
  ToggleConfig = function() end,
}
function MMT.Print(fmt, ...) PRINTS[#PRINTS + 1] = select("#", ...) > 0 and fmt:format(...) or fmt end
function MMT.FullDisplay(k) return (k:gsub("-", " ")) end
function MMT.SendToTeam(msg) assert(#msg < 250, "message too long: " .. #msg); SENT[#SENT + 1] = msg end
function MMT.SendLong(msg) SENT[#SENT + 1] = msg end
function MMT.RegisterLootSkip(sk) LOOTSKIP = sk end
-- frames: every method does nothing, Create* gives another such object (Transfers.lua's bars)
local function Obj()
  local shown   -- (Show / Hide / IsShown remember; nil until one is called)
  local o = { Show = function() shown = true end, Hide = function() shown = false end, IsShown = function() return shown end }
  return setmetatable(o, { __index = function(_, k)
    if type(k) == "string" and k:find("^Create") then return function() return Obj() end end
    if k == "GetPoint" then return function() return nil end end
    return function() end
  end })
end
CreateFrame = CreateFrame or function() return Obj() end
function MMT.UI.Confirm(text, accept, onAccept, cancel, onCancel) DIALOG = { text = text, ok = onAccept, no = onCancel } end
function MMT.NewModule(def)
  local M = def
  M.enabled = true
  M.db = copy(def.defaults)
  for _, k in ipairs({ "dejunk", "baganator", "mlist", "ahshare", "fjshare", "auras", "eui", "smartbuff", "nx", "msync" }) do M.db[k] = true end  -- the features under test: switched on (they start off)
  M.store = {}
  function M:On(ev, fn) local old = EVENTS[ev]; EVENTS[ev] = old and function(...) old(...); fn(...) end or fn end
  function M:Listen(ev, fn) LISTEN[ev] = fn end
  function M:Debug() end
  return M
end
function DELIVER(from, msg) LISTEN.TEAM_MESSAGE(from, from, msg) end
RELOADS, COMBAT = 0, false
C_UI = { Reload = function() RELOADS = RELOADS + 1 end }
function InCombatLockdown() return COMBAT end
C_Timer = { After = function(_, fn) fn() end, NewTicker = function() return { Cancel = function() end } end }
C_AddOns = {
  IsAddOnLoaded = function(n) return LOADED[n] == true end,
  GetAddOnInfo = function(n) return n, n, "", false, LOADED[n] == nil and "MISSING" or "DISABLED" end,
}
C_Item = { GetItemInfo = function(id) if id == 2589 then return "Linen Cloth", "[Linen Cloth]" end end }
function UnitName() return (ME:match("^[^-]+")) end
function GetNormalizedRealmName() return "Realm" end
SlashCmdList = {}

-- Dejunk: state in its saved variable (rewritten as a shallow copy on every
-- change, the list tables are the store's), and its own copy of the lists
DJ_LISTENERS = {}
DejunkApi = { Events = { StateUpdated = "StateUpdated", BagsUpdated = "BagsUpdated" } }
function DejunkApi:AddListener(fn) DJ_LISTENERS[#DJ_LISTENERS + 1] = fn end
local function set(...) local t = {} for _, v in ipairs({...}) do t[tostring(v)] = true end return t end
DJ = { global = { inclusions = set(), exclusions = set() },
       profiles = { characterMap = {}, profileMap = {
         DEFAULT_PROFILE = { settings = { inclusions = set(), exclusions = set() } },
         other = { settings = { inclusions = set(111, 112), exclusions = set() } } } } }
DJ_CACHE = { GI = {}, GE = {}, PI = {}, PE = {} }   -- what Dejunk's list objects hold
local function where(k)
  local p = DJ.profiles.profileMap[DJ.profiles.characterMap[UnitName() .. "-Realm"] or "DEFAULT_PROFILE"].settings
  if k == "GI" then return DJ.global, "inclusions" elseif k == "GE" then return DJ.global, "exclusions"
  elseif k == "PI" then return p, "inclusions" else return p, "exclusions" end
end
function DJ_FIRE()
  local sv = copy(DJ); sv.global = DJ.global; sv.profiles = { characterMap = DJ.profiles.characterMap, profileMap = DJ.profiles.profileMap }
  __DEJUNK_ADDON_V3_SAVED_VARIABLES__ = sv
  for _, fn in ipairs(DJ_LISTENERS) do fn("StateUpdated") end
end
-- like Dejunk's Lists:Add: on the list, off the opposite, each list saves a copy of its own items
local OPP = { GI = "GE", GE = "GI", PI = "PE", PE = "PI" }
function DJ_SAVE(k) local t, f = where(k); t[f] = copy(DJ_CACHE[k]) end
function DJ_ADD(k, id) id = tostring(id); DJ_CACHE[k][id] = true; DJ_CACHE[OPP[k]][id] = nil; DJ_SAVE(OPP[k]); DJ_SAVE(k); DJ_FIRE() end
function DJ_DEL(k, id) DJ_CACHE[k][tostring(id)] = nil; DJ_SAVE(k); DJ_FIRE() end
function DJ_HAS(k, id) local t, f = where(k); return t[f][tostring(id)] == true end
-- Dejunk's hidden key binding buttons: the item in GameTooltip on / off a list (like its Lists:Add / :Remove)
NOW = 1000
function GetTime() return NOW end
TIP = { shown = false }
GameTooltip = {
  SetOwner = function(_, owner) TIP.owner = owner; TIP.item = nil; TIP.shown = true end,
  SetItemByID = function(_, id) TIP.item = id end,
  GetItem = function() if TIP.item then return "x", "item:" .. TIP.item end end,
  Hide = function() TIP.shown = false; TIP.item = nil end,
  IsShown = function() return TIP.shown end,
  GetOwner = function() return TIP.owner end,
}
UIParent = {}
CLICKS = 0
function DJ_BUTTONS()
  local names = { GI = "GlobalInclusions", GE = "GlobalExclusions", PI = "ProfileInclusions", PE = "ProfileExclusions" }
  for k, n in pairs(names) do
    _G["DejunkKeybinding_addTo" .. n] = { Click = function()
      CLICKS = CLICKS + 1; assert(TIP.item, "no item in the tooltip")
      if not DJ_CACHE[k][tostring(TIP.item)] then DJ_ADD(k, TIP.item) end end }
    _G["DejunkKeybinding_removeFrom" .. n] = { Click = function()
      CLICKS = CLICKS + 1; assert(TIP.item, "no item in the tooltip")
      if DJ_CACHE[k][tostring(TIP.item)] then DJ_DEL(k, TIP.item) end end }
  end
end

-- Baganator: profile config, its Config.Set stores a copy
BAGANATOR_CURRENT_PROFILE = "DEFAULT"
BAGANATOR_CONFIG = { Profiles = { DEFAULT = { category_modifications = {}, custom_categories = {},
  category_display_order = { "default_junk" }, category_sections = {}, category_hidden = {} } } }
function BG() return BAGANATOR_CONFIG.Profiles[BAGANATOR_CURRENT_PROFILE] end
function BG_MOVE(item, from, to)   -- like Baganator's CategoryAddItemEnd
  local mods = BG().category_modifications
  if from and mods[from] and mods[from].addedItems then mods[from].addedItems[item] = nil end
  if to then mods[to] = mods[to] or {}; mods[to].addedItems = mods[to].addedItems or {}; mods[to].addedItems[item] = true end
  BG().category_modifications = copy(mods)
end
function BG_IN(src, item) local m = BG().category_modifications[src]; return m and m.addedItems and m.addedItems[item] == true or false end
Baganator = { API = {
  RequestItemButtonsRefresh = function() REFRESHED = REFRESHED + 1 end,
  RequestLayoutUpdate = function() end,
  ImportString = function(text) IMPORTED = text end,
} }
SlashCmdList.Baganator = function(msg) SLASHED = msg end
C_EncodingUtil = { SerializeCBOR = function(t) assert(t.addon == "Baganator" and t.kind == "categories"); return "cbor" end,
  CompressString = function(s) return s .. "z" end, EncodeBase64 = function(s) return "QUJD" end }
'''

def client(me):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('ME = "%s"' % me)
    lua.execute(STUBS)
    mod = lua.eval('{}')
    toc = [l.strip() for l in open('MMT_QoL/MMT_QoL.toc', encoding='utf-8') if l.strip().endswith('.lua')]
    for f in toc:
        src = open('MMT_QoL/' + f, encoding='utf-8').read()
        lua.eval('function(src, name, m) assert(loadstring(src, name))("x", m) end')(src, 'MMT_QoL/' + f, mod)
    # at load (before Dejunk reads its saved variables at login) the unbound add / remove bindings got a chord
    print(lua.eval(r'''function(m)
      local kb = __DEJUNK_ADDON_V3_SAVED_VARIABLES__.global.keybindings
      assert(kb.addToGlobalInclusions == "ALT-CTRL-SHIFT-F13" and kb.removeFromProfileExclusions == "ALT-CTRL-SHIFT-F20", "chords")
      assert(kb.toggleMainWindow == nil, "touched another binding")
      return ME .. ": Dejunk bindings got their chords"
    end''')(mod))
    lua.eval('function(m) m.M.OnEnable(m.M); DJ_FIRE(); m.BaganatorTick() end')(mod)
    return lua, mod

A, amod = client("Anna-Smith")
B, bmod = client("Bob-Stone")

def take(lua):
    msgs = lua.eval('function() local t = SENT; SENT = {} return t end')()
    return [msgs[i] for i in range(1, len(msgs) + 1)]

def deliver(msgs, lua, frm):
    for m in msgs: lua.eval('DELIVER')(frm, m)

def run(lua, mod, code):
    print(lua.eval(code)(mod))

# --- Dejunk -------------------------------------------------------------
run(B, bmod, r'''function(m)
  DJ_ADD("GI", 2589)
  assert(#SENT == 1 and SENT[1] == "QDJ:+GI2589", "add: " .. tostring(SENT[1]))
  return "Bob: added Linen Cloth to junk, sent"
end''')
deliver(take(B), A, "Bob-Stone")
run(A, amod, r'''function(m)
  assert(DJ_HAS("GI", 2589), "not on Anna's junk list")
  assert(PRINTS[#PRINTS]:find("[Linen Cloth] to junk (global)", 1, true), "chat: " .. tostring(PRINTS[#PRINTS]))
  -- taken changes are not sent back
  DJ_FIRE(); assert(#SENT == 0, "echo: " .. tostring(SENT[1]))
  -- Anna's Dejunk saves its own copy (without 2589) when she adds an item: 2589 is put back, only hers is sent
  DJ_ADD("GI", 999)
  assert(DJ_HAS("GI", 2589) and DJ_HAS("GI", 999), "Dejunk's save lost the team's item")
  assert(#SENT == 1 and SENT[1] == "QDJ:+GI999", "after Dejunk's save: " .. table.concat(SENT, " | "))
  return "Anna: taken, kept over Dejunk's own save, no echo"
end''')
deliver(take(A), B, "Anna-Smith")
run(B, bmod, r'''function(m)
  assert(DJ_HAS("GI", 999), "Bob didn't take 999")
  -- moved to "not junk": one "+" (Dejunk takes it off junk itself)
  DJ_ADD("GE", 2589)
  assert(#SENT == 1 and SENT[1] == "QDJ:+GE2589", "move: " .. table.concat(SENT, " | "))
  return "Bob: moved to not junk"
end''')
deliver(take(B), A, "Bob-Stone")
run(A, amod, r'''function(m)
  assert(DJ_HAS("GE", 2589) and not DJ_HAS("GI", 2589), "move not mirrored")
  DJ_FIRE(); assert(#SENT == 0, "echo after move")
  return "Anna: moved too"
end''')
run(B, bmod, r'''function(m)
  -- 999 came from Anna: Bob's Dejunk doesn't know it until a /reload, so Dejunk saving
  -- its copy (without 999) is no removal
  DJ_ADD("GI", 1234)
  assert(DJ_HAS("GI", 999) and #SENT == 1 and SENT[1] == "QDJ:+GI1234", "own save dropped 999: " .. table.concat(SENT, " | "))
  SENT = {}
  -- after a /reload Dejunk knows it (and our "pending" is gone): a real removal
  DJ_CACHE.GI["999"] = true
  m.DejunkReloaded()
  DJ_DEL("GI", 999)
  assert(#SENT == 1 and SENT[1] == "QDJ:-GI999", "remove: " .. table.concat(SENT, " | "))
  return "Bob: Dejunk's own save kept 999, removal after reload sent"
end''')
msgs = take(B)
run(A, amod, r'''function(m)
  m.M.db.djRemove = false
  return "Anna: removals off"
end''')
deliver(msgs, A, "Bob-Stone")
run(A, amod, r'''function(m)
  assert(DJ_HAS("GI", 999), "removal taken while off")
  m.M.db.djRemove = true
  -- ask first: a dialog, applied on accept
  m.M.db.djAsk = true
  DELIVER("Bob-Stone", "QDJ:-GI999")
  assert(DIALOG and DIALOG.text:find("Bob Stone sent 1 Dejunk lists change", 1, true), "no dialog: " .. tostring(DIALOG and DIALOG.text))
  assert(DJ_HAS("GI", 999), "applied before asking")
  DIALOG.ok(); assert(not DJ_HAS("GI", 999), "not applied on accept")
  DIALOG = nil
  m.M.db.djAsk = false
  return "Anna: removal option + ask ok"
end''')
run(B, bmod, r'''function(m)
  -- many at once (an import): not sent
  for i = 1, 11 do DJ_CACHE.GI[tostring(5000 + i)] = true end
  DJ_SAVE("GI"); DJ_FIRE()
  assert(#SENT == 0, "bulk sent")
  assert(PRINTS[#PRINTS]:find("11 Dejunk list changes", 1, true), "no bulk note")
  -- another profile: its lists are no change
  DJ.profiles.characterMap["Bob-Realm"] = "other"; DJ_FIRE()
  assert(#SENT == 0, "profile switch sent: " .. tostring(SENT[1]))
  DJ.profiles.characterMap["Bob-Realm"] = nil; DJ_FIRE()
  assert(#SENT == 0, "profile switch back sent")
  -- profile lists on, the whole lists once
  DJ_ADD("PI", 777); SENT = {}
  local f
  for _, x in ipairs(m.features) do if x.key == "dejunk" then f = x end end
  assert(f.commands.send())
  assert(#SENT == 1 and SENT[1]:find("^QDJL:GI=") and SENT[1]:find("PI=777", 1, true), "send all: " .. tostring(SENT[1]))
  return "Bob: bulk not sent, profile switch quiet, whole lists sent"
end''')
deliver(take(B), A, "Bob-Stone")
run(A, amod, r'''function(m)
  assert(DJ_HAS("GI", 5001) and DJ_HAS("GI", 5011) and DJ_HAS("PI", 777), "merge")
  assert(DJ_HAS("GE", 2589), "merge removed something")
  DJ_FIRE(); assert(#SENT == 0, "merge echoed")
  -- profile lists off: a PI change is neither taken nor sent
  m.M.db.djProfile = false
  DELIVER("Bob-Stone", "QDJ:+PI888"); assert(not DJ_HAS("PI", 888), "profile change taken while off")
  DJ_ADD("PI", 889); assert(#SENT == 0, "profile change sent while off")
  m.M.db.djProfile = true
  -- Dejunk not loaded: nothing taken, the feature reads as off
  LOADED.Dejunk = false
  DELIVER("Bob-Stone", "QDJ:+GI4444"); assert(not DJ_HAS("GI", 4444), "taken without Dejunk")
  assert(m.Active(m.features[1]) == false, "active without Dejunk")
  local ok, why = m.AddonState("Dejunk"); assert(not ok and why:find("switched off"), tostring(why))
  LOADED.Dejunk = nil; ok, why = m.AddonState("Dejunk"); assert(why:find("not installed"), tostring(why))
  LOADED.Dejunk = true
  -- the push again: everything is there, the line says Dejunk shows it after a reload
  DELIVER("Bob-Stone", "QDJL:GI=5001;GE=;PI=;PE=")
  assert(PRINTS[#PRINTS]:find("have them all already", 1, true) and PRINTS[#PRINTS]:find("/reload", 1, true), "nothing new line: " .. PRINTS[#PRINTS])
  return "Anna: merged, profile option, missing addon ok"
end''')
run(B, bmod, r'''function(m)
  -- Bob took nothing since his reload: the team reload leaves him alone, Anna (who took changes) reloads
  assert(m.features[1].commands.reload() and SENT[#SENT] == "QDJR:", "reload not sent")
  SENT = {}
  DELIVER("Anna-Smith", "QDJR:"); assert(RELOADS == 0, "Bob reloaded without changes")
  return "Bob: asked the team to reload"
end''')
run(A, amod, r'''function(m)
  COMBAT = true
  DELIVER("Bob-Stone", "QDJR:"); assert(RELOADS == 0, "reloaded in combat")
  COMBAT = false; EVENTS.PLAYER_REGEN_ENABLED(); assert(RELOADS == 1, "no reload after combat")
  DELIVER("Bob-Stone", "QDJR:"); assert(RELOADS == 2, "no reload")
  return "Anna: reloads for Dejunk (after combat)"
end''')

# --- Dejunk right away, through its key binding buttons --------------------
run(A, amod, r'''function(m)
  DJ_BUTTONS(); SENT = {}; PRINTS = {}
  DELIVER("Bob-Stone", "QDJ:+GI3000")
  assert(CLICKS == 1 and DJ_CACHE.GI["3000"] and DJ_HAS("GI", 3000), "not added through Dejunk")
  assert(not PRINTS[#PRINTS]:find("/reload", 1, true), "still says reload: " .. PRINTS[#PRINTS])
  assert(#SENT == 0, "echo: " .. tostring(SENT[1]))
  assert(not TIP.shown, "tooltip left open")
  -- moved to not junk: Dejunk takes it off junk itself, nothing sent back
  DELIVER("Bob-Stone", "QDJ:+GE3000")
  assert(DJ_CACHE.GE["3000"] and not DJ_CACHE.GI["3000"] and #SENT == 0, "move: " .. tostring(SENT[1]))
  DELIVER("Bob-Stone", "QDJ:-GE3000")
  assert(not DJ_CACHE.GE["3000"] and not DJ_HAS("GE", 3000) and #SENT == 0, "remove")
  -- the player hovers something: waits, then does it anyway
  TIP.shown, TIP.owner = true, "SomeBagSlot"
  DELIVER("Bob-Stone", "QDJ:+GI3001")
  assert(DJ_CACHE.GI["3001"], "never applied while the tooltip was up")
  -- one sent by a team member before the buttons (in the saved state only): the push now puts it into Dejunk
  assert(DJ_HAS("GI", 5011) and not DJ_CACHE.GI["5011"], "setup")
  DELIVER("Bob-Stone", "QDJL:GI=5011;GE=;PI=;PE=")
  assert(DJ_CACHE.GI["5011"] and #SENT == 0, "pending item not pushed into Dejunk")
  -- Anna's own change still goes out
  DJ_ADD("GI", 3002); assert(#SENT == 1 and SENT[1] == "QDJ:+GI3002", "own change: " .. tostring(SENT[1]))
  -- option off: the saved state again
  m.M.db.djLive = false; SENT = {}
  local c = CLICKS
  DELIVER("Bob-Stone", "QDJ:+GI3003")
  assert(CLICKS == c and DJ_HAS("GI", 3003) and not DJ_CACHE.GI["3003"], "used the button while off")
  m.M.db.djLive = true
  return "Anna: changes go into Dejunk right away, no echo"
end''')

# --- Baganator ----------------------------------------------------------
# (the Junk <-> Dejunk link is tested on its own at the end)
for lua, mod in ((A, amod), (B, bmod)):
    lua.eval('function(m) m.M.db.junkLink = false end')(mod)
run(B, bmod, r'''function(m)
  SENT = {}
  BG().custom_categories["1"] = { name = "Trash; mine", search = "" }
  BG_MOVE("i:2589", nil, "default_junk"); m.BaganatorTick()
  assert(#SENT == 1 and SENT[1] == "QBG:+i:2589=default_junk", "add: " .. tostring(SENT[1]))
  return "Bob: put Linen Cloth into Junk"
end''')
deliver(take(B), A, "Bob-Stone")
run(A, amod, r'''function(m)
  assert(BG_IN("default_junk", "i:2589"), "not in Anna's Junk")
  assert(REFRESHED > 0, "no redraw")
  m.BaganatorTick(); for i = 1, 5 do m.BaganatorTick() end
  assert(#SENT == 0, "echo: " .. tostring(SENT[1]))
  BG().custom_categories["3"] = { name = "Trash; mine", search = "" }
  return "Anna: in Junk, redrawn, no echo"
end''')
run(B, bmod, r'''function(m)
  -- a move to a custom category: out of Junk, into it by name
  BG_MOVE("i:2589", "default_junk", "1"); m.BaganatorTick()
  assert(#SENT == 1 and SENT[1] == "QBG:-i:2589=default_junk;+i:2589=c:Trash%3B mine", "move: " .. tostring(SENT[1]))
  return "Bob: moved to his custom category"
end''')
deliver(take(B), A, "Bob-Stone")
run(A, amod, r'''function(m)
  assert(BG_IN("3", "i:2589") and not BG_IN("default_junk", "i:2589"), "move not mirrored by name")
  m.BaganatorTick(); assert(#SENT == 0, "echo after move")
  -- Junk only: other categories are neither taken nor sent
  m.M.db.bgScope = "JUNK"
  DELIVER("Bob-Stone", "QBG:+i:3000=c:Trash%3B mine"); assert(not BG_IN("3", "i:3000"), "taken outside Junk")
  BG_MOVE("i:3001", nil, "3"); m.BaganatorTick(); assert(#SENT == 0, "sent outside Junk")
  m.M.db.bgScope = "ALL"
  -- a category this character doesn't have: a note, nothing else
  DELIVER("Bob-Stone", "QBG:+i:3002=c:Nope"); assert(PRINTS[#PRINTS]:find("\"Nope\"", 1, true), "no missing note")
  -- Baganator's own copy keeps what was taken
  BG_MOVE("i:3003", nil, "default_junk"); m.BaganatorTick()
  assert(BG_IN("3", "i:2589") and #SENT == 1 and SENT[1] == "QBG:+i:3003=default_junk", "after own change: " .. tostring(SENT[1]))
  -- Pawn Compare's "Later upgrades" is this character's own: not sent, not taken
  BG().custom_categories["9"] = { name = "Later upgrades", search = "" }
  local sent = SENT; SENT = {}
  BG_MOVE("i:3100", nil, "9"); m.BaganatorTick(); for i = 1, 5 do m.BaganatorTick() end
  assert(#SENT == 0, "later upgrade sent: " .. tostring(SENT[1]))
  DELIVER("Bob-Stone", "QBG:-i:3100=c:Later upgrades"); assert(BG_IN("9", "i:3100"), "later upgrade taken out by the team")
  DELIVER("Bob-Stone", "QBG:+i:3101=c:Later upgrades"); assert(not BG_IN("9", "i:3101"), "team's later upgrade taken")
  DELIVER("Bob-Stone", "QBG:+i:3100=default_junk"); assert(BG_IN("9", "i:3100"), "moved out of later upgrades by the team")
  BG_MOVE("i:3100", "9", nil); BG_MOVE("i:3100", "default_junk", nil); m.BaganatorTick(); SENT = sent
  BG().custom_categories["9"] = nil
  return "Anna: scope + missing category ok, later upgrades kept to herself"
end''')
deliver(take(A), B, "Anna-Smith")
run(B, bmod, r'''function(m)
  assert(BG_IN("default_junk", "i:3003"), "Bob didn't take 3003")
  -- many at once: not sent
  for i = 1, 11 do BG().category_modifications.default_junk.addedItems["i:" .. (6000 + i)] = true end
  BG().category_modifications = MMT.CopyTable(BG().category_modifications); m.BaganatorTick()
  assert(#SENT == 0, "bulk sent")
  -- another Baganator profile: quiet
  BAGANATOR_CONFIG.Profiles.Other = { category_modifications = { default_junk = { addedItems = { ["i:1"] = true } } } }
  BAGANATOR_CURRENT_PROFILE = "Other"; m.BaganatorTick(); assert(#SENT == 0, "profile switch sent")
  BAGANATOR_CURRENT_PROFILE = "DEFAULT"; m.BaganatorTick(); assert(#SENT == 0, "profile switch back sent")
  local f
  for _, x in ipairs(m.features) do if x.key == "baganator" then f = x end end
  local ok, n = f.commands.send(); assert(ok and n >= 13, "send all " .. tostring(n))
  assert(SENT[1]:find("^QBGL:"), "send all tag")
  return "Bob: bulk quiet, profile switch quiet, all items sent (" .. n .. ")"
end''')
deliver(take(B), A, "Bob-Stone")
run(A, amod, r'''function(m)
  assert(BG_IN("default_junk", "i:6001") and BG_IN("3", "i:2589"), "merge")
  m.BaganatorTick(); assert(#SENT == 0, "merge echoed")
  return "Anna: merged Bob's category items"
end''')
run(B, bmod, r'''function(m)
  -- the whole setup through Baganator's own import
  local ok, n = m.BaganatorSendSetup()
  assert(ok and #SENT == 1 and SENT[1] == "QBGF:BGR!1!QUJD", "setup: " .. tostring(SENT[1]))
  SENT = {}
  local s = m.BaganatorExport(BG())
  assert(s.addon == "Baganator" and #s.categories == 1 and s.order[1] == "default_junk", "export table")
  local found
  for _, mm in ipairs(s.modifications) do if mm.source == "default_junk" then found = mm end end
  assert(found and #found.items >= 12, "export items")
  return "Bob: export table built like Baganator's"
end''')
run(A, amod, r'''function(m)
  DELIVER("Bob-Stone", "QBGF:BGR!1!QUJD")
  assert(DIALOG and DIALOG.text:find("whole Baganator category setup", 1, true), "setup not asked")
  assert(IMPORTED == nil, "imported before asking")
  DIALOG.ok()
  assert(IMPORTED == "BGR!1!QUJD" and SLASHED == "removeunusedcategories", "import " .. tostring(IMPORTED) .. " / " .. tostring(SLASHED))
  local n = 0
  m.M.Report(m.M, function() n = n + 1 end)
  assert(n == 20, "report lines " .. n)   -- one per feature (boss loot + quest loot, names, loot by price, valuable loot, module settings, mage scrolls too) + the module line + role items sync + Auctionator status + PallyPower
  return "Anna: whole setup asked, imported, report ok"
end''')

# --- Junk link: Baganator's Junk <-> Dejunk's global junk list ------------
run(A, amod, r'''function(m)
  m.M.db.junkLink = true; SENT = {}
  local function sent(msg) for _, x in ipairs(SENT) do if x == msg then return true end end return false end
  -- into Baganator's Junk: on Dejunk's junk list (through its button), both sent
  BG_MOVE("i:3100", nil, "default_junk"); m.BaganatorTick()
  assert(DJ_CACHE.GI["3100"], "not on Dejunk's junk list")
  assert(sent("QBG:+i:3100=default_junk") and sent("QDJ:+GI3100"), "sent: " .. table.concat(SENT, " | "))
  -- off Dejunk's junk list: out of Baganator's Junk, both sent, nothing loops
  SENT = {}
  local clicks = CLICKS
  DJ_DEL("GI", 3100); m.BaganatorTick()
  assert(not BG_IN("default_junk", "i:3100"), "still in Baganator's Junk")
  assert(sent("QDJ:-GI3100") and sent("QBG:-i:3100=default_junk") and #SENT == 2, "sent: " .. table.concat(SENT, " | "))
  assert(CLICKS == clicks, "Dejunk clicked again")
  -- moved to "not junk" in Dejunk: out of Baganator's Junk too
  BG_MOVE("i:3104", nil, "default_junk"); m.BaganatorTick(); SENT = {}
  DJ_ADD("GE", 3104); m.BaganatorTick()
  assert(not BG_IN("default_junk", "i:3104") and sent("QBG:-i:3104=default_junk"), "move to not junk: " .. table.concat(SENT, " | "))
  -- out of Baganator's Junk into another category: off Dejunk's junk list
  BG_MOVE("i:3101", nil, "default_junk"); m.BaganatorTick(); SENT = {}
  BG_MOVE("i:3101", "default_junk", "3"); m.BaganatorTick()
  assert(not DJ_CACHE.GI["3101"] and sent("QDJ:-GI3101"), "moved out of Junk: " .. table.concat(SENT, " | "))
  -- link off: nothing on Dejunk
  m.M.db.junkLink = false; SENT = {}
  BG_MOVE("i:3102", nil, "default_junk"); m.BaganatorTick()
  assert(not DJ_CACHE.GI["3102"] and #SENT == 1, "linked while off")
  m.M.db.junkLink = true
  return "Anna: Junk <-> Dejunk junk list both ways, no loop"
end''')
run(B, bmod, r'''function(m)
  -- what the team changed is not linked again (the sender linked it already)
  m.M.db.junkLink = true; SENT = {}
  DELIVER("Anna-Smith", "QBG:+i:3103=default_junk"); m.BaganatorTick()
  DELIVER("Anna-Smith", "QDJ:-GI2589"); DJ_FIRE(); m.BaganatorTick()
  assert(#SENT == 0, "sent: " .. table.concat(SENT, " | "))
  -- ... but an item in Junk must be on Dejunk's junk list here too (the sender's Dejunk sync
  -- may not reach us): the catch-up puts it on, quietly, once
  for _ = 1, 6 do m.BaganatorTick() end
  assert(BG_IN("default_junk", "i:3103") and DJ_HAS("GI", 3103), "Junk from the team not on Dejunk's junk list")
  assert(#SENT == 0, "catch-up sent: " .. table.concat(SENT, " | "))
  -- one Dejunk won't keep (no sell price) isn't tried at every login
  DJ_DEL("GI", 3103); DJ_FIRE(); SENT = {}
  for _ = 1, 6 do m.BaganatorTick() end
  assert(m.M.store.djCaught["3103"], "not remembered")
  -- one marked "not junk" in Dejunk stays off
  DJ_ADD("GE", 3105); DJ_FIRE()
  DELIVER("Anna-Smith", "QBG:+i:3105=default_junk")
  for _ = 1, 6 do m.BaganatorTick() end
  assert(not DJ_HAS("GI", 3105), "not junk was put on the junk list")
  return "Bob: taken changes not sent back; Junk caught up on Dejunk's junk list"
end''')

# --- Dejunk 3.5.1: one "add or remove" toggle per list ----------------------
run(A, amod, r'''function(m)
  local names = { GI = "GlobalInclusions", GE = "GlobalExclusions", PI = "ProfileInclusions", PE = "ProfileExclusions" }
  for k, n in pairs(names) do
    _G["DejunkKeybinding_addTo" .. n], _G["DejunkKeybinding_removeFrom" .. n] = nil, nil
    _G["DejunkKeybinding_addOrRemove" .. n] = { Click = function()   -- like its addOrRemoveTooltipItem
      CLICKS = CLICKS + 1; assert(TIP.item, "no item in the tooltip")
      if DJ_CACHE[k][tostring(TIP.item)] then DJ_DEL(k, TIP.item) else DJ_ADD(k, TIP.item) end end }
  end
  m.M.db.junkLink = true; m.M.db.djLive = true; m.M.db.djAsk = false; SENT = {}
  local function sent(msg) for _, x in ipairs(SENT) do if x == msg then return true end end return false end
  -- the team's changes go into Dejunk right away, not sent back; a toggle is clicked only when needed
  local c = CLICKS
  DELIVER("Bob-Stone", "QDJ:+GI4000")
  assert(CLICKS == c + 1 and DJ_CACHE.GI["4000"] and DJ_HAS("GI", 4000) and #SENT == 0, "toggle add: " .. table.concat(SENT, " | "))
  DELIVER("Bob-Stone", "QDJ:+GI4000"); assert(CLICKS == c + 1 and DJ_CACHE.GI["4000"], "already on: toggled off")
  DELIVER("Bob-Stone", "QDJ:-GI4000"); assert(CLICKS == c + 2 and not DJ_CACHE.GI["4000"] and #SENT == 0, "toggle remove")
  DELIVER("Bob-Stone", "QDJ:-GI4000"); assert(CLICKS == c + 2 and not DJ_CACHE.GI["4000"], "already off: toggled on")
  -- the user's report: into Baganator's Junk = on Dejunk's own junk list right away (so it sells), both sent
  BG_MOVE("i:4100", nil, "default_junk"); m.BaganatorTick()
  assert(DJ_CACHE.GI["4100"] and DJ_HAS("GI", 4100), "Baganator's Junk not on Dejunk's junk list")
  assert(sent("QBG:+i:4100=default_junk") and sent("QDJ:+GI4100"), "sent: " .. table.concat(SENT, " | "))
  SENT = {}
  BG_MOVE("i:4100", "default_junk", nil); m.BaganatorTick()
  assert(not DJ_CACHE.GI["4100"] and sent("QDJ:-GI4100"), "out of Junk: " .. table.concat(SENT, " | "))
  -- Dejunk's own copy differs from its saved state: the toggle goes the wrong way and is clicked
  -- again; the wrong way is neither sent nor linked back to Baganator's Junk
  m.M.db.djLive = false; DELIVER("Bob-Stone", "QDJ:+GI4200"); m.M.db.djLive = true
  assert(DJ_HAS("GI", 4200) and not DJ_CACHE.GI["4200"], "setup: in the saved state only")
  DJ_CACHE.GI["4200"] = true                 -- Dejunk has it after all (not saved yet)
  SENT = {}; c = CLICKS
  local again = m.dj.again
  BG_MOVE("i:4200", nil, "default_junk"); m.BaganatorTick()
  assert(CLICKS == c + 2 and m.dj.again == again + 1, "not clicked again: " .. (CLICKS - c))
  assert(DJ_CACHE.GI["4200"] and DJ_HAS("GI", 4200), "toggled off and left off")
  assert(BG_IN("default_junk", "i:4200"), "the wrong way took it out of Baganator's Junk")
  assert(not sent("QDJ:-GI4200") and not sent("QBG:-i:4200=default_junk"), "the wrong way was sent: " .. table.concat(SENT, " | "))
  m.BaganatorTick(); assert(BG_IN("default_junk", "i:4200"), "unjunked later")
  return "Anna: Dejunk 3.5.1 toggles, Baganator's Junk sells right away, a wrong-way toggle fixed"
end''')
run(A, amod, r'''function(m)
  local saved = __DEJUNK_ADDON_V3_SAVED_VARIABLES__
  local function kb() return __DEJUNK_ADDON_V3_SAVED_VARIABLES__.global.keybindings end
  -- 3.5.1 after its migration: the "add to" key moved to the toggle, our old "remove from" chord is left over
  __DEJUNK_ADDON_V3_SAVED_VARIABLES__ = { global = { keybindings = { addOrRemoveGlobalInclusions = "ALT-CTRL-SHIFT-F13",
    removeFromGlobalInclusions = "ALT-CTRL-SHIFT-F14", addOrRemoveProfileExclusions = "CTRL-J", toggleMainWindow = "" } } }
  m.DejunkSetupChords()
  assert(kb().addOrRemoveGlobalExclusions == "ALT-CTRL-SHIFT-F15" and kb().addOrRemoveProfileInclusions == "ALT-CTRL-SHIFT-F17", "toggle chords")
  assert(kb().addOrRemoveGlobalInclusions == "ALT-CTRL-SHIFT-F13" and kb().addOrRemoveProfileExclusions == "CTRL-J", "a set key changed")
  assert(kb().removeFromGlobalInclusions == nil and kb().addToGlobalExclusions == nil and kb().toggleMainWindow == "", "old chords")
  -- a fresh 3.5.1 (no keys yet) goes by its version; 3.4 gets add to / remove from
  C_AddOns.GetAddOnMetadata = function(n, f) if n == "Dejunk" and f == "Version" then return "3.5.1" end end
  __DEJUNK_ADDON_V3_SAVED_VARIABLES__ = { global = { keybindings = {} } }
  m.DejunkSetupChords()
  assert(kb().addOrRemoveGlobalInclusions == "ALT-CTRL-SHIFT-F13" and kb().addToGlobalInclusions == nil, "fresh 3.5.1")
  C_AddOns.GetAddOnMetadata = function() return "3.4.0" end
  __DEJUNK_ADDON_V3_SAVED_VARIABLES__ = { global = { keybindings = {} } }
  m.DejunkSetupChords()
  assert(kb().addToGlobalInclusions == "ALT-CTRL-SHIFT-F13" and kb().addOrRemoveGlobalInclusions == nil, "3.4 got toggles")
  C_AddOns.GetAddOnMetadata = nil
  __DEJUNK_ADDON_V3_SAVED_VARIABLES__ = saved
  -- Forever: 3.5.1 keys a character by its full name alone, older Dejunk by name-realm
  WOW_PROJECT_CAMELOT, WOW_PROJECT_ID = 99, 99
  function GetUnitName() return "Anna Smith" end
  DJ.profiles.characterMap["Anna Smith"] = "other"; DJ_FIRE()
  local lists, id = m.DejunkState()
  assert(id == "other" and lists.PI["111"], "3.5.1 key: " .. tostring(id))
  DJ.profiles.characterMap["Anna Smith"] = nil; DJ.profiles.characterMap["Anna Smith-Realm"] = "other"
  lists, id = m.DejunkState(); assert(id == "other", "old key: " .. tostring(id))
  DJ.profiles.characterMap["Anna Smith-Realm"] = nil
  WOW_PROJECT_ID = nil; DJ_FIRE()
  return "Anna: chords for 3.5.1's toggles, its Forever profile key"
end''')

# --- ForeverAuras: send auras -------------------------------------------
FA = r"""
LOADED.ForeverAuras = true
ONLINE = { ["Anna-Smith"] = true, ["Bob-Stone"] = true, ["Cara-Moon"] = false }
function MMT.SortedMembers() return { "Anna-Smith", "Bob-Stone", "Cara-Moon" } end
function MMT.IsSelf(k) return k == ME end
function MMT.IsOnline(k) return ONLINE[k] == true end
function MMT.WhisperTarget(k) return (k:gsub("-", " ")) end
OUT = {}
function MMT.SendLong(msg, target) OUT[#OUT + 1] = { msg = msg, to = target, long = true } end
function MMT.SendAddon(msg, channel, target) assert(#msg < 250, "too long " .. #msg); OUT[#OUT + 1] = { msg = msg, to = target } end
function MMT.SendToTeam(msg) assert(#msg < 250, "too long " .. #msg); OUT[#OUT + 1] = { msg = msg } end
TIMERS = {}
C_Timer.After = function(_, fn) TIMERS[#TIMERS + 1] = fn end
function FLUSH() while #TIMERS > 0 do local t = TIMERS; TIMERS = {} for _, fn in ipairs(t) do fn() end end end
FA_AURAS = { ["Big group"] = { children = { "Child 1", "Child 2" } }, ["Child 1"] = { parent = "Big group" },
  ["Child 2"] = { parent = "Big group" }, ["Solo; one"] = {} }
local function hex(s) return (s:gsub(".", function(c) return ("%02x"):format(c:byte()) end)) end
local function unhex(s) return (s:gsub("%x%x", function(h) return string.char(tonumber(h, 16)) end)) end
IMPORTS, FA_OPEN = {}, nil
ForeverAurasAPI = {}
function ForeverAurasAPI:GetAuras() return FA_AURAS end
function ForeverAurasAPI:ExportAura(id)
  local a = FA_AURAS[id]
  if not a then return nil end
  return "!WA:2!" .. hex(id) .. "(" .. string.rep("a", a.children and 9000 or 100)
end
function ForeverAurasAPI:DecodeAuraString(s)
  local h = type(s) == "string" and s:match("^!WA:2!(%x+)%(")
  if not h then return nil end
  local id = unhex(h)
  return { m = "d", d = { id = id }, c = FA_AURAS[id] and FA_AURAS[id].children and { {}, {} } or nil }
end
function ForeverAurasAPI:ImportAura(s, cb)
  if COMBAT then return false, "in combat" end
  if FA_OPEN then return false, "another import is still open" end
  local d = self:DecodeAuraString(s)
  if not d then return false, "not an aura import string" end
  FA_OPEN = { id = d.d.id, cb = cb }
  IMPORTS[#IMPORTS + 1] = d.d.id
  return true
end
function FA_CLOSE(accepted) local o = FA_OPEN; FA_OPEN = nil; o.cb(accepted, accepted and o.id or nil) end
function TAKE() local t = OUT; OUT = {} return t end
function LAST() return PRINTS[#PRINTS] or "" end
"""
for lua in (A, B):
    lua.execute(FA)

def out(lua):
    t = lua.eval('TAKE')()
    return [(t[i].msg, t[i].to) for i in range(1, len(t) + 1)]

def deliver_to(msgs, lua, frm, order=None):
    for i in (order or range(len(msgs))): lua.eval('DELIVER')(frm, msgs[i][0])

run(A, amod, r"""function(m)
  local list = m.AuraList()
  assert(#list == 4 and list[1].id == "Big group" and list[1].group and list[1].inside == 2, "list 1")
  assert(list[2].depth == 1 and list[3].id == "Child 2" and list[4].id == "Solo; one" and list[4].depth == 0, "list order")
  local top = m.TopAuras(); assert(#top == 2 and top[1] == "Big group" and top[2] == "Solo; one", "top")
  local ok, why = m.SendAuras({ "Solo; one" }, "Cara-Moon"); assert(not ok and why:find("isn't online"), tostring(why))
  ok, why = m.SendAuras({ "Nope" }, "Bob-Stone"); assert(not ok and why:find("nothing to send"), tostring(why))
  ok, why = m.SendAuras({ "Solo; one" }, "Bob-Stone")
  assert(ok and why:find("\"Solo; one\"", 1, true) and why:find("Bob Stone", 1, true), tostring(why))
  assert(#OUT == 2 and OUT[1].msg:find("^QWAH:%d+:1:%d+:Solo%%3B one$") and OUT[1].to == "Bob Stone", "head: " .. OUT[1].msg)
  assert(OUT[2].long and OUT[2].to == "Bob Stone" and OUT[2].msg:find("^QWA:%d+:1:1:Solo%%3B one=!WA:2!"), "part: " .. OUT[2].msg)
  return "Anna: aura list, offline / unknown refused, one aura sent to Bob"
end""")
msgs = out(A)
deliver_to(msgs[:1], B, "Anna-Smith")
run(B, bmod, r"""function(m)
  assert(LAST():find("Anna Smith is sending you 1 aura(s) (", 1, true) and LAST():find("Solo; one", 1, true), LAST())
  return "Bob: told it's coming"
end""")
deliver_to(msgs[1:], B, "Anna-Smith")
run(B, bmod, r"""function(m)
  assert(DIALOG and DIALOG.text:find("Anna Smith sends you 1 ForeverAuras aura(s)", 1, true), "no dialog: " .. tostring(DIALOG and DIALOG.text))
  assert(DIALOG.text:find("Solo; one - you have one by this name", 1, true), DIALOG.text)
  assert(#IMPORTS == 0, "imported before asking")
  DIALOG.ok(); DIALOG = nil
  assert(#IMPORTS == 1 and IMPORTS[1] == "Solo; one", "not opened in ForeverAuras")
  assert(#OUT == 1 and OUT[1].msg:find("^QWAR:%d+:A$") and OUT[1].to == "Anna-Smith", "ack: " .. tostring(OUT[1] and OUT[1].msg))
  FA_CLOSE(true); FLUSH()
  assert(OUT[2].msg:find("^QWAR:%d+:D:1:1$"), "done reply: " .. tostring(OUT[2] and OUT[2].msg))
  assert(LAST():find("1 of 1 aura(s) from Anna Smith imported", 1, true), LAST())
  return "Bob: asked, imported through ForeverAuras' window, replied"
end""")
deliver_to(out(B), A, "Bob-Stone")
run(A, amod, r"""function(m)
  assert(PRINTS[#PRINTS - 1]:find("Bob Stone is importing", 1, true), PRINTS[#PRINTS - 1])
  assert(LAST():find("Bob Stone imported 1 of 1", 1, true), LAST())
  -- "all" to the online team: the group is 9 KB, so two parts
  ONLINE["Cara-Moon"] = true
  local ok, why = m.SendAuras(m.TopAuras())
  assert(ok and why:find("2 auras", 1, true) and why:find("online team (2)", 1, true), tostring(why))
  assert(#OUT == 3 and OUT[1].to == nil and OUT[1].msg:find("^QWAH:%d+:2:"), "team head")
  assert(OUT[2].msg:find("^QWA:%d+:1:2:") and OUT[3].msg:find("^QWA:%d+:2:2:") and OUT[3].to == nil, "parts")
  return "Anna: all auras to the team in 2 parts"
end""")
msgs = out(A)
run(B, bmod, r"""function(m)
  m.M.db.waAsk = false
  FA_OPEN = { id = "mine", cb = function() end }   -- Bob has an import window of his own open
  return "Bob: no ask, an import window already open"
end""")
deliver_to(msgs, B, "Anna-Smith", order=[0, 2, 1])
run(B, bmod, r"""function(m)
  assert(DIALOG == nil, "asked while ask is off")
  -- the receiver hears how far it got (one of the two parts in: half)
  local progress
  for _, p in ipairs(PRINTS) do if p:find("from Anna Smith: %d+%% %(") and p:find("left%)") then progress = p end end
  assert(progress, "no progress line while the parts came in")
  assert(#IMPORTS == 1 and LAST():find("waits until ForeverAuras' import window is free", 1, true), LAST())
  FA_OPEN = nil; FLUSH()
  assert(#IMPORTS == 2 and IMPORTS[2] == "Big group", "group not opened after the window closed")
  FA_CLOSE(false); FLUSH()
  assert(#IMPORTS == 3 and IMPORTS[3] == "Solo; one", "next one not opened")
  FA_CLOSE(true); FLUSH()
  local last = OUT[#OUT].msg
  assert(last:find("^QWAR:%d+:D:1:2$"), "done: " .. last)
  return "Bob: parts out of order, waited for his window, declined one, imported one"
end""")
out(B)
run(B, bmod, r"""function(m) COMBAT = true return "Bob: in combat" end""")
run(A, amod, r"""function(m) assert(m.SendAuras({ "Solo; one" }, "Bob-Stone")) return "Anna: sent again" end""")
deliver_to(out(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  assert(#IMPORTS == 3 and LAST():find("after combat", 1, true), LAST())
  COMBAT = false; EVENTS.PLAYER_REGEN_ENABLED()
  assert(#IMPORTS == 4, "not opened after combat")
  FA_CLOSE(true); FLUSH(); OUT = {}
  -- only the FTL leader may send
  m.M.db.waFrom = "LEADER"
  MMT.FTLLeader = function() return "Cara-Moon" end
  return "Bob: opened after combat; only the leader may send now"
end""")
run(A, amod, r"""function(m) assert(m.SendAuras({ "Solo; one" }, "Bob-Stone")) return "Anna: sent once more" end""")
deliver_to(out(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  assert(#IMPORTS == 4 and DIALOG == nil, "taken from a non-leader")
  assert(LAST():find("only the FTL leader may", 1, true), LAST())
  assert(OUT[1].msg:find("^QWAR:%d+:N:only the FTL leader"), "refusal reply")
  local n = 0
  m.M.Report(m.M, function(l) if l:find("^ForeverAuras:") then n = n + 1; assert(l:find("imported=3", 1, true), l) end end)
  assert(n == 1, "report")
  -- ForeverAuras not loaded: off, nothing sent
  LOADED.ForeverAuras = false
  local ok, why = m.SendAuras({ "Solo; one" }, "Anna-Smith"); assert(not ok and why:find("switched off"), tostring(why))
  return "Bob: refused a non-leader, report ok, off without ForeverAuras"
end""")
deliver_to(out(B), A, "Bob-Stone")
run(A, amod, r"""function(m)
  assert(LAST():find("Bob Stone didn't take the auras: only the FTL leader", 1, true), LAST())
  return "Anna: heard Bob's refusal"
end""")
run(B, bmod, r"""function(m)
  LOADED.ForeverAuras = true; m.M.db.waFrom = "TEAM"; m.M.db.waAsk = true; OUT = {}
  return "Bob: anyone may send, asks again"
end""")
run(A, amod, r"""function(m) assert(m.SendAuras({ "Big group" }, "Bob-Stone")) return "Anna: sent the group" end""")
deliver_to(out(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  assert(DIALOG and DIALOG.text:find("Big group (group, 2 inside)", 1, true), "group line: " .. tostring(DIALOG and DIALOG.text))
  DIALOG.no(); DIALOG = nil; FLUSH()
  assert(#IMPORTS == 4 and OUT[1].msg:find("^QWAR:%d+:N:ignored$"), "ignore reply: " .. tostring(OUT[1] and OUT[1].msg))
  return "Bob: ignored the group, Anna is told"
end""")
run(A, amod, r"""function(m)
  LOADED.ForeverAuras = true
  local function ids() local t = {} for _, r in ipairs(m.AurasRows()) do t[#t + 1] = r.id end return table.concat(t, ",", 2) end
  assert(ids() == "Big group,Solo; one", "closed: " .. ids())
  m.AurasToggle("Big group")
  assert(ids() == "Big group,Child 1,Child 2,Solo; one", "open: " .. ids())
  m.AurasToggle("Big group")
  assert(ids() == "Big group,Solo; one", "closed again: " .. ids())
  return "Anna: send window groups start closed, open and close"
end""")
run(A, amod, r"""function(m)
  -- loaded / not loaded like ForeverAuras' own list (a group counts as loaded when any aura inside it is)
  ForeverAuras = { IsAuraLoaded = function(id) if id == "Solo; one" then return false end end }   -- false = standby = loaded section
  local function ids() local t = {} for _, r in ipairs(m.AurasRows()) do t[#t + 1] = (r.id:gsub("\001", "#")) end return table.concat(t, ",", 2) end
  assert(ids() == "#loaded,Solo; one,#unloaded,Big group", "sections: " .. ids())
  local rows = m.AurasRows(); assert(rows[2].header and rows[2].text == "Loaded (1)" and rows[4].text == "Not loaded (1)", "headers")
  m.AurasToggle("\001loaded")
  assert(ids() == "#loaded,#unloaded,Big group", "loaded closed: " .. ids())
  m.AurasToggle("\001loaded"); m.AurasToggle("Big group")
  assert(ids() == "#loaded,Solo; one,#unloaded,Big group,Child 1,Child 2", "group open: " .. ids())
  local top = m.TopAuras(); assert(#top == 2 and top[1] == "Solo; one" and top[2] == "Big group", "top")
  ForeverAuras = nil
  return "Anna: send window sorted into Loaded / Not loaded, sections close"
end""")

# --- EllesmereUI: send profiles ------------------------------------------
EU = r"""
LOADED.EllesmereUI = true
local function hex(s) return (s:gsub(".", function(c) return ("%02x"):format(c:byte()) end)) end
local function unhex(s) return (s:gsub("%x%x", function(h) return string.char(tonumber(h, 16)) end)) end
EUI_IMPORTS, EUI_SESSION, EUI_POPUP, EUI_FULL_DONE = {}, nil, nil, 0
EllesmereUI = {}
function EllesmereUI.GetProfileList() return { "Default", "Healer; mine", "Gone" }, { Default = {}, ["Healer; mine"] = {} } end
function EllesmereUI.GetActiveProfileName() return "Healer; mine" end
function EllesmereUI.ExportProfile(name) return "!EUI_P" .. hex(name) .. "(" .. string.rep("b", 7000) end
function EllesmereUI.ExportFullAccountData() return "!EUI_F" .. hex("Healer; mine") .. "(" .. string.rep("c", 200) end
function EllesmereUI.ImportProfileInteractive(o)
  if COMBAT then return false, "in combat" end
  if EUI_SESSION then return false, "an interactive import is already pending" end
  assert(o.importString:sub(1, 6) == "!EUI_P", "not a profile string")
  EUI_SESSION = o
  EUI_IMPORTS[#EUI_IMPORTS + 1] = o.profileName
  return true
end
function EUI_CLOSE(ok) local s = EUI_SESSION; EUI_SESSION = nil; s.callback(ok) end
function EllesmereUI.DecodeImportStringAsync(str, onDone)
  local kind, h = str:match("^!EUI_(%a)(%x+)%(")
  onDone({ fullExport = kind == "F", profileName = unhex(h) })
end
function EllesmereUI.IsFullAccountPayload(p) return p.fullExport == true end
function EllesmereUI.ImportFullAccountData(p) EUI_FULL_DONE = EUI_FULL_DONE + 1 end
function EllesmereUI:ShowConfirmPopup(o) assert(self == EllesmereUI); EUI_POPUP = o end
"""
for lua in (A, B):
    lua.execute(EU)

run(A, amod, r"""function(m)
  local p = m.EuiProfiles()
  assert(#p == 2 and p[1].name == "Default" and p[2].active, "profiles")
  local rows = m.EuiRows(); assert(#rows == 3 and rows[3].id == m.EUI_FULL, "rows")
  OUT = {}
  local ok, why = m.SendEui("Healer; mine", "Bob-Stone")
  assert(ok and why:find("\"Healer; mine\"", 1, true), tostring(why))
  assert(OUT[1].msg:find("^QEUH:%d+:1:%d+:Healer%%3B mine$") and OUT[1].to == "Bob Stone", "head: " .. OUT[1].msg)
  assert(#OUT == 3 and OUT[2].msg:find("^QEU:%d+:1:2:P%%7CHealer%%3B mine=!EUI_P") and OUT[3].msg:find("^QEU:%d+:2:2:"), "parts")
  local rows, order = m.XferRows()
  local id = order[#order]
  assert(id and id:find("^out:%d+:Bob%-Stone$") and rows[id].out and rows[id].est and rows[id].label:find("To Bob Stone", 1, true), "send bar: " .. tostring(id))
  BAR = id
  return "Anna: EllesmereUI profiles listed, one sent to Bob in 2 parts, a progress bar"
end""")
msgs = out(A)
deliver_to(msgs, B, "Anna-Smith", order=[0, 2, 1])
run(B, bmod, r"""function(m)
  DIALOG = DIALOG   -- the aura ask is done with
  local rows, order = m.XferRows()
  local id = order[#order]
  assert(id and id:find("^in:Anna%-Smith:%d+$") and rows[id].finished == true and rows[id].done == rows[id].bytes, "receive bar: " .. tostring(id))
  local p = 0
  for _, o in ipairs(OUT) do if o.msg:find("^QEUR:%d+:P%d+$") and o.to == "Anna-Smith" then p = p + 1 end end
  assert(p >= 1, "no progress told to the sender")
  assert(DIALOG and DIALOG.text:find("sends you 1 EllesmereUI export", 1, true), "no dialog: " .. tostring(DIALOG and DIALOG.text))
  assert(DIALOG.text:find("profile \"Healer; mine\" - you have one by this name", 1, true), DIALOG.text)
  assert(#EUI_IMPORTS == 0, "opened before asking")
  EUI_SESSION = { callback = function() end }   -- an import of Bob's own is open
  DIALOG.ok(); DIALOG = nil
  assert(#EUI_IMPORTS == 0 and LAST():find("waits until EllesmereUI's import page is free", 1, true), LAST())
  EUI_SESSION = nil; FLUSH()
  assert(#EUI_IMPORTS == 1 and EUI_IMPORTS[1] == "Healer; mine" and EUI_SESSION.source:find("Anna Smith", 1, true), "import page")
  OUT = {}
  EUI_CLOSE(true); FLUSH()
  assert(OUT[1].msg:find("^QEUR:%d+:D:1:1$") and OUT[1].to == "Anna-Smith", "done reply: " .. tostring(OUT[1] and OUT[1].msg))
  return "Bob: asked, waited for his own import, EllesmereUI's import page opened, replied"
end""")
deliver_to(out(B), A, "Bob-Stone")
run(A, amod, r"""function(m)
  local r = m.XferRows()[BAR]
  assert(r and r.finished == true and r.done == r.bytes and r.text == "imported", "send bar not finished by Bob's reply")
  NOW = NOW + 10; m.XferTick()
  assert(m.XferRows()[BAR] == nil, "finished bar not gone")
  -- a receiver telling how far it is
  m.Xfer("out:123456:Bob-Stone", "To Bob Stone: x", 200, true); m.XferEstimate("out:123456:Bob-Stone", 5)
  local reply = m.EuiBulk.tags.QEUR
  reply("Bob-Stone", "Bob Stone", "123456:P120")
  r = m.XferRows()["out:123456:Bob-Stone"]
  assert(r.done == 120 and r.heard and not r.est and r.finished == nil, "progress")
  reply("Bob-Stone", "Bob Stone", "123456:P200")
  assert(r.finished == true and r.text == "sent", "all arrived")
  -- an older receiver says nothing: by the estimate, then "sent"
  m.Xfer("out:654321:Bob-Stone", "To Bob Stone: y", 400, true); m.XferEstimate("out:654321:Bob-Stone", 10)
  NOW = NOW + 5; m.XferTick()
  r = m.XferRows()["out:654321:Bob-Stone"]
  assert(r.done > 150 and r.done < 250 and r.finished == nil, "estimate " .. r.done)
  NOW = NOW + 100; m.XferTick()
  assert(r.finished == true, "estimate never ended")
  return "Anna: the send bar followed Bob's progress, gone after a few seconds"
end""")
run(A, amod, r"""function(m)
  assert(LAST():find("Bob Stone imported 1 of 1 EllesmereUI profile(s)", 1, true), LAST())
  local ok = m.SendEui(m.EUI_FULL, "Bob-Stone"); assert(ok, "full not sent")
  return "Anna: heard back, sent her full account"
end""")
deliver_to(out(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  m.M.db.euAsk = false
  return "Bob: ask off (a full account is asked anyway)"
end""")
run(B, bmod, r"""function(m)
  assert(DIALOG and DIALOG.text:find("FULL ACCOUNT settings + profile \"Healer; mine\"", 1, true), "full not asked: " .. tostring(DIALOG and DIALOG.text))
  DIALOG.ok(); DIALOG = nil
  assert(EUI_POPUP and EUI_POPUP.typeToConfirm == "Confirm" and EUI_POPUP.message:find("Anna Smith sends you a FULL ACCOUNT", 1, true), "EllesmereUI's confirm")
  assert(EUI_FULL_DONE == 0, "imported before Confirm")
  OUT = {}
  EUI_POPUP.onConfirm(); EUI_POPUP.onCancel()   -- a close after the confirm counts nothing
  assert(EUI_FULL_DONE == 1, "full account not imported")
  assert(#OUT == 1 and OUT[1].msg:find("^QEUR:%d+:D:1:1$"), "reply before the reload: " .. tostring(OUT[1] and OUT[1].msg))
  return "Bob: full account always asked, EllesmereUI's typed Confirm, imported, replied first"
end""")
run(A, amod, r"""function(m) OUT = {}; assert(m.SendEui("Default")); return "Anna: Default to the team" end""")
deliver_to(out(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  assert(DIALOG == nil and #EUI_IMPORTS == 2 and EUI_IMPORTS[2] == "Default", "no ask: straight to the import page")
  OUT = {}
  EUI_CLOSE(false); FLUSH()
  assert(OUT[1].msg:find("^QEUR:%d+:D:0:1$"), "declined reply")
  local n = 0
  m.M.Report(m.M, function(l) if l:find("^EllesmereUI:") then n = n + 1; assert(l:find("imported=2", 1, true) and l:find("declined=1", 1, true), l) end end)
  assert(n == 1, "report")
  LOADED.EllesmereUI = false
  local ok, why = m.SendEui("Default", "Anna-Smith"); assert(not ok and why:find("switched off"), tostring(why))
  return "Bob: profile straight to the import page, declined, report ok, off without EllesmereUI"
end""")

# --- SmartBuff alerts ------------------------------------------------------
SB = r"""
LOADED.SmartBuff = true
SB_SPLASH = 0
function SMARTBUFF_SetMissingBuffMessage(target, buff) SB_SPLASH = SB_SPLASH + 1 end
function hooksecurefunc(name, fn)
  local orig = _G[name]
  _G[name] = function(...) local r = orig(...); fn(...); return r end
end
function MMT.SendAlert(msg) assert(#msg < 250, "too long"); OUT[#OUT + 1] = { msg = msg, alert = true } end
RAID, SOUNDS = {}, 0
RaidWarningFrame = {}
function RaidNotice_AddMessage(_, text) RAID[#RAID + 1] = text end
function PlaySound() SOUNDS = SOUNDS + 1 end
function IsInGroup() return true end
function UnitIsGroupLeader() return LEADS == true end
function MMT.FirstName(k) return (k:match("^[^-]+")) end
"""
for lua in (A, B):
    lua.execute(SB)
    lua.execute("MMT.FTLLeader = function() return nil end")

run(B, bmod, r"""function(m)
  assert(m.SmartBuffHook(), "not hooked"); OUT = {}
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Arcane Intellect", "icon", false, 0, nil, false)
  assert(SB_SPLASH == 1, "SmartBuff's own function didn't run")
  assert(#OUT == 1 and OUT[1].alert and OUT[1].msg == "QSB:N:0:Bob Stone:Arcane Intellect", "alert: " .. tostring(OUT[1] and OUT[1].msg))
  -- SmartBuff checks every 5 s: the same alert not again within a minute
  NOW = NOW + 5; SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Arcane Intellect", "icon", false, 0, nil, false)
  assert(#OUT == 1, "sent again within the minute")
  -- a change (running out) goes right away; names with ":" are escaped
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Arcane Intellect", "icon", false, 0, 28.6, true)
  SMARTBUFF_SetMissingBuffMessage("Pet: Fluffy", "Blessing of Might", "icon", false, 0, nil, false)
  assert(#OUT == 3 and OUT[2].msg == "QSB:E:28:Bob Stone:Arcane Intellect" and OUT[3].msg == "QSB:N:0:Pet%3A Fluffy:Blessing of Might", "change: " .. tostring(OUT[2] and OUT[2].msg))
  NOW = NOW + 61; SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Arcane Intellect", "icon", false, 0, 20, true)
  assert(#OUT == 4, "not sent again after the minute")
  -- running out off: only missing buffs; sending off: nothing
  m.M.db.sbExpire = false; NOW = NOW + 100
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Arcane Intellect", "icon", false, 0, 20, true)
  assert(#OUT == 4, "running out sent while off")
  m.M.db.sbExpire = true; m.M.db.sbSend = false
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Thorns", "icon", false, 0, nil, false)
  assert(#OUT == 4, "sent while sending is off")
  m.M.db.sbSend = true
  return "Bob: SmartBuff's alerts sent once a minute, changes right away"
end""")
msgs = out(B)
run(A, amod, r"""function(m)
  -- not the leader (no FTL leader, group leader is someone else): nothing shown
  LEADS = false; PRINTS = {}
  DELIVER("Bob-Stone", "QSB:N:0:Bob Stone:Arcane Intellect")
  assert(#RAID == 0 and #PRINTS == 0, "shown on a follower")
  LEADS = true
  return "Anna: not shown while not the leader"
end""")
deliver_to(msgs, A, "Bob-Stone")
run(A, amod, r"""function(m)
  -- (the 4th, the same "runs out" again, comes within 10 s on this clock: shown once)
  assert(#RAID == 3 and RAID[1] == "Bob: Bob Stone needs Arcane Intellect", "raid text: " .. tostring(RAID[1]))
  assert(RAID[2] == "Bob: Bob Stone - Arcane Intellect runs out in 28 s" and RAID[3] == "Bob: Pet: Fluffy needs Blessing of Might", tostring(RAID[2]))
  assert(SOUNDS == 3 and PRINTS[1]:find("needs Arcane Intellect", 1, true), "sound / chat")
  -- the same alert from another character within 10 s: once
  DELIVER("Cara-Moon", "QSB:N:0:Bob Stone:Arcane Intellect")
  NOW = NOW + 11; DELIVER("Cara-Moon", "QSB:N:0:Bob Stone:Arcane Intellect")
  assert(#RAID == 4, "repeat: " .. #RAID)
  -- the FTL leader decides when one is known; raid text / sound off; everywhere / nowhere
  MMT.FTLLeader = function() return "Bob-Stone" end
  NOW = NOW + 11; DELIVER("Cara-Moon", "QSB:N:0:Cara Moon:Thorns"); assert(#RAID == 4, "shown on a non-FTL-leader")
  m.M.db.sbShow = "ALL"; m.M.db.sbRaid = false; m.M.db.sbSound = false; PRINTS = {}
  DELIVER("Cara-Moon", "QSB:N:0:Cara Moon:Thorns")
  assert(#RAID == 4 and SOUNDS == 4 and #PRINTS == 1, "ALL / raid / sound options")
  m.M.db.sbShow = "OFF"; NOW = NOW + 11; DELIVER("Cara-Moon", "QSB:N:0:Cara Moon:Thorns"); assert(#PRINTS == 1, "shown while OFF")
  local n = 0
  m.M.Report(m.M, function(l) if l:find("^SmartBuff:") then n = n + 1 end end)
  assert(n == 1, "report")
  return "Anna (leader): alerts shown with raid text + sound, repeats once, leader / ALL / OFF"
end""")
run(B, bmod, r"""function(m)
  -- after a fight: what SmartBuff still reports goes out again, even within the minute
  OUT = {}; NOW = NOW + 500
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Mark of the Wild", "icon", false, 0, nil, false)
  NOW = NOW + 5; EVENTS.PLAYER_REGEN_DISABLED(); NOW = NOW + 10; EVENTS.PLAYER_REGEN_ENABLED()
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Mark of the Wild", "icon", false, 0, nil, false)
  assert(#OUT == 2, "not sent again after the fight: " .. #OUT)
  NOW = NOW + 5; SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Mark of the Wild", "icon", false, 0, nil, false)
  assert(#OUT == 2, "sent again without a fight")
  m.M.db.sbAfterCombat = false
  EVENTS.PLAYER_REGEN_DISABLED(); NOW = NOW + 10; EVENTS.PLAYER_REGEN_ENABLED()
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Mark of the Wild", "icon", false, 0, nil, false)
  assert(#OUT == 2, "sent after a fight while the option is off")
  m.M.db.sbAfterCombat = true
  return "Bob: SmartBuff's alerts go out again after each fight"
end""")
run(A, amod, r"""function(m)
  -- privacy names: team members in SmartBuff's text and the sender show as MMT.ShownName does
  local SHOWN = { ["Anna-Smith"] = "Healer", ["Bob-Stone"] = "Druid 2", ["Cara-Moon"] = "Slot 3" }
  MMT.ShownName = function(k) return SHOWN[k] or k end
  MMT.RealFirst = function(k) return (k:match("^[^-]+")) end
  MMT.RealName = function(k) return (k:gsub("-", " ")) end
  assert(m.SmartBuffShownName("Bob") == "Druid 2" and m.SmartBuffShownName("cara moon") == "Slot 3", "names")
  assert(m.SmartBuffShownName("Pet: Fluffy") == "Pet: Fluffy" and m.SmartBuffShownName("Stranger") == "Stranger", "others")
  m.M.db.sbShow = "ALL"; m.M.db.sbRaid = true; NOW = NOW + 30
  DELIVER("Bob-Stone", "QSB:N:0:Cara:Arcane Intellect")
  assert(RAID[#RAID] == "Druid 2: Slot 3 needs Arcane Intellect", "privacy text: " .. tostring(RAID[#RAID]))
  MMT.ShownName = nil
  return "Anna: SmartBuff alerts use the privacy names"
end""")
run(B, bmod, r"""function(m)
  -- a follower that never gets into combat itself: the group's fight counts too
  INFIGHT = {}
  function UnitAffectingCombat(u) return INFIGHT[u] == true end
  function UnitExists(u) return u == "party1" or u == "player" end
  function IsInRaid() return false end
  function GetNumGroupMembers() return 2 end
  OUT = {}; NOW = NOW + 500
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Thorns", "icon", false, 0, nil, false)
  NOW = NOW + 5; m.SmartBuffCombatTick()
  INFIGHT.party1 = true; NOW = NOW + 1; m.SmartBuffCombatTick()
  INFIGHT.party1 = nil; NOW = NOW + 10; m.SmartBuffCombatTick()
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Thorns", "icon", false, 0, nil, false)
  assert(#OUT == 2, "not sent again after the group's fight: " .. #OUT)
  NOW = NOW + 5; SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Thorns", "icon", false, 0, nil, false)
  assert(#OUT == 2, "sent again without a fight")
  local line
  m.M.Report(m.M, function(l) if l:find("^SmartBuff:") then line = l end end)
  assert(line:find("held=", 1, true) and line:find("lastFight=", 1, true), line)
  return "Bob: a group member's fight counts as a fight"
end""")
run(B, bmod, r"""function(m)
  -- auto attack (PLAYER_ENTER_COMBAT) counts as a fight too: on Forever the in-combat event didn't show up
  OUT = {}; NOW = NOW + 500
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Fortitude", "icon", false, 0, nil, false)
  NOW = NOW + 5; EVENTS.PLAYER_ENTER_COMBAT(); NOW = NOW + 10; EVENTS.PLAYER_LEAVE_COMBAT()
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Fortitude", "icon", false, 0, nil, false)
  assert(#OUT == 2, "not sent again after an auto attack fight: " .. #OUT)
  PRINTS = {}
  function InCombatLockdown() return false end
  local f
  for _, x in ipairs(m.features) do if x.key == "smartbuff" then f = x end end
  assert(f.commands.combat() == nil and PRINTS[1]:find("auto attack 1", 1, true), tostring(PRINTS[1]))
  return "Bob: auto attack counts as a fight; /mmtqol smartbuff combat prints the combat state"
end""")
run(B, bmod, r"""function(m)
  -- the same alert sent DURING the fight (SmartBuff can report then) doesn't hold back the one after it
  OUT = {}; NOW = NOW + 500
  EVENTS.PLAYER_REGEN_DISABLED(); NOW = NOW + 3
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Spirit", "icon", false, 0, nil, false)
  NOW = NOW + 10; EVENTS.PLAYER_REGEN_ENABLED(); NOW = NOW + 4
  SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Spirit", "icon", false, 0, nil, false)
  assert(#OUT == 2, "held after the fight: " .. #OUT)
  -- and only once: SmartBuff's next check 5 s later is held again
  NOW = NOW + 5; SMARTBUFF_SetMissingBuffMessage("Bob Stone", "Spirit", "icon", false, 0, nil, false)
  assert(#OUT == 2, "sent twice after the fight")
  return "Bob: an alert from during the fight doesn't hold back the one after it"
end""")

# SmartBuff is only needed to SEND: a receiver without it still shows the team's alerts
run(A, amod, r"""function(m)
  LOADED.SmartBuff = false
  local f
  for _, x in ipairs(m.features) do if x.key == "smartbuff" then f = x end end
  assert(f and f.sendOnly and m.Active(f), "SmartBuff alerts need SmartBuff on the receiver")
  m.M.db.sbShow, m.M.db.sbRaid = "ALL", true
  local before = #RAID
  NOW = NOW + 30; DELIVER("Cara-Moon", "QSB:N:0:Cara Moon:Power Word: Fortitude")
  assert(#RAID == before + 1, "alert not shown without SmartBuff")
  LOADED.SmartBuff = true
  return "Anna without SmartBuff: still receives and shows alerts"
end""")

# PallyPower: a paladin sends who is missing the blessing it is assigned to give
run(B, bmod, r"""function(m)
  local CLASS, oldUC = "PALADIN", UnitClass
  UnitClass = function() return "Paladin", CLASS end
  PALLYPOWER_MAXCLASSES, PALLYPOWER_MAXPERCLASS = 3, 15
  local units = {
    [1] = { { name = "Anna", hasbuff = nil }, { name = "Dan", hasbuff = nil }, { name = "Eve", hasbuff = nil },
            { name = "Tank", hasbuff = nil, tank = true }, { name = "Ghost", hasbuff = nil, dead = true } },
    [2] = { { name = "Cara", hasbuff = 40 }, { name = "Finn", hasbuff = 900 }, { name = "Far", hasbuff = nil, visible = false } },
    [3] = {},
  }
  local scanned = 0
  PallyPower = {
    ClassID = { "WARRIOR", "ROGUE", "PRIEST" },
    Spells = { [0] = "", "Blessing of Wisdom", "Blessing of Might", "Blessing of Kings", "Blessing of Salvation" },
    GetUnit = function(_, c, i) return units[c][i] end,
    ScanClass = function() scanned = scanned + 1 end,
    GetSpellID = function(_, c, name)
      if c == 1 then return name == "Tank" and 4 or 2, 2 end
      return 3, 3
    end,
  }
  LOCALIZED_CLASS_NAMES_MALE = { WARRIOR = "Warrior", ROGUE = "Rogue" }
  m.M.db.ppSend, m.M.db.sbExpire, m.M.db.sbAfterCombat = true, true, false
  COMBAT = false
  OUT = {}; NOW = NOW + 1000
  m.PallyPowerCheck()
  local got = {}
  for _, o in ipairs(OUT) do got[o.msg] = true end
  assert(scanned == 3, "PallyPower's own scan: " .. scanned)
  -- three warriors without Might: one alert for the class; the tank (Salvation) and the dead left out
  assert(got["QSB:N:0:Warrior x3:Blessing of Might"], "class alert")
  assert(got["QSB:E:40:Cara:Blessing of Kings"] and #OUT == 2, "Cara's runs out, Finn fine, Far out of sight: " .. #OUT)
  -- again within the minute: held; the class count changing is the same alert
  units[1][3].hasbuff = 1800
  OUT = {}; NOW = NOW + 5; m.PallyPowerCheck()
  assert(#OUT == 0, "repeated within the minute: " .. #OUT)
  -- one left: his own name (a new alert)
  units[1][2].hasbuff = 1800
  OUT = {}; NOW = NOW + 5; m.PallyPowerCheck()
  assert(#OUT == 1 and OUT[1].msg == "QSB:N:0:Anna:Blessing of Might", "one left: " .. tostring(OUT[1] and OUT[1].msg))
  -- not in a fight, not on another class, not with the option off
  local oldICL = InCombatLockdown; InCombatLockdown = function() return COMBAT end
  COMBAT = true; OUT = {}; NOW = NOW + 120; m.PallyPowerCheck(); assert(#OUT == 0, "in combat")
  InCombatLockdown = oldICL
  COMBAT = false
  CLASS = "MAGE"; m.PallyPowerCheck(); assert(#OUT == 0, "not a paladin")
  CLASS = "PALADIN"; m.M.db.ppSend = false; m.PallyPowerCheck(); assert(#OUT == 0, "option off")
  m.M.db.ppSend = true
  -- without PallyPower: nothing, no error
  local pp = PallyPower; PallyPower = nil
  m.PallyPowerCheck(); assert(#OUT == 0, "no PallyPower")
  PallyPower = pp
  -- the leader shows it like SmartBuff's
  m.PallyPowerCheck()
  assert(#OUT >= 1, "sent again after the minute")
  PallyPower, UnitClass = nil, oldUC
  m.M.db.sbAfterCombat = true
  return "Bob (paladin): PallyPower's missing blessings sent as alerts, a class at once"
end""")

# --- RestedXP party steps ----------------------------------------------------
# a stand-in RestedXP: its update loop (TICK) moves on when UpdateStepCompletion set loadNextStep
RX = r"""
LOADED.RXPGuides = true
C_Timer.After = function(_, fn) fn() end
SENT = {}
function MMT.SendToTeam(msg) assert(#msg < 250, "too long " .. #msg); SENT[#SENT + 1] = msg end
function hooksecurefunc(a, b, c)
  local t, name, fn = a, b, c
  if type(a) == "string" then t, name, fn = _G, a, b end
  local orig = t[name]
  t[name] = function(...) local r = orig(...); fn(...); return r end
end
function UnitIsConnected() return true end
GROUPED = true
function MMT.UnitForMember(k) if GROUPED and k ~= ME and (k == "Anna-Smith" or k == "Bob-Stone") then return "party1" end end
PROGRESS, DONE = 1, {}
RXP = { currentGuide = { key = "Elwynn 1-10", steps = {} } }
function RXP.GetGuideProgress() return PROGRESS end
function RXP.SetStep(n) PROGRESS = n end
function RXP.UpdateStepCompletion()
  local step = RXP.currentGuide.steps[PROGRESS]
  if DONE[step.stepId] then step.completed = true; RXP.loadNextStep = true end   -- like RestedXP
end
function TICK()
  RXP.UpdateStepCompletion()
  if RXP.loadNextStep then RXP.loadNextStep = false; RXP.SetStep(PROGRESS + 1) end
end
function FINISH(id) DONE[id] = true; TICK() end
-- an objective line: RestedXP rebuilds its text from the quest log each time
function RXP.UpdateQuestCompletionData(ref)
  local el = ref.element
  el.text = el.base; el.tooltipText = "tip"
  if el.doneHere then el.completed, el.skip = true, true end   -- like SetElementComplete
end
INCOMPLETE = 0
function RXP.SetElementIncomplete(ref) INCOMPLETE = INCOMPLETE + 1 end
STEPTEXT = 0
function RXP.UpdateStepText() STEPTEXT = STEPTEXT + 1 end
-- every line's function goes through RXP.Call (like RestedXP's addon.Call)
function RXP.Call(label, func, ...) return func(...) end
"""
A.execute(RX); B.execute(RX)
# Anna's guide has a step for her class only (stepId 999)
A.execute('for i, id in ipairs({ 101, 102, 999, 103, 104 }) do RXP.currentGuide.steps[i] = { stepId = id } end')
B.execute('for i, id in ipairs({ 101, 102, 103, 104 }) do RXP.currentGuide.steps[i] = { stepId = id } end')
ENABLE_RX = r"""function(m)
  local f
  for _, x in ipairs(m.features) do if x.key == "rxp" then f = x end end
  assert(f and m.M.db.rxp == false, "RestedXP feature should be off by default")
  m.M.db.rxp = true
  SENT = {}
  f.OnEnable()
  local hello
  for _, s in ipairs(SENT) do if s == "QRX:101:0:Elwynn 1-10" then hello = true end end
  assert(hello, "no step sent on enable: " .. table.concat(SENT, " | "))
  return ME .. ": RestedXP party steps on, step sent"
end"""
run(A, amod, ENABLE_RX); run(B, bmod, ENABLE_RX)
deliver(take(A), B, "Anna-Smith"); deliver(take(B), A, "Bob-Stone")

run(A, amod, r"""function(m)
  PRINTS = {}
  FINISH(101)
  assert(PROGRESS == 1, "Anna moved on without Bob: step " .. PROGRESS)
  assert(m.RestedXP.Held(), "not holding")
  local done
  for _, s in ipairs(SENT) do if s == "QRX:101:1:Elwynn 1-10" then done = true end end
  assert(done, "done not sent: " .. table.concat(SENT, " | "))
  assert(PRINTS[#PRINTS]:find("waiting for Bob", 1, true), "chat: " .. tostring(PRINTS[#PRINTS]))
  TICK(); TICK()
  assert(PROGRESS == 1, "moved on while Bob is behind")
  return "Anna: step 1 done, holds for Bob"
end""")
deliver(take(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  FINISH(101)
  assert(PROGRESS == 2, "Bob is last: should move on, step " .. PROGRESS)
  return "Bob: step 1 done last, moves on at once"
end""")
deliver(take(B), A, "Bob-Stone")
run(A, amod, r"""function(m)
  TICK()
  assert(PROGRESS == 2, "Anna not released: step " .. PROGRESS)
  assert(not m.RestedXP.Held(), "still held")
  assert(PRINTS[#PRINTS]:find("everyone is done", 1, true), "chat: " .. tostring(PRINTS[#PRINTS]))
  return "Anna: Bob done too, both on step 2"
end""")
deliver(take(A), B, "Anna-Smith")

# Bob first this time; Anna's next step is for her class only: Bob doesn't wait for it
run(B, bmod, r"""function(m)
  FINISH(102)
  assert(PROGRESS == 2 and m.RestedXP.Held(), "Bob should hold for Anna")
  return "Bob: step 2 done, holds for Anna"
end""")
deliver(take(B), A, "Bob-Stone")
run(A, amod, r"""function(m)
  FINISH(102)
  assert(PROGRESS == 3, "Anna should move on to her class step: " .. PROGRESS)
  return "Anna: step 2 done last, on to her class-only step"
end""")
deliver(take(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  TICK()
  assert(PROGRESS == 3 and RXP.currentGuide.steps[3].stepId == 103, "Bob not released by Anna's class step: " .. PROGRESS)
  return "Bob: Anna's class-only step doesn't make him wait"
end""")
deliver(take(B), A, "Bob-Stone")

# Go on now, and nobody grouped
run(B, bmod, r"""function(m)
  DELIVER("Anna-Smith", "QRX:102:0:Elwynn 1-10")   -- Anna went back a step: behind Bob
  FINISH(103)
  assert(PROGRESS == 3 and m.RestedXP.Held(), "Bob should hold for Anna (she is behind)")
  SlashCmdList.MMTQOL("rxp go"); TICK()
  assert(PROGRESS == 4, "go didn't let the step through: " .. PROGRESS)
  GROUPED = false
  FINISH(104)
  assert(PROGRESS == 5, "not grouped: should not wait")
  GROUPED = true
  return "Bob: /mmtqol rxp go lets it through; not grouped = no waiting"
end""")

# team counts on the objective lines (Quest Tracker data)
run(A, amod, r"""function(m)
  local function q(have, need, state) return { quests = { [33] = { state = state or 0, obj = { { have = have, need = need } } } } } end
  MMT.modules = { QuestTracker = { enabled = true, store = { quests = {
    ["Anna-Smith"] = q(7, 10), ["Bob-Stone"] = q(6, 10), ["Cara-Moon"] = q(1, 10),   -- Cara isn't in the group
  } } } }
  local el = { tag = "complete", questId = 33, obj = 1, flags = 0, base = "Kobold Vermin slain: 7/10", step = { active = true } }
  local ref = { element = el }
  -- default: the team's total in place of RestedXP's own count (Cara isn't grouped)
  assert(m.M.db.rxCount == "TOTAL", "default count style")
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text == "Kobold Vermin slain: |cff88ccff13/20|r", "total: " .. el.text)
  -- RestedXP's own words without a count: the total goes after it
  el.base = "Kill the kobolds"
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text == "Kill the kobolds |cff88ccff(team 13/20)|r", "no count in the line: " .. el.text)
  el.base = "Kobold Vermin slain: 7/10"
  m.M.db.rxCount = "EACH"
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text == "Kobold Vermin slain: 7/10 |cff88ccff(Bob 6)|r", "each: " .. el.text)
  m.M.db.rxCount = "LOWEST"
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text == "Kobold Vermin slain: 7/10 |cff88ccff(team 6/10)|r", "lowest: " .. el.text)
  assert(el.tooltipText:find("Anna: |cffffffff7/10", 1, true) and el.tooltipText:find("Bob: |cffffffff6/10", 1, true), "tip: " .. el.tooltipText)
  assert(not el.tooltipText:find("Cara", 1, true), "Cara isn't grouped")
  -- RestedXP rebuilds the line: the count is added once, not twice
  RXP.UpdateQuestCompletionData(ref)
  assert(select(2, el.text:gsub("team", "")) == 1, "added twice: " .. el.text)
  -- Bob's quest is ready: he counts as done; Anna is the lowest now
  MMT.modules.QuestTracker.store.quests["Bob-Stone"] = q(3, 10, 1)
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text:find("(team 7/10)", 1, true), "ready quest: " .. el.text)
  -- RestedXP's cap (objMax) applies to everyone
  el.objMax = 5
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text:find("(team 5/5)", 1, true), "cap: " .. el.text)
  el.objMax = nil
  -- nobody else on the quest, an inactive step, the option off, no Quest Tracker: the line stays as it is
  MMT.modules.QuestTracker.store.quests["Bob-Stone"] = nil
  RXP.UpdateQuestCompletionData(ref); assert(el.text == el.base, "alone: " .. el.text)
  MMT.modules.QuestTracker.store.quests["Bob-Stone"] = q(6, 10)
  el.step.active = false
  RXP.UpdateQuestCompletionData(ref); assert(el.text == el.base, "inactive step: " .. el.text)
  el.step.active = true
  m.M.db.rxCount = "OFF"
  RXP.UpdateQuestCompletionData(ref); assert(el.text == el.base, "option off: " .. el.text)
  m.M.db.rxCount = "LOWEST"
  MMT.modules.QuestTracker.enabled = false
  RXP.UpdateQuestCompletionData(ref); assert(el.text == el.base, "Quest Tracker off: " .. el.text)
  MMT.modules.QuestTracker.enabled = true
  -- new Quest Tracker data: the current step's lines are rebuilt
  MMT.modules.QuestTracker.store.quests["Bob-Stone"] = q(9, 10)
  LISTEN.QUESTS_CHANGED("Bob-Stone")
  assert(el.text:find("(team 7/10)", 1, true), "not refreshed: " .. el.text)
  return "Anna: objective lines count the group (total by default, lowest, each), tooltip each member's"
end""")

# the RestedXP tab says so while the Quest Tracker (where the counts come from) is off or missing
run(A, amod, r"""function(m)
  local f
  for _, x in ipairs(m.features) do if x.key == "rxp" then f = x end end
  local shown
  f.qtWarn = { SetShown = function(_, v) shown = v end }
  m.M.db.rxCount = "TOTAL"
  MMT.modules.QuestTracker.enabled = true;  f.Refresh(); assert(shown == false, "note with the Quest Tracker on")
  MMT.modules.QuestTracker.enabled = false; f.Refresh(); assert(shown == true, "no note with the Quest Tracker off")
  local qt = MMT.modules.QuestTracker
  MMT.modules.QuestTracker = nil;           f.Refresh(); assert(shown == true, "no note without the Quest Tracker")
  m.M.db.rxCount = "OFF";                   f.Refresh(); assert(shown == false, "note while counts are off")
  MMT.modules.QuestTracker = qt; qt.enabled = true; m.M.db.rxCount = "TOTAL"; f.qtWarn = nil
  return "Anna: the RestedXP tab notes when the Quest Tracker is off or missing"
end""")

# kill objectives: the group shares the kill, so the line shows who needs the most (not a sum)
run(A, amod, r"""function(m)
  local function q(have) return { quests = { [33] = { state = 0, obj = { { have = have, need = 10 } } } } } end
  local QT = MMT.modules.QuestTracker.store.quests
  QT["Anna-Smith"], QT["Bob-Stone"], QT["Cara-Moon"] = q(7), q(5), nil
  m.M.db.rxCount = "TOTAL"
  RXP.GetQuestObjectives = function() return { { type = "monster" } } end
  local el = { tag = "complete", questId = 33, obj = 1, flags = 0, base = "Kobold Vermin slain: 7/10", step = { active = true, index = 1 } }
  local ref = { element = el }
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text == "Kobold Vermin slain: |cff88ccff5/10|r |cff88ccff(Bob)|r", "Bob needs the most: " .. el.text)
  QT["Bob-Stone"] = q(9)
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text == "Kobold Vermin slain: |cff88ccff7/10|r |cff88ccff(you)|r", "Anna needs the most: " .. el.text)
  QT["Bob-Stone"] = q(7)
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text == "Kobold Vermin slain: |cff88ccff7/10|r", "in sync: no name: " .. el.text)
  -- an item objective stays the team's total
  RXP.GetQuestObjectives = function() return { { type = "item" } } end
  RXP.UpdateQuestCompletionData(ref)
  assert(el.text:find("14/20", 1, true), "items: total: " .. el.text)
  RXP.GetQuestObjectives = nil
  return "Anna: kill objectives show who needs the most, items the team total"
end""")

# item lines (.collect, the Blasted Lands list): the others' bag counts from Team Inventory
run(A, amod, r"""function(m)
  m.M.db.rxCount = "TOTAL"
  MMT.modules.TeamInventory = { enabled = true, store = { chars = {
    ["Bob-Stone"] = { b = { [8391] = 2, [8392] = 1 }, k = { [8391] = 5 } },
    ["Cara-Moon"] = { b = { [8391] = 3 } },   -- not in the group
  } } }
  GetItemInfo = function(id) return ({ [8391] = "Snickerfang Jowl", [8392] = "Blasted Boar Lung", [8396] = "Vulture Gizzard" })[id] end
  -- RestedXP's .collect: writes "Name: have/need" from its own bags each time
  local el = { id = 8391, ids = "8391", count = 0, numRequired = 3, step = { active = true } }
  local function collect(ref) ref.element.text = "Snickerfang Jowl: " .. ref.element.count .. "/3"; ref.element.tooltipText = "tip" end
  local ref = { element = el, callback = collect }
  RXP.Call("collect", collect, ref)
  assert(el.text == "Snickerfang Jowl: |cff88ccff2/6|r", "collect total: " .. el.text)
  assert(el.tooltipText:find("Bob: |cffffffff2/3", 1, true) and not el.tooltipText:find("Cara", 1, true), "tip: " .. el.tooltipText)
  -- the bank only when RestedXP counts it; capped at what each one needs
  el.includeBank = true
  RXP.Call("collect", collect, ref)
  assert(el.text == "Snickerfang Jowl: |cff88ccff3/6|r", "bank: " .. el.text)
  el.includeBank = nil
  -- the guide's own words before the item line stay
  local function collect2(r) r.element.text = "Kill hyenas 1/2\nSnickerfang Jowl: 1/3" end
  el.count = 1
  RXP.Call("collect", collect2, { element = el, callback = collect2 })
  assert(el.text == "Kill hyenas 1/2\nSnickerfang Jowl: |cff88ccff3/6|r", "rawtext: " .. el.text)
  -- Bob loots: the ticker runs the line again, and it is redrawn
  MMT.modules.TeamInventory.store.chars["Bob-Stone"].b[8391] = 3
  el.count = 0
  local before = STEPTEXT
  RXP.Call("collect", collect, ref)
  assert(el.text:find("3/6", 1, true) and STEPTEXT > before, "Bob's loot: " .. el.text)
  before = STEPTEXT
  RXP.Call("collect", collect, ref)
  assert(STEPTEXT == before, "redrawn without a change")
  -- the Blasted Lands list: each item line
  local bl = { step = { active = true } }
  local function blasted(r) r.element.text = "Collect the following items:\n- Vulture Gizzard: 0/14\n- Blasted Boar Lung: 3/6\n- Snickerfang Jowl: 0/5" end
  RXP.Call("blastedLands", blasted, { element = bl, callback = blasted })
  assert(bl.text == "Collect the following items:\n- Vulture Gizzard: |cff88ccff0/28|r\n- Blasted Boar Lung: |cff88ccff4/12|r\n- Snickerfang Jowl: |cff88ccff3/10|r", "blasted: " .. bl.text)
  -- other lines are left alone; nobody else's bags (Team Inventory off): as RestedXP wrote it
  local other = { step = { active = true } }
  RXP.Call("goto", function(r) r.element.text = "Snickerfang Jowl: 0/3" end, { element = other })
  assert(other.text == "Snickerfang Jowl: 0/3", "goto changed")
  MMT.modules.TeamInventory.enabled = false
  RXP.Call("collect", collect, ref)
  assert(el.text == "Snickerfang Jowl: 0/3", "Team Inventory off: " .. el.text)
  MMT.modules.TeamInventory = nil
  return "Anna: item lines (collect, Blasted Lands) count the group's bags from Team Inventory"
end""")


# waiting, objective by objective: a done objective stays open while a grouped member still needs it
# (also on a step shown beside the current one - RestedXP's sticky steps finish on their own)
run(A, amod, r"""function(m)
  local function q(have, need) return { quests = { [44] = { state = 0, obj = { { have = have, need = need } } } } } end
  local QT = MMT.modules.QuestTracker.store.quests
  QT["Anna-Smith"], QT["Bob-Stone"] = q(1, 1), q(0, 1)
  m.M.db.rxWait, m.M.db.rxChat, m.M.db.rxCount = true, true, "TOTAL"
  PRINTS = {}
  local el = { tag = "complete", questId = 44, obj = 1, flags = 0, base = "1/1 Pristine Tigress Fang", title = "Pristine Tigress Fang",
    step = { active = true, sticky = true, index = 9 }, doneHere = true }
  local ref = { element = el }
  RXP.UpdateQuestCompletionData(ref)
  assert(el.completed == false and el.skip == false and INCOMPLETE >= 1, "Anna's fang should stay open for Bob")
  assert(el.text:find("1/2", 1, true), "team count: " .. el.text)
  assert(PRINTS[#PRINTS]:find("Pristine Tigress Fang done - waiting for Bob", 1, true), "chat: " .. tostring(PRINTS[#PRINTS]))
  local said = #PRINTS
  RXP.UpdateQuestCompletionData(ref)
  assert(el.completed == false and #PRINTS == said, "held again, said once")
  -- Bob loots his: the Quest Tracker's data comes in, the objective is done for everyone
  QT["Bob-Stone"] = q(1, 1)
  LISTEN.QUESTS_CHANGED("Bob-Stone")
  assert(el.completed == true and el.skip == true, "not ticked once Bob has it")
  assert(PRINTS[#PRINTS]:find("everyone has Pristine Tigress Fang", 1, true), "chat: " .. tostring(PRINTS[#PRINTS]))
  assert(m.RestedXP.HeldObjectives() == 0, "still held")
  -- Go on now lets a held objective go
  el.step.active = false   -- (that step is done)
  QT["Bob-Stone"] = q(0, 1)
  local el2 = { tag = "complete", questId = 44, obj = 1, flags = 0, base = "1/1 Pristine Tigress Fang", title = "Fang",
    step = { active = true, index = 9 }, doneHere = true }
  RXP.UpdateQuestCompletionData({ element = el2 })
  assert(el2.completed == false and m.RestedXP.HeldObjectives() == 1, "el2 not held")
  SlashCmdList.MMTQOL("rxp go")
  assert(el2.completed == true and m.RestedXP.HeldObjectives() == 0, "go didn't let it through: completed=" .. tostring(el2.completed) .. " held=" .. m.RestedXP.HeldObjectives() .. " " .. table.concat(PRINTS, " | "))
  -- waiting off: ticks at once
  m.M.db.rxWait = false
  local el3 = { tag = "complete", questId = 44, obj = 1, flags = 0, base = "x 1/1", step = { active = true }, doneHere = true }
  RXP.UpdateQuestCompletionData({ element = el3 })
  assert(el3.completed == true, "waiting off should not hold")
  m.M.db.rxWait = true
  return "Anna: a done objective waits for Bob (sticky steps too), ticks when he has it; Go on now"
end""")

# --- Never loot (Loot Distribution's hook) ----------------------------------
run(A, amod, r"""function(m)
  assert(LOOTSKIP and LOOTSKIP.name == "QoL" and #LOOTSKIP.options == 3, "not registered")
  local ITEMS = { [10] = { 0, 5 }, [11] = { 0, 0 }, [12] = { 1, 50 }, [13] = { 0, 7 }, [14] = { 2, 90 } }   -- quality, sell price
  C_Item.GetItemInfo = function(link) local id = tonumber(tostring(link):match("item:(%d+)")); local it = ITEMS[id]
    if it then return "x", link, it[1], 1, 1, nil, nil, 1, nil, 1, it[2] end end
  local function L(id) return "|Hitem:" .. id .. "::|h[x]|h" end
  local skip = LOOTSKIP.skip
  -- both off by default: nothing skipped
  assert(skip(L(10)) == nil and skip(L(12)) == nil, "off by default")
  -- Dejunk: global junk list, the profile's "not junk" wins
  DJ.global.inclusions["12"] = true; DJ.global.inclusions["14"] = true
  DJ.profiles.profileMap.DEFAULT_PROFILE.settings.exclusions["14"] = true
  DJ_FIRE()
  m.M.db.lsDejunk = true
  assert(skip(L(12)) == "Dejunk junk list", "dejunk 12: " .. tostring(skip(L(12))))
  assert(skip(L(14)) == nil, "profile not-junk should win")
  assert(skip(L(10)) == nil, "grey without baganator option")
  -- Dejunk not loaded: greyed, nothing skipped
  LOADED.Dejunk = nil
  local ok, why = LOOTSKIP.options[1].usable()
  assert(not ok and why:find("Dejunk"), "usable: " .. tostring(why))
  assert(skip(L(12)) == nil, "dejunk not loaded")
  LOADED.Dejunk = true
  m.M.db.lsDejunk = false
  -- Baganator: greys with a sell price, Junk by hand, another category by hand wins
  m.M.db.lsBaganator = true
  assert(skip(L(10)) == "Baganator junk", "grey with value")
  assert(skip(L(11)) == nil, "grey without value")
  assert(skip(L(12)) == nil, "white not junk")
  BG_MOVE("i:12", nil, "default_junk")
  assert(skip(L(12)) == "Baganator junk", "junk by hand")
  BG_MOVE("i:13", nil, "default_other")
  assert(skip(L(13)) == nil, "grey put into another category")
  -- Baganator takes its junk from Dejunk: Dejunk's "not junk" beats the grey rule
  BG().junk_plugin = "dejunk"
  DJ.global.exclusions["10"] = true; DJ_FIRE()
  assert(skip(L(10)) == nil, "dejunk not-junk via baganator")
  DJ.global.inclusions["14"] = nil; DJ.profiles.profileMap.DEFAULT_PROFILE.settings.exclusions["14"] = nil
  DJ.global.inclusions["14"] = true; DJ_FIRE()
  assert(skip(L(14)) == "Baganator junk", "dejunk junk via baganator")
  -- shown only when installed: switched off still shown (greyed), not installed hidden
  assert(LOOTSKIP.options[1].shown() and LOOTSKIP.options[2].shown(), "installed: shown")
  LOADED.Dejunk = false
  assert(LOOTSKIP.options[1].shown(), "switched off: still shown")
  LOADED.Dejunk = nil
  assert(not LOOTSKIP.options[1].shown() and LOOTSKIP.options[2].shown(), "not installed: hidden")
  LOADED.Dejunk = true
  -- module off: nothing, options greyed with the reason
  m.M.enabled = false
  assert(skip(L(12)) == nil, "module off")
  local ok2, why2 = LOOTSKIP.options[2].usable()
  assert(not ok2 and why2:find("switched off"), "usable off: " .. tostring(why2))
  m.M.enabled = true
  return "Anna: never loot - Dejunk lists and Baganator junk for Loot Distribution's hook"
end""")

# --- Never loot by auction price (LootPrice.lua) ----------------------------
run(A, amod, r"""function(m)
  local db = m.M.db
  db.lsDejunk, db.lsBaganator = false, false
  local ITEMS = { [20] = { 1, 30 }, [21] = { 1, 30 }, [22] = { 1, 9000 }, [23] = { 2, 10 }, [24] = { 1, 30 } }   -- quality, sell price
  C_Item.GetItemInfo = function(link) local id = tonumber(tostring(link):match("item:(%d+)")); local it = ITEMS[id]
    if it then return "x", link, it[1], 1, 1, nil, nil, 1, nil, 1, it[2] end end
  local function L(id) return "|Hitem:" .. id .. "::|h[x]|h" end
  local AH = { [20] = { 400, 1 }, [21] = { 80000, 2 }, [23] = { 10, 0 }, [24] = { 900, 30 } }   -- price, age (days)
  Auctionator = { API = { v1 = {
    GetAuctionPriceByItemLink = function(_, link) local a = AH[tonumber(link:match("item:(%d+)"))]; return a and a[1] end,
    GetAuctionAgeByItemLink = function(_, link) local a = AH[tonumber(link:match("item:(%d+)"))]; return a and a[2] end,
  } } }
  time = time or os.time
  local FJ = { [20] = { min = 99999, t = time() - 86400 * 5 }, [22] = { min = 700, t = time() } }
  FojjiCoreNS = { Auctions = { Store = function() return { items = FJ } end } }
  local skip = LOOTSKIP.skip
  assert(skip(L(20)) == nil, "off by default")
  db.lsPrice = true
  -- the amount as written
  local P = m.ParseMoney
  assert(P("1g 20s 5c") == 12005 and P("50s") == 5000 and P("1g20s") == 12000 and P("75c") == 75, "g/s/c")
  assert(P("2.5g") == 25000 and P("2") == 20000 and P("0,5") == 5000 and P(" 3G ") == 30000, "plain / decimals")
  assert(P("") == nil and P("abc") == nil and P("5x") == nil and P("1g fish") == nil and P("-1") == nil, "bad text")
  assert(m.Money(12005) == "1g 20s 5c" and m.Money(5000) == "50s" and m.Money(0) == "0c", "shown back")
  -- below 50s at Auctionator: left; above: looted
  assert(tostring(skip(L(20))):find("4s.*Auctionator.*50s"), "cheap: " .. tostring(skip(L(20))))
  assert(skip(L(21)) == nil, "worth it")
  -- quality above the cap: looted however cheap
  assert(skip(L(23)) == nil, "green looted")
  db.lpQuality = 2
  assert(skip(L(23)), "green left when the cap allows")
  db.lpQuality = 1
  -- only FojjiCore has it
  assert(tostring(skip(L(22))):find("FojjiCore"), "fojji price: " .. tostring(skip(L(22))))
  -- FojjiCore first: its 9g99s for item 20
  db.lpOrder = "FOJJI"
  assert(skip(L(20)) == nil, "fojji first")
  -- the newest: Auctionator's (1 day) beats FojjiCore's (5 days)
  db.lpOrder = "NEWEST"
  assert(skip(L(20)), "newest")
  db.lpOrder = "AUCTIONATOR"
  -- too old: no price -> the fallback
  db.lpAge = 7
  assert(skip(L(24)) == nil, "old price, fallback loot")
  db.lpFallback = "VENDOR"
  assert(tostring(skip(L(24))):find("vendor"), "vendor fallback: " .. tostring(skip(L(24))))
  db.lpFallback = "LEAVE"
  assert(skip(L(24)) == "no auction price", "leave fallback")
  db.lpAge, db.lpFallback = 0, "LOOT"
  -- a source switched off
  db.lpFojji = false
  assert(skip(L(22)) == nil, "fojji off: no price, looted")
  db.lpFojji = true
  -- a full stack's worth: 4s x 20 = 80s, above the 50s
  ITEMS[20][3] = 20
  C_Item.GetItemInfo = function(link) local id = tonumber(tostring(link):match("item:(%d+)")); local it = ITEMS[id]
    if it then return "x", link, it[1], 1, 1, nil, nil, it[3] or 1, nil, 1, it[2] end end
  db.lpStack = true
  assert(skip(L(20)) == nil, "full stack worth it")
  db.lpMin = 100000
  assert(tostring(skip(L(20))):find("stack of 20"), "stack text: " .. tostring(skip(L(20))))
  db.lpMin, db.lpStack = 5000, false
  -- a role wants it: looted
  MMT.MembersForItem = function() return { "Bob-Stone" } end
  assert(skip(L(20)) == nil, "role wants it")
  MMT.MembersForItem = nil
  -- the Never Loot tab's checkbox is the same setting
  LOOTSKIP.options[3].set(false)
  assert(skip(L(20)) == nil and db.lsPrice == false, "tab checkbox")
  Auctionator, FojjiCoreNS = nil, nil
  return "Anna: never loot by auction price - sources, order, age, fallbacks, quality, roles"
end""")

# --- every module's settings in one transfer (ModuleSync.lua) ---------------
for lua in (A, B):
    lua.execute(r"""
-- (a tiny serializer for the test; the core's own is MMT.Serialize / MMT.Deserialize)
local function ser(v)
  if type(v) == "table" then
    local t = {}
    for k, x in pairs(v) do t[#t + 1] = "[" .. ser(k) .. "]=" .. ser(x) end
    return "{" .. table.concat(t, ",") .. "}"
  end
  return type(v) == "string" and ("%q"):format(v) or tostring(v)
end
function MMT.Serialize(v) return ser(v) end
function MMT.Deserialize(s) local f = loadstring("return " .. s); return f and f() end
BUFFS = { name = "BuffTimers", title = "Buffs", db = { iconSize = 30, stance = { where = "OFF" }, note = "a;b=c|d" } }
function BUFFS.SyncData(self) return MMT.CopyTable(self.db) end
MMT.modules = { BuffTimers = BUFFS }
function MMT.SyncableModules() return { BUFFS } end
IMPORTED, STORED = {}, {}
function MMT.ImportModuleSettings(name, data, from) IMPORTED[name] = { data = data, from = from }; return true end
function MMT.StoreModuleSettings(name, data) STORED[name] = data; return true end
""")
run(A, amod, r"""function(m)
  OUT = {}
  BUFFS.db.iconSize = 44
  MMT.modules.QuestTracker = nil
  local ok, text = m.SendAllModules("Bob-Stone")
  assert(ok and text:find("Bob Stone", 1, true), tostring(text))
  assert(OUT[1].msg:find("^QMSH:%d+:1:%d+:Buffs$"), "head: " .. OUT[1].msg)
  return "Anna: every module's settings sent to Bob in one transfer"
end""")
deliver_to(out(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  MMT.modules = { BuffTimers = BUFFS }   -- Bob has Buffs; Cooldowns isn't loaded here
  assert(DIALOG and DIALOG.text:find("settings of 1 modules", 1, true) and DIALOG.text:find("Buffs", 1, true), "no dialog: " .. tostring(DIALOG and DIALOG.text))
  assert(next(IMPORTED) == nil, "applied before asking")
  OUT = {}
  DIALOG.ok(); DIALOG = nil
  local got = IMPORTED.BuffTimers
  assert(got and got.data.iconSize == 44 and got.data.stance.where == "OFF" and got.data.note == "a;b=c|d" and got.from == "Anna Smith", "not applied as sent")
  local d = false
  for _, o in ipairs(OUT) do if o.msg:find("^QMSR:%d+:D:1:1$") then d = true end end
  assert(d, "no done reply")
  return "Bob: asked once, the settings applied as sent, Anna told"
end""")

# --- RestedXP layout to the team ------------------------------------------
RXL = r"""
RXP.settings = { profile = { framePositions = { RXPFrame = { { "TOPLEFT", "UIParent", "TOPLEFT", 10, -20 } } },
  frameSizes = { RXPFrame = { 300, 200 } }, windowScale = 1, arrowScale = 1, hideGuideWindow = false, theme = "RXP Blue" } }
RXP.settings.saved, RXP.settings.loaded = 0, 0
function RXP.settings:SaveFramePositions() self.saved = self.saved + 1 end
function RXP.settings:LoadFramePositions() self.loaded = self.loaded + 1 end
"""
A.execute(RXL); B.execute(RXL)
run(A, amod, r"""function(m)
  local p = RXP.settings.profile
  p.framePositions.RXPFrame[1][4], p.windowScale, p.arrowScale, p.theme = 400, 0.8, 1.5, "DarkMode"
  OUT = {}
  local ok, text = m.SendRxpLayout(false)
  assert(ok and RXP.settings.saved == 1, "not sent / places not saved first: " .. tostring(text))
  local head = SENT[#SENT]
  assert(head and head:find("^QRXLH:%d+:1:%d+:RestedXP layout$"), "head: " .. tostring(head))
  for _, o in ipairs(OUT) do assert(not o.msg:find("=.*;"), "a ; in the payload") end
  return "Anna: RestedXP layout sent"
end""")
deliver(take(A), B, "Anna-Smith"); deliver_to(out(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  assert(DIALOG and DIALOG.text:find("window places, sizes and scales", 1, true), "no dialog: " .. tostring(DIALOG and DIALOG.text))
  local p = RXP.settings.profile
  assert(p.windowScale == 1, "applied before asking")
  DIALOG.ok(); DIALOG = nil
  FLUSH()
  assert(p.windowScale == 0.8 and p.arrowScale == 1.5 and p.framePositions.RXPFrame[1][4] == 400, "layout not applied")
  assert(p.theme == "RXP Blue", "an option came along without 'all'")
  assert(RXP.settings.loaded == 1, "windows not moved")
  return "Bob: asked, RestedXP layout applied and the windows moved"
end""")
run(A, amod, r"""function(m)
  OUT = {}
  SENT = {}
  local ok = m.SendRxpLayout(true)
  assert(ok and SENT[1] and SENT[1]:find("RestedXP layout and options$"), "all: " .. tostring(SENT[1]))
  return "Anna: layout and options sent"
end""")
deliver(take(A), B, "Anna-Smith"); deliver_to(out(A), B, "Anna-Smith")
run(B, bmod, r"""function(m)
  DIALOG.ok(); DIALOG = nil
  FLUSH()
  assert(RXP.settings.profile.theme == "DarkMode", "options not applied")
  return "Bob: options applied too"
end""")

# RestedXP's Active Party Steps as a name strip on the guide window (RestedXPParty.lua)
run(A, amod, r"""function(m)
  local frame = { shown = true, hooks = {} }
  function frame:HookScript(ev, fn) self.hooks[ev] = fn end
  function frame:Show() self.shown = true if self.hooks.OnShow then self.hooks.OnShow(self) end end
  function frame:Hide() self.shown = false end
  function frame:IsShown() return self.shown end
  function frame:ClearAllPoints() self.point = nil end
  function frame:SetPoint(p, rel) self.point = { p, rel } end
  function frame:StartMoving() self.point = { "MOVED" } end
  function frame:StopMovingOrSizing() end
  function frame:IsMouseOver() return false end
  local widget = { frame = frame, SetActiveTab = function(w, p) w.tab = p end }
  RXP.RXPFrame = CreateFrame()
  RXP.GetGuideProgress = function() return 61 end
  RXP.SetStep = RXP.SetStep or function() end
  RXP.v2 = { state = { activePartyStepFrame = widget, player = {
      Bertouz = { pendingActivePartySteps = { { index = 55 } } },
      Celashan = { pendingActivePartySteps = { { index = 61 } } } } },
    GetActivePartyPlayers = function() return { "Bertouz", "Celashan" } end,
    RefreshActivePartyTabs = function() frame:Show() end }
  m.M.db.rxp = true
  assert(m.M.db.rxPartyStrip == true, "strip on by default")
  local list = m.RxpPartyMembers()
  assert(#list == 2 and list[1].name == "Bertouz" and list[1].index == 55 and list[2].index == 61, "members")
  local themed = 0
  RXP.v2.GetTheme = function() return { font = "Fonts\FRIZQT__.TTF", edge = {}, backgroundColors = { common = { 0, 0, 0, 1 } },
    borderColors = { commonEdge = { 1, 1, 1, 1 } }, textColor = { title = { 1, 1, 1 }, inactivePartyTab = { 0.7, 0.7, 0.7 } } } end
  RXP.ui = { v2 = { ApplyFrameBackdrop = function(_, frame, edge, bg, border) themed = themed + 1 end } }
  m.RxpPartyHook()
  assert(themed >= 2, "tabs not in RestedXP's theme: " .. themed)
  assert(frame.shown == false, "RestedXP's window should be hidden")
  RXP.v2.RefreshActivePartyTabs(RXP.v2)
  assert(frame.shown == false, "RestedXP showing it again should be undone")
  -- hover: beside the guide window, and it stays there
  m.RxpPartyShow("Bertouz")
  assert(frame.shown and widget.tab == "Bertouz", "hover shows Bertouz's tab")
  local function beside() return frame.point and frame.point[1] == "TOPLEFT" and frame.point[2] == RXP.RXPFrame end
  assert(beside(), "not beside the guide window")
  frame:SetPoint("CENTER", UIParent)           -- RestedXP's ApplyStatus / saved place
  assert(beside(), "RestedXP moved it away")
  frame:StartMoving()                          -- its tabs drag it
  assert(beside(), "dragged away")
  m.RxpPartyHide()
  assert(frame.shown == false, "hidden after hover")
  frame:SetPoint("CENTER", UIParent)
  assert(frame.point[1] == "CENTER", "not ours while hidden")
  m.M.db.rxPartyStrip = false
  m.RxpPartyOff()
  assert(frame.shown == true, "off: RestedXP's own window again")
  m.M.db.rxPartyStrip = true
  -- RestedXP's new guide window (the old RXPFrame stays hidden at the screen's left edge)
  local v2win = CreateFrame()
  RXP.v2.GetGuideWindowAnchorFrame = function() return v2win end
  assert(m.RxpGuideFrame() == v2win, "the new guide window first")
  RXP.v2.GetGuideWindowAnchorFrame = function() return nil end
  assert(m.RxpGuideFrame() == RXP.RXPFrame, "the old one without it")
  RXP.v2.GetGuideWindowAnchorFrame = nil
  return "RestedXP party steps: strip members, window hidden, kept beside the guide window, back when off"
end""")

# SmartBuff's range check with a secret range (in combat): no error, counts as in range
run(A, amod, r"""function(m)
  SMARTBUFF_UnitIsOutOfBuffRange = function(spell, unit)
    if unit == "party1" then error("attempt to compare local 'inRange' (a secret boolean value)") end
    return unit == "party2"
  end
  assert(m.WrapSmartBuffRange(), "not wrapped")
  assert(SMARTBUFF_UnitIsOutOfBuffRange(21562, "party1") == false, "secret range: in range")
  assert(SMARTBUFF_UnitIsOutOfBuffRange(21562, "party2") == true, "readable range kept")
  assert(m.sbRange.caught == 1, "caught count")
  return "SmartBuff: secret range caught"
end""")

# boss loot reminder: my corpse check -> QBLK, the leader names who still has loot
run(A, amod, r"""function(m)
  local B = m.BossLoot
  local save = { IsInInstance = IsInInstance, UnitGUID = UnitGUID, UnitName = UnitName, UnitIsBossMob = UnitIsBossMob,
    UnitClassification = UnitClassification, UnitLevel = UnitLevel, CanLootUnit = CanLootUnit, IsInGroup = IsInGroup }
  m.M.db.bossLoot = true
  MMT.PlayerFull = MMT.PlayerFull or function() return ME end
  m.M.db.blShow = "ALL"   -- (earlier parts set an FTL leader)
  -- timers wait until run (the reminder comes after the reports)
  local after, timers = C_Timer.After, {}
  C_Timer.After = function(_, fn) timers[#timers + 1] = fn end
  local function RunTimers() local n = 0 while #timers > 0 and n < 50 do n = n + 1 table.remove(timers, 1)() end end
  local LOOT = true
  IsInInstance = function() return true, "party" end
  UnitGUID = function(u) if u == "target" then return "Creature-0-1-2-3-5709-0001" end end
  local realName = UnitName
  UnitName = function(u) if u == "target" then return "Shade of Eranikus" end return realName(u) end
  UnitIsBossMob = function() return false end
  UnitClassification = function() return "elite" end
  UnitLevel = function() return 55 end
  CanLootUnit = function(g) return LOOT end
  IsInGroup = function() return false end
  EVENTS.ENCOUNTER_START(1, "Shade of Eranikus")
  EVENTS.PLAYER_TARGET_CHANGED()
  SENT = {}
  PRINTS = {}
  EVENTS.ENCOUNTER_END(1, "Shade of Eranikus", 1, 5, 0)
  RunTimers()
  assert(B.mine["Shade of Eranikus"], "corpse not watched")
  assert(SENT[1] == "QBLG:Shade of Eranikus:Creature-0-1-2-3-5709-0001", "corpse shared: " .. tostring(SENT[1]))
  assert(SENT[2] == "QBLK:Shade of Eranikus:1", "sent: " .. tostring(SENT[2]))
  -- the leader (here: this client) has me with loot left, and a team member
  B.OnReport("Bob-Realm", nil, "Shade of Eranikus:1")
  local left = m.BossLootLeft("Shade of Eranikus")
  assert(#left == 2, "two with loot left: " .. #left)
  RunTimers()
  local said = false
  for _, p in ipairs(PRINTS) do if p:find("Loot Shade of Eranikus:", 1, true) then said = true end end
  assert(said, "no reminder")
  -- I loot it, then Bob
  LOOT = false
  EVENTS.LOOT_CLOSED()
  RunTimers()
  assert(SENT[#SENT] == "QBLK:Shade of Eranikus:0", "looted not sent: " .. tostring(SENT[#SENT]))
  assert(#m.BossLootLeft("Shade of Eranikus") == 1, "Bob left")
  PRINTS = {}
  B.OnReport("Bob-Realm", nil, "Shade of Eranikus:0")
  assert(B.kills["Shade of Eranikus"].done, "not done")
  assert(PRINTS[1] and PRINTS[1]:find("Everyone has looted Shade of Eranikus", 1, true), "no all-done line: " .. tostring(PRINTS[1]))
  -- a boss nobody had loot on: no reminder
  PRINTS = {}
  B.OnReport("Bob-Realm", nil, "Hakkar:0")
  assert(not B.kills["Hakkar"] and #PRINTS == 0, "a 0 alone starts nothing")
  for k, v in pairs(save) do _G[k] = v end
  C_Timer.After = after
  m.M.db.bossLoot = false
  m.M.db.blShow = "LEADER"
  return "boss loot: corpse watched, reminder, everyone looted"
end""")

# boss loot: a Tarnished Undermine Real left in my loot window is sent (":R") and named
run(A, amod, r"""function(m)
  local B = m.BossLoot
  local save = { IsInInstance = IsInInstance, UnitGUID = UnitGUID, UnitName = UnitName, CanLootUnit = CanLootUnit,
    IsInGroup = IsInGroup, GetNumLootItems = GetNumLootItems, GetLootSlotLink = GetLootSlotLink, GetLootSourceInfo = GetLootSourceInfo, GetLootSlotInfo = GetLootSlotInfo }
  m.M.db.bossLoot = true
  MMT.PlayerFull = MMT.PlayerFull or function() return ME end
  m.M.db.blShow = "ALL"
  local after, timers = C_Timer.After, {}
  C_Timer.After = function(_, fn) timers[#timers + 1] = fn end
  local function RunTimers() local n = 0 while #timers > 0 and n < 50 do n = n + 1 table.remove(timers, 1)() end end
  local G = "Creature-0-1-2-3-9999-0001"
  local SLOTS = { "|cffffffff|Hitem:1:::|h[Linen Cloth]|h|r", "|cff0070dd|Hcurrency:3469:1|h[Angelaufener Real aus Undermine]|h|r", "|cffffffff|Hitem:3:::|h[Head of the Trade Prince]|h|r" }
  IsInInstance = function() return true, "raid" end
  UnitGUID = function(u) if u == "target" then return G end end
  local realName = UnitName
  UnitName = function(u) if u == "target" then return "Gallywix" end return realName(u) end
  CanLootUnit = function() return true end
  IsInGroup = function() return false end
  GetNumLootItems = function() return #SLOTS end
  GetLootSlotLink = function(i) return SLOTS[i] end
  GetLootSourceInfo = function() return G, 1 end
  GetLootSlotInfo = function(i) local q = SLOTS[i] and SLOTS[i]:find("Head of", 1, true) ~= nil return nil, nil, 1, nil, 1, false, q, q and 1234 or nil end
  EVENTS.ENCOUNTER_START(2, "Gallywix")
  EVENTS.PLAYER_TARGET_CHANGED()
  SENT, PRINTS = {}, {}
  EVENTS.ENCOUNTER_END(2, "Gallywix", 1, 5, 1)
  RunTimers()
  assert(SENT[#SENT] == "QBLK:Gallywix:1", "sent: " .. tostring(SENT[#SENT]))
  -- I open the loot, take the cloth, leave the Real
  EVENTS.LOOT_OPENED()
  table.remove(SLOTS, 1)
  EVENTS.LOOT_SLOT_CLEARED(1)
  EVENTS.LOOT_CLOSED()
  RunTimers()
  assert(SENT[#SENT] == "QBLK:Gallywix:1:RQ", "real/quest not sent: " .. tostring(SENT[#SENT]))
  B.OnReport("Bob-Realm", nil, "Gallywix:1")
  PRINTS = {}
  m.BossLootRemind("Gallywix")
  local real, plain, quest = false, false, false
  for _, p in ipairs(PRINTS) do
    if p:find("to loot the Tarnished Undermine Real!", 1, true) and not p:find("Bob", 1, true) then real = true end
    if p:find("Bob has not looted it yet", 1, true) then plain = true end
    if p:find("still has a quest item on it!", 1, true) and not p:find("Bob", 1, true) then quest = true end
  end
  assert(real and plain and quest, "reminder lines: " .. table.concat(PRINTS, " / "))
  -- I take the Real too: corpse empty, 0 without R
  SLOTS = {}
  CanLootUnit = function() return false end
  EVENTS.LOOT_OPENED()
  EVENTS.LOOT_CLOSED()
  RunTimers()
  assert(SENT[#SENT] == "QBLK:Gallywix:0", "looted: " .. tostring(SENT[#SENT]))
  assert(not B.kills["Gallywix"].real[ME] and not B.kills["Gallywix"].quest[ME], "real/quest cleared")
  for k, v in pairs(save) do _G[k] = v end
  C_Timer.After = after
  m.M.db.bossLoot = false
  m.M.db.blShow = "LEADER"
  return "boss loot: Undermine Real and quest item named"
end""")

# boss loot: the corpse is shared (QBLG), so a character that never saw the boss checks it too
run(A, amod, r"""function(m)
  local B = m.BossLoot
  local save = { IsInInstance = IsInInstance, UnitGUID = UnitGUID, CanLootUnit = CanLootUnit }
  m.M.db.bossLoot = true
  MMT.PlayerFull = MMT.PlayerFull or function() return ME end
  local after, timers = C_Timer.After, {}
  C_Timer.After = function(_, fn) timers[#timers + 1] = fn end
  local function RunTimers() local n = 0 while #timers > 0 and n < 50 do n = n + 1 table.remove(timers, 1)() end end
  local G = "Creature-0-1-2-3-7777-0001"
  IsInInstance = function() return true, "party" end
  UnitGUID = function() return nil end           -- I never target the boss
  CanLootUnit = function(g) return g == G end
  EVENTS.ENCOUNTER_START(3, "Ragefire Trogg")
  SENT = {}
  EVENTS.ENCOUNTER_END(3, "Ragefire Trogg", 1, 5, 1)
  RunTimers()
  assert(#SENT == 0, "nothing known, nothing sent: " .. tostring(SENT[1]))
  assert(B.mine["Ragefire Trogg"] and not next(B.mine["Ragefire Trogg"].guids), "waits for its corpse")
  B.OnGuids("Main-Realm", nil, "Ragefire Trogg:" .. G)
  RunTimers()
  assert(B.mine["Ragefire Trogg"] and B.mine["Ragefire Trogg"].guids[G], "shared corpse not watched")
  assert(SENT[#SENT] == "QBLK:Ragefire Trogg:1", "sent: " .. tostring(SENT[#SENT]))
  -- and the one who knew it sends it at the end
  UnitGUID = function(u) if u == "target" then return G end end
  local realName = UnitName
  UnitName = function(u) if u == "target" then return "Gallywix" end return realName(u) end
  EVENTS.ENCOUNTER_START(4, "Gallywix")
  EVENTS.PLAYER_TARGET_CHANGED()
  SENT = {}
  EVENTS.ENCOUNTER_END(4, "Gallywix", 1, 5, 1)
  assert(SENT[1] == "QBLG:Gallywix:" .. G, "guids not sent: " .. tostring(SENT[1]))
  RunTimers()
  UnitName = realName
  for k, v in pairs(save) do _G[k] = v end
  C_Timer.After = after
  m.M.db.bossLoot = false
  -- the game hid the boss: the first loot window after the kill gives its corpse
  local save2 = { GetNumLootItems = GetNumLootItems, GetLootSlotLink = GetLootSlotLink, GetLootSourceInfo = GetLootSourceInfo }
  local H = "Creature-0-1-2-3-8888-0001"
  m.M.db.bossLoot = true
  local inst = IsInInstance
  IsInInstance = function() return true, "party" end
  UnitGUID = function() return nil end
  CanLootUnit = function(g) return g == H end
  EVENTS.ENCOUNTER_START(5, "Bael'Gar")
  EVENTS.ENCOUNTER_END(5, "Bael'Gar", 1, 5, 1)
  assert(B.mine["Bael'Gar"] and not next(B.mine["Bael'Gar"].guids), "pending kill not kept")
  GetNumLootItems = function() return 1 end
  GetLootSlotLink = function() return "|cffffffff|Hitem:1:::|h[Linen Cloth]|h|r" end
  GetLootSourceInfo = function() return H, 1 end
  SENT = {}
  EVENTS.LOOT_OPENED()
  assert(B.mine["Bael'Gar"].guids[H], "corpse not taken from the loot window")
  assert(SENT[1] == "QBLG:Bael'Gar:" .. H, "corpse not shared: " .. tostring(SENT[1]))
  for k, v in pairs(save2) do _G[k] = v end
  -- a wipe keeps nothing
  EVENTS.ENCOUNTER_START(6, "Hakkar")
  EVENTS.ENCOUNTER_END(6, "Hakkar", 1, 5, 0)
  assert(not B.mine["Hakkar"], "a wipe is watched")
  IsInInstance = inst
  m.M.db.bossLoot = false
  RunTimers()
  -- daily Reals: a Real boss (Bael'Gar, encounter 235) gives me one; once I have it, "D"
  m.M.db.bossLoot = true
  m.M.db.blDaily = nil
  IsInInstance = function() return true, "party" end
  GetServerTime = GetServerTime or function() return 1000000 end
  C_CurrencyInfo = C_CurrencyInfo or { GetCurrencyInfo = function() return { quantity = 10, maxQuantity = 0 } end }
  local BG = "Creature-0-1-2-3-9016-0002"
  B.mine["Bael'Gar"] = nil
  CanLootUnit = function(g) return g == BG end
  SENT = {}   -- (a Real boss is reported right at the kill, corpse or not)
  EVENTS.ENCOUNTER_START(235, "Bael'Gar")
  EVENTS.ENCOUNTER_END(235, "Bael'Gar", 1, 5, 1)
  B.OnGuids("Main-Realm", nil, "Bael'Gar:" .. BG)
  RunTimers()
  local got = false for _, x in ipairs(SENT) do if x == "QBLK:Bael'Gar:1:R" then got = true end end
  assert(got, "Real expected: " .. table.concat(SENT, " / ") .. " enc=" .. tostring(B.mine["Bael'Gar"] and B.mine["Bael'Gar"].enc))
  EVENTS.CURRENCY_DISPLAY_UPDATE(3469, 11, 1)   -- (as MMT hands it over: no event name)
  RunTimers()
  assert(m.BossLootDailyDone(235), "daily not marked")
  assert(SENT[#SENT] == "QBLK:Bael'Gar:1:D", "after the Real: " .. tostring(SENT[#SENT]))
  -- the leader hears "D" and says so
  m.M.db.blShow = "ALL"
  B.OnReport("Bob-Realm", nil, "Bael'Gar:1:D")
  PRINTS = {}
  m.BossLootRemind("Bael'Gar")
  local had = false
  for _, p in ipairs(PRINTS) do if p:find("already looted by", 1, true) and p:find("Bob", 1, true) then had = true end end
  assert(had, "no already-looted line: " .. table.concat(PRINTS, " / "))
  m.M.db.blDaily = nil
  m.M.db.bossLoot = false
  m.M.db.blShow = "LEADER"
  IsInInstance = inst
  RunTimers()
  -- a Real boss whose corpse nobody learned (fast loot emptied the window): counted anyway
  m.M.db.bossLoot = true
  m.M.db.blDaily = nil
  IsInInstance = function() return true, "party" end
  CanLootUnit = function() return false end
  B.mine["Lord Incendius"] = nil
  SENT = {}
  EVENTS.ENCOUNTER_END(232, "Lord Incendius", 1, 5, 1)     -- (no start seen: a reload during the fight)
  RunTimers()
  local owe = false
  for _, x in ipairs(SENT) do if x == "QBLK:Lord Incendius:1:R" then owe = true end end
  assert(owe, "Real owed without a corpse: " .. table.concat(SENT, " / "))
  EVENTS.CURRENCY_DISPLAY_UPDATE(3469, 12, 1)   -- (as MMT hands it over: no event name)
  RunTimers()
  m.BossLootCheck()
  assert(SENT[#SENT] == "QBLK:Lord Incendius:0:D", "Real looted: " .. tostring(SENT[#SENT]))
  assert(m.M.db.blTrace and #m.M.db.blTrace > 0, "no trace")
  m.M.db.blDaily = nil
  B.mine["Lord Incendius"] = nil
  m.M.db.bossLoot = false
  IsInInstance = inst
  -- a Real Nova Instance Tracker saw me loot today counts as done; under level 45 no Real is owed
  m.M.db.bossLoot = true
  m.M.db.blDaily = nil
  IsInInstance = function() return true, "party" end
  CanLootUnit = function() return false end
  NIT = { UnitName = function() return "Me" end, data = { myChars = { Me = { bossKills = {
    [236] = { looted = { [3469] = true }, resetTime = GetServerTime() + 3600 } } } } } }
  assert(m.BossLootDailyDone(236), "NIT's Real not seen")
  B.mine["General Angerforge"] = nil
  SENT = {}
  EVENTS.ENCOUNTER_END(236, "General Angerforge", 1, 5, 1)
  RunTimers()
  assert(SENT[#SENT] == "QBLK:General Angerforge:0:D", "NIT done: " .. table.concat(SENT, " / "))
  B.mine["General Angerforge"] = nil
  NIT = nil
  local lvl = UnitLevel
  UnitLevel = function() return 40 end
  B.mine["Lord Incendius"] = nil
  SENT = {}
  EVENTS.ENCOUNTER_END(232, "Lord Incendius", 1, 5, 1)
  RunTimers()
  for _, x in ipairs(SENT) do assert(not x:find("^QBLK"), "level 40 owes a Real: " .. x) end
  UnitLevel = lvl
  B.mine["Lord Incendius"] = nil
  m.M.db.bossLoot = false
  IsInInstance = inst
  -- looted stays looted: items left on the corpse turn free for all later
  m.M.db.bossLoot = true
  IsInInstance = function() return true, "party" end
  local GC = "Creature-0-1-2-3-8983-0009"
  local can = true
  CanLootUnit = function(g) return g == GC and can end
  B.mine["Golem Lord Argelmach"] = nil
  B.OnGuids("Main-Realm", nil, "Golem Lord Argelmach:" .. GC)
  RunTimers()
  can = false
  SENT = {}
  m.BossLootCheck()
  assert(SENT[#SENT] and SENT[#SENT]:find("^QBLK:Golem Lord Argelmach:0"), "looted: " .. table.concat(SENT, " / "))
  can = true
  SENT = {}
  m.BossLootCheck()
  for _, x in ipairs(SENT) do assert(not x:find(":1"), "free for all counted as not looted: " .. x) end
  B.mine["Golem Lord Argelmach"] = nil
  m.M.db.bossLoot = false
  IsInInstance = inst
  -- group loot: the corpse still has loot, but not for me (CanLootUnit's second answer)
  m.M.db.bossLoot = true
  IsInInstance = function() return true, "party" end
  local GA = "Creature-0-1-2-3-9033-0010"
  CanLootUnit = function(g) if g == GA then return true, false end end
  B.mine["General Angerforge"] = nil
  B.OnGuids("Main-Realm", nil, "General Angerforge:" .. GA)
  RunTimers()
  SENT = {}
  m.BossLootCheck()
  for _, x in ipairs(SENT) do assert(not x:find(":1"), "loot not mine counted: " .. x) end
  -- its loot window opened and closed: looted, whatever the game says afterwards
  B.mine["General Angerforge"] = nil
  CanLootUnit = function(g) if g == GA then return true, true end end
  B.OnGuids("Main-Realm", nil, "General Angerforge:" .. GA)
  RunTimers()
  local nl0, src0, link0 = GetNumLootItems, GetLootSourceInfo, GetLootSlotLink
  GetNumLootItems = function() return 1 end
  GetLootSourceInfo = function() return GA, 1 end
  GetLootSlotLink = function() return "|cffffffff|Hitem:2589::::::::|h[Linen Cloth]|h|r" end
  EVENTS.LOOT_OPENED()
  GetNumLootItems = function() return 0 end
  EVENTS.LOOT_SLOT_CLEARED(1)
  SENT = {}
  EVENTS.LOOT_CLOSED()
  RunTimers()
  assert(SENT[#SENT] and SENT[#SENT]:find("^QBLK:General Angerforge:0"), "window closed: " .. table.concat(SENT, " / "))
  GetNumLootItems, GetLootSourceInfo, GetLootSlotLink = nl0, src0, link0
  B.mine["General Angerforge"] = nil
  m.M.db.bossLoot = false
  IsInInstance = inst
  -- the loot window: a row per team member, loot left first; it closes once all have looted
  m.M.db.bossLoot = true
  local show = m.M.db.blShow
  m.M.db.blShow = "ALL"
  local LW = m.BossLootWindow
  B.OnReport("Alt-Realm", nil, "Onyxia:1:RQ")
  B.OnReport("Main-Realm", nil, "Onyxia:0")
  assert(LW.Shown() == "Onyxia", "window not shown: " .. tostring(LW.Shown()))
  local es = LW.Entries(B.kills["Onyxia"], nil)
  assert(#es == 2 and es[1].key == "Alt-Realm" and es[1].left and es[1].real and es[1].quest, "entries")
  assert(es[2].key == "Main-Realm" and not es[2].left, "looted entry")
  B.OnReport("Alt-Realm", nil, "Onyxia:0")
  assert(B.kills["Onyxia"].done, "not done")
  LW.Hide()
  -- a kill mid-fight: the window waits for the end of the fight
  local icl = InCombatLockdown
  InCombatLockdown = function() return true end
  B.OnReport("Alt-Realm", nil, "Ragnaros:1:R")
  assert(LW.Shown() == nil, "window shown in combat")
  InCombatLockdown = function() return false end
  EVENTS.PLAYER_REGEN_ENABLED()
  assert(LW.Shown() == "Ragnaros", "window not shown after combat")
  B.OnReport("Alt-Realm", nil, "Ragnaros:0")
  InCombatLockdown = icl
  LW.Hide()
  LW.Sample()
  assert(LW.Shown() == "Sample boss", "sample")
  LW.Hide()
  m.M.db.blShow = show
  m.M.db.bossLoot = false
  -- MMT Loot Distribution 1.8+ has the reminder itself: this part steps aside
  m.M.db.bossLoot = true
  C_AddOns.GetAddOnMetadata = function(n, f) return n == "MMT_LootDistribution" and f == "Version" and LD_VERSION or nil end
  LOADED.MMT_LootDistribution, LD_VERSION = true, "1.7.5"
  assert(m.Active(m.BossLootF), "1.7.5 has no reminder: ours stays on")
  LD_VERSION = "1.8.0"
  assert(not m.Active(m.BossLootF), "1.8.0 has it: ours steps aside")
  LOADED.MMT_LootDistribution, C_AddOns.GetAddOnMetadata = nil, nil
  assert(m.Active(m.BossLootF), "without the module ours is on")
  m.M.db.bossLoot = false
  return "boss loot: corpse shared with the team"
end""")

# quest items on ordinary mobs: the looter shares the corpse, who needs its quest item checks it
run(A, amod, r"""function(m)
  local Q = m.QuestLoot
  local save = { QuestieLoader = QuestieLoader, C_QuestLog = C_QuestLog, CanLootUnit = CanLootUnit,
    GetNumLootItems = GetNumLootItems, GetLootSourceInfo = GetLootSourceInfo, GetLootSlotLink = GetLootSlotLink }
  m.M.db.bossLoot = true
  m.M.db.blMobs = true
  m.M.db.blShow = "ALL"
  MMT.PlayerFull = MMT.PlayerFull or function() return ME end
  local after, timers = C_Timer.After, {}
  C_Timer.After = function(_, fn) timers[#timers + 1] = fn end
  local function RunTimers() local n = 0 while #timers > 0 and n < 50 do n = n + 1 table.remove(timers, 1)() end end
  local DBQ = {
    QueryQuestSingle = function(id, key) if id == 100 and key == "objectives" then return { nil, nil, { { 5000, "Red Bandana" } } } end end,
    QueryItemSingle = function(id, key)
      if id == 5000 and key == "name" then return "Red Bandana" end
      if id == 5000 and key == "npcDrops" then return { 116, 474 } end
    end,
    QueryNPCSingle = function(id, key) if id == 116 and key == "name" then return "Defias Bandit" end end,
  }
  QuestieLoader = { ImportModule = function(_, name) if name == "QuestieDB" then return DBQ end end }
  local fulfilled = false
  C_QuestLog = { GetNumQuestLogEntries = function() return 1 end,
    GetInfo = function() return { questID = 100, isHeader = false, isComplete = false } end,
    GetQuestObjectives = function() return { { text = "Red Bandana: 2/10", finished = fulfilled } } end }
  m.QuestLootDirty()
  assert(m.QuestLootNeed()[116] == "Red Bandana", "need list")
  local G = "Creature-0-1-2-3-116-0005"
  local LOOT = true
  CanLootUnit = function(g) return g == G and LOOT end
  SENT, PRINTS = {}, {}
  Q.OnCorpse("Main-Realm", nil, G .. ":")
  RunTimers()
  assert(SENT[1] == "QQLK:" .. G .. ":1:Red Bandana:Defias Bandit", "report: " .. tostring(SENT[1]))
  local said = false
  for _, p in ipairs(PRINTS) do if p:find("Quest loot on Defias Bandit", 1, true) and p:find("Red Bandana", 1, true) then said = true end end
  assert(said, "no reminder: " .. table.concat(PRINTS, " / "))
  -- looted: 0, the corpse is done
  LOOT = false
  m.QuestLootCheck()
  assert(SENT[#SENT] == "QQLK:" .. G .. ":0:Red Bandana:Defias Bandit", "looted: " .. tostring(SENT[#SENT]))
  assert(not Q.corpses[G] and not Q.watch[G], "corpse kept")
  -- a mob I need nothing from, and a finished objective: nothing
  SENT = {}
  Q.OnCorpse("Main-Realm", nil, "Creature-0-1-2-3-999-0001:")
  fulfilled = true
  m.QuestLootDirty()
  Q.OnCorpse("Main-Realm", nil, "Creature-0-1-2-3-474-0009:")
  RunTimers()
  assert(#SENT == 0, "sent for nothing: " .. tostring(SENT[1]))
  -- the looter shares the corpse after the loot window closes
  local L = "Creature-0-1-2-3-116-0077"
  GetNumLootItems = function() return 1 end
  GetLootSlotLink = function() return "|cffffffff|Hitem:1:::|h[Linen Cloth]|h|r" end
  GetLootSourceInfo = function() return L, 1 end
  SENT = {}
  EVENTS.LOOT_OPENED()
  EVENTS.LOOT_CLOSED()
  RunTimers()
  local shared = false
  for _, x in ipairs(SENT) do if x == "QQLG:" .. L .. "::" then shared = true end end
  assert(shared, "corpse not shared: " .. table.concat(SENT, " / "))
  for k, v in pairs(save) do _G[k] = v end
  C_Timer.After = after
  m.M.db.bossLoot = false
  m.M.db.blShow = "LEADER"
  -- without Questie: the looter's quest items, then the learned list
  m.M.db.bossLoot = true
  QuestieLoader = nil
  m.M.db.qlLearn = nil
  fulfilled = false
  m.QuestLootDirty()
  assert(m.QuestLootWanted()["red bandana"] == "Red Bandana", "wanted from the quest log")
  local G2 = "Creature-0-1-2-3-6000-0001"
  LOOT = true
  CanLootUnit = function(g) return LOOT end
  SENT = {}
  Q.OnCorpse("Main-Realm", nil, G2 .. ":Riverpaw Gnoll:5000=Red Bandana")
  RunTimers()
  assert(SENT[1] == "QQLK:" .. G2 .. ":1:Red Bandana:Riverpaw Gnoll", "looter's item: " .. tostring(SENT[1]) .. " watch=" .. tostring(Q.watch[G2]) .. " learned=" .. tostring(m.M.db.qlLearn and m.M.db.qlLearn[6000] and m.M.db.qlLearn[6000][5000]) .. " canloot=" .. tostring(CanLootUnit(G2)))
  assert(m.M.db.qlLearn[6000][5000] == "Red Bandana", "not learned")
  LOOT = false
  m.QuestLootCheck()
  -- the next one of that creature: the looter isn't on the quest (no items sent), the learned list knows
  local G3 = "Creature-0-1-2-3-6000-0002"
  LOOT = true
  SENT = {}
  Q.OnCorpse("Main-Realm", nil, G3 .. ":Riverpaw Gnoll:")
  RunTimers()
  assert(SENT[1] == "QQLK:" .. G3 .. ":1:Red Bandana:Riverpaw Gnoll", "learned: " .. tostring(SENT[1]))
  LOOT = false
  m.QuestLootCheck()
  m.M.db.qlLearn = nil
  m.M.db.bossLoot = false
  return "quest loot: corpse shared, needed item named, looted"
end""")
