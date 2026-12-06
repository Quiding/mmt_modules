-- MMT module: Quality of life.
-- Home for small team conveniences. Each feature is one file that calls
-- mod.Feature{...}: it gets its own on/off checkbox and options on the
-- settings page, its own message tags and lines in the debug report.
--
--   Ask.lua        "ask before applying": one dialog per sender and feature
--   Dejunk.lua     Dejunk's junk / not-junk lists, the same on the team
--   Baganator.lua  Baganator's items put into categories, the same on the team
--   LootSkip.lua   Dejunk / Baganator junk on Loot Distribution's "Never Loot" tab
--   MailList.lua   role items beside the bags (what a role gets by trade, mail and loot)
--   AuctionatorShare.lua  Auctionator prices to the team after a full scan
--   Bulk.lua       sending big import strings (chunks, ask, one import at a time)
--   ForeverAuras.lua  send ForeverAuras auras to the team (AurasWindow.lua: the window)
--   Ellesmere.lua  send EllesmereUI profiles to the team (EllesmereWindow.lua: the window)
--   SmartBuffAlerts.lua  SmartBuff's missing-buff alerts called out to the team
--   RestedXP.lua   RestedXP Guides waits for the party before its next step
--   Settings.lua   settings page and debug report

local _, mod = ...
local MMT = MMT

mod.VERSION = "1.9.11"

