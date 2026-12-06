-- MMT Pawn Compare: the team in the normal item tooltip.
--
-- When you hover an item (GameTooltip), or click an item link (ItemRefTooltip, the
-- window with the close button), the tooltip gets a list of team members (with
-- stored Pawn scales) and what the item would gain them over what they have
-- equipped. Setting M.db.teamTooltip:
--   REPLACE  Pawn's own value lines are left out of GameTooltip and the team
--            list takes their place (your own character is in the list too)
--   ADD      the team list is added below Pawn's lines
--   OFF      nothing
--
-- Equipped items: your own from the game, the others from Item Compare's
-- stored equipment (see Score.lua). Rings and trinkets compare against the
-- weaker of the two, one-hand weapons against the main hand (or the off hand
-- if a weapon is there), two-handers against main + off hand together.

local _, mod = ...
local MMT = MMT
local M = mod.M

local SLOTS = mod.SLOTS

local function EquipLoc(link)
    local fn = (C_Item and C_Item.GetItemInfoInstant) or GetItemInfoInstant
    return link and fn and select(4, fn(link)) or nil
end

-- only for items the team list covers, so Pawn still shows everything else
local function ReplaceOn(tip)
    if not (M.enabled and M.db.teamTooltip == "REPLACE") then return false end
    local ok, _, link = pcall(tip.GetItem, tip)
    local loc = ok and type(link) == "string" and EquipLoc(link)
    return loc and SLOTS[loc] and mod.ScalesOf(MMT.PlayerFull() or "") and true or false
end

local Gain = mod.Gain

---------------------------------------------------------------------------
-- Tooltip lines
---------------------------------------------------------------------------
local function ClassName(key)
    local m = MMT.db and MMT.db.team and MMT.db.team[key]
    local c = m and m.class and RAID_CLASS_COLORS and RAID_CLASS_COLORS[m.class]
    local name = MMT.FirstName(key)
    if c then name = ("|cff%02x%02x%02x%s|r"):format(math.floor(c.r * 255), math.floor(c.g * 255), math.floor(c.b * 255), name) end
    return name
end