local M = MMT.NewModule({
    name = "QoL",
    title = "Quality of life",
    description = "Small team conveniences: Dejunk's junk lists and Baganator's category items stay the same on every character; send ForeverAuras auras and EllesmereUI profiles to the team; SmartBuff's alerts called out to the team; RestedXP Guides waits for the party before its next step and shows the team's objective counts.",
    sync = true,
    defaults = {
        -- every feature (the keys named like the feature: dejunk, baganator, ...) starts off;
        -- its own options below keep their defaults for when it's switched on
        -- Dejunk
        dejunk = false,             -- sync the lists
        djAdd = true,              -- send / take items added to a list
        djRemove = true,           -- send / take items removed from a list
        djProfile = true,          -- the profile lists too (else only the global ones)
        djLive = true,             -- take changes through Dejunk's key binding buttons (else: after a /reload)
        djAsk = false,             -- ask before applying what the team sends
        djChat = true,             -- a chat line for each change taken
        -- Baganator
        baganator = false,
        bgAdd = true,
        bgRemove = true,
        bgScope = "ALL",           -- ALL categories | JUNK (only Baganator's Junk category)
        bgLayout = true,           -- the order of the categories and their sections, both ways
        bgAsk = false,
        bgChat = true,
        junkLink = true,           -- Baganator's Junk <-> Dejunk's global junk list (on this character)
        -- Loot Distribution's "Never Loot" tab (LootSkip.lua): left on the corpse as master looter
        lsDejunk = false,          -- items on Dejunk's junk lists
        lsBaganator = false,       -- Baganator junk
        lsPrice = false,           -- items worth too little at the auction house (LootPrice.lua)
        lpMin = 5000,              -- ... below this (copper, one item)
        lpQuality = 1,             -- ... only up to this quality (0 Poor, 1 Common, 2 Uncommon, 3 Rare)
        lpAuctionator = true,      -- Auctionator's price
        lpFojji = true,            -- FojjiCore Professions' last scan
        lpOrder = "AUCTIONATOR",   -- both have one: AUCTIONATOR | FOJJI first | NEWEST
        lpAge = 0,                 -- a price older than this many days doesn't count (0 = any age)
        lpFallback = "LOOT",       -- no auction price: LOOT | VENDOR (vendor price below the amount: left) | LEAVE
        lpRoles = true,            -- items a role of the team wants are always looted
        lpStack = false,           -- stackable items: a full stack's worth against the amount
        -- Role items beside the bags (MailList.lua; keys still say "ml": it began as the mail list)
        mlist = false,
        mlDock = true,             -- show it with the bags
        mlOpen = false,            -- the panel open (else only its button); kept for the next time the bags open
        mlSync = true,             -- send what is added / taken off to the team, take theirs
        mlChat = true,             -- a chat line for the team's changes
        -- Auctionator prices (AuctionatorShare.lua)
        ahshare = false,
        ahAuto = true,             -- send today's prices after a full scan
        ahTake = true,             -- take the team's prices (unless our own scan is newer)
        ahChat = true,             -- chat lines for what is sent / taken
        ahFojji = true,            -- and put what is taken into FojjiCore's price list too
        rvOn = false,              -- valuable loot onto a role (RoleLoot.lua)
        rvRole = "",               -- ... that role (e.g. "Bank"; "" = none chosen yet)
        rvQuality = "GREEN",       -- GREEN | GREEN_BLUE
        rvPct = 300,               -- auction price at least this % of the vendor price
        rvMin = 0,                 -- ... and at least this much (copper; 0 = no minimum)
        rvBag = true,              -- Baganator category "MMT Role Items" <-> the role's items
        rvChat = true,
        nrules = false,            -- items by name onto a role (ItemNames.lua)
        nr1Text = "Scroll:", nr1Role = "Mage scrolls",   -- rule 1: the mage scrolls ("Scroll: CWAL", ...)
        nr2Text = "", nr2Role = "", nr3Text = "", nr3Role = "",
        nr4Text = "", nr4Role = "", nr5Text = "", nr5Role = "",
        nr6Text = "", nr6Role = "",
        nrDejunk = true,           -- ... and off Dejunk's junk list
        nrChat = true,
        -- FojjiCore's auction scan (FojjiShare.lua)
        fjshare = false,
        fjAuto = true,             -- send the scan's prices when it is done
        fjTake = true,             -- take the team's (where ours are older)
        fjAuctionator = true,      -- and put what is taken into Auctionator too
        fjChat = true,
        mlRole = nil,              -- the role shown (nil / gone: the first)
        -- ForeverAuras
        auras = false,              -- send / take auras
        waAsk = true,              -- a dialog before ForeverAuras' import window
        waFrom = "TEAM",           -- who may send: TEAM | LEADER (the FTL leader)
        waDock = true,             -- "Send to team" button above ForeverAuras' options
        -- EllesmereUI
        eui = false,                -- send / take profiles
        euAsk = true,              -- a dialog before EllesmereUI's import page (a full account: always)
        euFrom = "TEAM",           -- who may send: TEAM | LEADER (the FTL leader)
        euDock = true,             -- "Send to team" button above EllesmereUI's options
        euBars = true,             -- progress bars while sending / receiving (Transfers.lua)
        -- every module's settings to the team (ModuleSync.lua)
        msync = false,
        msAsk = true,              -- a dialog before applying
        msFrom = "TEAM",           -- who may send: TEAM | LEADER (the FTL leader)
        msBars = true,             -- progress bars while sending / receiving
        -- SmartBuff alerts
        smartbuff = false,
        sbSend = true,             -- send what SmartBuff reports here
        ppSend = true,             -- a paladin: send the blessings PallyPower says are missing
        sbExpire = true,           -- "runs out" / low charges too (else only missing buffs)
        sbRepeat = 60,             -- the same alert again after (s)
        sbAfterCombat = true,      -- and again after each fight
        sbShow = "LEADER",         -- show the team's alerts: LEADER (FTL leader) | ALL | OFF
        sbRaid = true,             -- raid warning text
        sbSound = true,            -- raid warning sound
        -- RestedXP Guides
        rxp = false,               -- RestedXP Guides with the party (the two below)
        rxWait = true,             -- hold a finished step until the group's team members on the same guide are done
        rxCount = "TOTAL",         -- objective lines (Quest Tracker data): TOTAL team sum in place of mine | LOWEST | EACH | OFF
        rxChat = true,             -- chat line: who we wait for, and when everyone is done
        rxTimeout = 0,             -- go on anyway after (minutes, 0 = never)
        rxLayoutAll = false,       -- "Send my RestedXP layout": all other RestedXP options too
        rxLayoutFrom = "TEAM",     -- who may send me a RestedXP layout: TEAM | LEADER
        rxPartyStrip = true,       -- RestedXP's Active Party Steps as a name strip on the guide window (RestedXPParty.lua)
        -- boss loot reminder (BossLoot.lua)
        bossLoot = false,
        blMobs = true,             -- also quest items on ordinary mobs (QuestLoot.lua)
        blFirst = 15,              -- first reminder this many seconds after the kill
        blRepeat = 30,             -- then again every ... s (0 = once)
        blShow = "LEADER",         -- show the reminders: LEADER (FTL leader) | ALL | OFF
        blWindow = true,           -- the loot window (BossLootWindow.lua)
        blRaid = true,             -- raid warning text
        blSound = true,            -- raid warning sound
        -- profile with other names (NameSwap.lua)
        nx = false,                 -- the window (/mmtqol names)
        nxSwitch = true,           -- "Make a profile" switches this character to it
        nxSkip = {},               -- parts left out: core | roleitems | m:<module name> = true
        nxKeepMine = true,         -- "Make a profile": left-out parts from the current profile
    },
})
mod.M = M

-- features in the order they were registered:
-- { key, title, addon, slash, tags = { TAG = fn(key, sender, body) }, commands = { word = fn() -> ok, err }, Page, Report }
mod.features = {}
local byTag = {}

function mod.Feature(f)
    mod.features[#mod.features + 1] = f
    for tag, fn in pairs(f.tags or {}) do byTag[tag] = { f = f, fn = fn } end
    return f
end

-- the feature's icon: its addon's own logo (the addon's TOC IconTexture) when it has one
function mod.FeatureIcon(f)
    if f.addon then
        local Get = C_AddOns and C_AddOns.GetAddOnMetadata or GetAddOnMetadata
        local ok, v = pcall(Get, f.addon, "IconTexture")
        if ok and type(v) == "string" and v ~= "" then return v end
    end
    return f.iconPath or f.icon
end

-- the ruleset of a realm: on Forever many realms share one ruleset and its auction house
-- ("CAMWOW EU4 Realm 1 PvE" and "CAMWOW EU5 Realm 3 PvE" are both "PvE"); a name
-- not built like that is its own
function mod.Ruleset(realm)
    realm = tostring(realm or "")
    local r = realm:match("[Rr]ealm%s*%d+%s+(.-)%s*$")
    return (r and r ~= "") and r:lower() or realm:lower()
end

-- Is the addon loaded? false + why not (no addon: a local feature, always "loaded")
function mod.AddonState(name)
    if name == nil then return true end
    local IsLoaded = C_AddOns and C_AddOns.IsAddOnLoaded or IsAddOnLoaded
    local ok, loaded = pcall(IsLoaded, name)
    if ok and loaded then return true end
    local GetInfo = C_AddOns and C_AddOns.GetAddOnInfo or GetAddOnInfo
    local ok2, _, _, _, _, reason = pcall(GetInfo, name)
    if ok2 and reason == "MISSING" then return false, name .. " is not installed." end
    if ok2 and reason == "DISABLED" then return false, name .. " is installed but switched off in the AddOns list." end
    return false, name .. " is not loaded on this character."
end

-- a feature works when the module and its checkbox are on and its addon is loaded
-- (f.sendOnly: the addon is only needed to SEND - SmartBuff alerts - so a character without it still receives)
function mod.Active(f)
    if f.yield and f.yield() then return false end     -- (another addon does it now)
    if f.sendOnly then return M.enabled and M.db[f.key] and true or false end
    return M.enabled and M.db[f.key] and (mod.AddonState(f.addon)) and true or false
end

-- "[Linen Cloth]" if the game knows the item yet, else "item 2589"
function mod.ItemText(id)
    id = tonumber(id)
    if not id then return "?" end
    local GetInfo = C_Item and C_Item.GetItemInfo or GetItemInfo
    local ok, name, link = pcall(GetInfo, id)
    if ok and type(link) == "string" and not MMT.IsSecret(link) then return link end
    if ok and type(name) == "string" and not MMT.IsSecret(name) then return name end
    return "item " .. id
end

-- "1, 2, 3 and 4 more"
function mod.Summary(lines, max)
    max = max or 4
    local t = {}
    for i = 1, math.min(#lines, max) do t[i] = lines[i] end
    local s = table.concat(t, "\n")
    if #lines > max then s = s .. ("\n... and %d more"):format(#lines - max) end
    return s
end

M:Listen("TEAM_MESSAGE", function(key, sender, text)
    if type(text) ~= "string" then return end
    local tag, body = text:match("^(Q[A-Z]+):(.*)$")
    local h = tag and byTag[tag]
    if not h or not mod.Active(h.f) then return end
    local ok, err = pcall(h.fn, key, sender, body)
    if not ok then M:Debug("%s from %s failed: %s", tag, tostring(key), tostring(err)) end
end)

-- each feature on its own: one that fails doesn't keep the ones after it from starting
M.OnEnable = function()
    for _, f in ipairs(mod.features) do
        if f.OnEnable then
            local ok, err = pcall(f.OnEnable)
            if not ok then f.startError = tostring(err); M:Debug("%s start failed: %s", f.key, tostring(err)) end
        end
    end
end
M.OnDisable = function()
    for _, f in ipairs(mod.features) do
        if f.OnDisable then
            local ok, err = pcall(f.OnDisable)
            if not ok then M:Debug("%s stop failed: %s", f.key, tostring(err)) end
        end
    end
end
M.OnProfileChanged = M.OnEnable
M.OnSyncReceived = M.OnEnable

SLASH_MMTQOL1 = "/mmtqol"
SlashCmdList.MMTQOL = function(msg)
    msg = (msg or ""):lower()
    if not M.enabled then MMT.Print("Quality of life is switched off (/mmt modules).") return end
    local which, cmd = msg:match("^(%a+)%s*(%a*)$")
    for _, f in ipairs(mod.features) do
        local fn = (which == f.slash or (f.slashAlias and which == f.slashAlias)) and f.commands and f.commands[cmd]
        if fn then
            local ok, err = fn()
            -- a command that opens something returns nothing
            if ok ~= nil or err ~= nil then MMT.Print("%s: %s", f.title, ok and "sent to the team." or tostring(err)) end
            return
        end
    end
    MMT.Print("Quality of life: /mmtqol dejunk send | reload, /mmtqol baganator send, /mmtqol auras, /mmtqol eui, /mmtqol smartbuff combat, /mmtqol rxp go, /mmtqol roles | send, /mmtqol ah send | status, /mmtqol fojji send | status, /mmtqol names. Settings: /mmt > Quality of life.")
    MMT.ToggleConfig("QoL")
end