local function AddTeam(tip, link)
    local loc = EquipLoc(link)
    if not (loc and SLOTS[loc]) then return end
    local newStats, exact = mod.ItemStats(link)
    if not newStats then return end
    local cfg = M.db

    local rows = {}
    for _, key in ipairs(MMT.SortedMembers()) do
        local rec = mod.ScalesOf(key)
        if rec and #rec.scales > 0 and mod.HasEquipment(key) and not (cfg.hideUnusable and not mod.CanUse(key, link))
            and not (cfg.hideOffline and not MMT.IsSelf(key) and not MMT.IsOnline(key))
            and not mod.WouldntWear(key, link) then
            -- one comparison (what is worn / the chosen set), or one per set with "Every set"
            local comps = mod.Comparisons and mod.Comparisons(key, rec) or { { scales = rec.scales } }
            for _, c in ipairs(comps) do
            local scales, tied, set = c.scales, c.tied, c.set
            for i, scale in ipairs(scales) do
                if i > 1 and not cfg.allScales then break end
                if mod.WouldntWear(key, link, scale) then
                    -- this spec wouldn't use it (a shield for Enhancement): no row
                else
                local left = ClassName(key)
                if (cfg.allScales and #rec.scales > 1) or tied then left = left .. " |cff888888" .. scale.name .. "|r" end
                if set then left = left .. " |cff888888vs " .. set.name .. "|r" end
                local gain, old, empty, hands = Gain(key, loc, newStats, scale, set)
                local right, r, g, b
                if gain == "unusable" then
                    right, r, g, b = "can't use", 0.5, 0.5, 0.5
                elseif gain == "loading" then
                    right, r, g, b = "...", 0.5, 0.5, 0.5
                else
                    right = ("%s%.1f"):format(gain >= 0 and "+" or "", gain)
                    if hands then
                        -- a weapon in each hand: the gain over the main hand and over the off hand
                        right = ("MH %+.1f / OH %+.1f"):format(hands.mh, hands.oh)
                    elseif empty then right = right .. " (empty slot)"
                    elseif old == 0 then right = right .. " (no value now)"
                    elseif cfg.showPercent then right = right .. (" (%+d%%)"):format(math.floor(gain / old * 100 + 0.5)) end
                    if gain > 0.05 then r, g, b = 0.3, 1, 0.3
                    elseif gain < -0.05 then r, g, b = 1, 0.35, 0.35
                    else r, g, b = 0.8, 0.8, 0.8 end
                end
                rows[#rows + 1] = { left, right, r, g, b }
                end
            end
            end
        end
    end
    if #rows == 0 then return end

    tip:AddLine(" ")
    tip:AddLine("Team upgrades (Pawn)" .. (exact and "" or " - approx., no Pawn here"), 0.6, 0.6, 0.6)
    for _, row in ipairs(rows) do
        tip:AddDoubleLine("  " .. row[1], row[2], 1, 1, 1, row[3], row[4], row[5])
    end
    tip:Show()
end

---------------------------------------------------------------------------
-- Hooks (installed after Pawn's, so our lines come after Pawn's)
---------------------------------------------------------------------------
local doneLink = {}   -- [tooltip] = the link whose lines were added to its current content

local function OnItemSet(tip)
    if not M.enabled or M.db.teamTooltip == "OFF" then return end
    local ok, _, link = pcall(tip.GetItem, tip)
    if not ok or type(link) ~= "string" or (MMT.IsSecret and MMT.IsSecret(link)) then return end
    if doneLink[tip] == link then return end
    doneLink[tip] = link
    local ok2, err = pcall(AddTeam, tip, link)
    if not ok2 then M:Debug("item tooltip error: %s", tostring(err)) end
end

local METHODS = { "SetBagItem", "SetHyperlink", "SetInventoryItem", "SetLootItem", "SetLootRollItem",
    "SetMerchantItem", "SetBuybackItem", "SetQuestItem", "SetQuestLogItem", "SetInboxItem",
    "SetSendMailItem", "SetTradePlayerItem", "SetTradeTargetItem", "SetAuctionItem", "SetItemByID",
    "SetGuildBankItem" }

-- the tooltips that get the team list: hovered items, and clicked item links
local function Tips() return { GameTooltip, ItemRefTooltip } end
mod.TeamTips = Tips
mod.OnItemSet = OnItemSet   -- (tests)

local installed = false
local function Install()
    if installed or not GameTooltip then return end
    installed = true
    for _, tip in ipairs(Tips()) do
        for _, method in ipairs(METHODS) do
            if tip[method] then hooksecurefunc(tip, method, OnItemSet) end
        end
        pcall(tip.HookScript, tip, "OnTooltipCleared", function(t) doneLink[t] = nil end)
        tip:HookScript("OnHide", function(t) doneLink[t] = nil end)
    end

    -- REPLACE: leave Pawn's value lines out of these two (Pawn's other tooltips are untouched)
    if type(PawnAddValuesToTooltip) == "function" then
        local original = PawnAddValuesToTooltip
        PawnAddValuesToTooltip = function(tooltip, ...)
            if (tooltip == GameTooltip or (ItemRefTooltip and tooltip == ItemRefTooltip)) and ReplaceOn(tooltip) then return end
            return original(tooltip, ...)
        end
    end
    M:Debug("item tooltip hooks installed")
end

-- Pawn installs its hooks at PLAYER_LOGIN; we registered later, so we run after it
if IsLoggedIn and IsLoggedIn() then
    Install()
else
    local f = CreateFrame("Frame")
    f:RegisterEvent("PLAYER_LOGIN")
    f:SetScript("OnEvent", function(self) self:UnregisterAllEvents() Install() end)
end
