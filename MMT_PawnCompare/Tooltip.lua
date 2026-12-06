-- MMT Pawn Compare: Pawn lines in Item Compare's tooltips.
--
-- Item Compare shows one tooltip per team member (frames MMTCompareTip1..n)
-- with the item that member has equipped, and a header with the member's
-- name. We don't touch Item Compare's code: we hook those frames when they
-- are created and add the hovered item's Pawn score for that member's scales
-- (against the equipped item) when Item Compare writes the member's name into
-- the header. That is the one moment per tooltip when its content is complete
-- and the name is right. Show / OnShow don't work: the game shows the tooltip
-- (several times) while the item is loaded, before the name is there.
-- A flag per tooltip, cleared when Item Compare starts a new one (SetOwner),
-- makes sure the lines are added only once.

local _, mod = ...
local MMT = MMT
local M = mod.M

local PREFIX = "MMTCompareTip"
local OFFHAND_ONLY = { INVTYPE_WEAPONOFFHAND = true, INVTYPE_SHIELD = true, INVTYPE_HOLDABLE = true }

local function HoveredLink()
    if not (GameTooltip and GameTooltip:IsShown()) then return nil end
    local link
    if TooltipUtil and TooltipUtil.GetDisplayedItem then
        local ok, _, l = pcall(TooltipUtil.GetDisplayedItem, GameTooltip)
        if ok then link = l end
    end
    if not link and GameTooltip.GetItem then
        local ok, _, l = pcall(GameTooltip.GetItem, GameTooltip)
        if ok then link = l end
    end
    if type(link) ~= "string" or (MMT.IsSecret and MMT.IsSecret(link)) then return nil end
    return link
end

local function EquipLoc(link)
    local fn = (C_Item and C_Item.GetItemInfoInstant) or GetItemInfoInstant
    return fn and select(4, fn(link)) or nil
end

-- header text is "<name>" or "<name>  <slot · age>", the name maybe class coloured
local function MemberOf(tip)
    local text = tip.header and tip.header.text and tip.header.text:GetText()
    if not text then return nil end
    text = text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")
    local name = text:match("^(.-)  ") or text
    for _, key in ipairs(MMT.SortedMembers()) do
        if MMT.FirstName(key) == name then return key end
    end
end

local function Fmt(v)
    return ("%.1f"):format(v)
end

-- the lines for one comparison: the HOVERED item with each scale against old (+ off hand)
local function AddScaleLines(tip, key, hovered, newStats, oldStats, offStats, scales)
    local hasOld = oldStats or offStats
    local cfg = M.db
    for i, scale in ipairs(scales) do
        if i > 1 and not cfg.allScales then break end
        local new, unusable = mod.Value(newStats, scale)
        local label = "  " .. scale.name .. ": "
        local wont = mod.WouldntWear and mod.WouldntWear(key, hovered, scale)
        if wont then
            tip:AddLine(label .. wont, 0.5, 0.5, 0.5)
        elseif unusable then
            tip:AddLine(label .. "can't use the hovered item", 1, 0.35, 0.35)
        elseif not hasOld then
            tip:AddLine(label .. Fmt(new) .. "  upgrade", 0.3, 1, 0.3)
        else
            local old = (oldStats and mod.Value(oldStats, scale) or 0) + (offStats and mod.Value(offStats, scale) or 0)
            local d = new - old
            local text = ("%s%s -> %s  (%s%s"):format(label, Fmt(old), Fmt(new), d >= 0 and "+" or "", Fmt(d))
            if cfg.showPercent and old > 0 then text = text .. (", %+d%%"):format(math.floor(d / old * 100 + 0.5)) end
            if d > 0.05 then tip:AddLine(text .. ") upgrade", 0.3, 1, 0.3)
            elseif d < -0.05 then tip:AddLine(text .. ") downgrade", 1, 0.35, 0.35)
            else tip:AddLine(text .. ") same", 0.8, 0.8, 0.8) end
        end
    end
end

-- equipped: the item Item Compare shows in this tip (worn); slot: the tip's inventory slot;
-- twoHander: also the off hand counts (main + off hand against the hovered two-hander).
-- Each comparison (Sets.lua: what is worn, the chosen set, or every set) gets its lines.
local function AddLines(tip, key, hovered, equipped, slot, twoHander)
    if M.db.hideUnusable and not mod.CanUse(key, hovered) then
        tip:AddLine(" ")
        tip:AddLine("Pawn: " .. MMT.FirstName(key) .. "'s class can't use this item", 0.5, 0.5, 0.5)
        return
    end
    local notYet = mod.WouldntWear and mod.WouldntWear(key, hovered)
    if notYet then
        tip:AddLine(" ")
        tip:AddLine("Pawn: " .. MMT.FirstName(key) .. " - " .. notYet, 0.5, 0.5, 0.5)
        return
    end
    local rec = mod.ScalesOf(key)
    local name = MMT.FirstName(key)
    if not rec or #rec.scales == 0 then
        if rec and rec.noPawn then
            tip:AddLine("Pawn: not installed on " .. name, 0.6, 0.6, 0.6)
        else
            tip:AddLine("Pawn: no scales from " .. name .. " yet", 0.6, 0.6, 0.6)
        end
        return
    end

    local newStats, exact = mod.ItemStats(hovered)
    if not newStats then tip:AddLine("Pawn: loading item...", 0.6, 0.6, 0.6) return end
    local comps = mod.Comparisons and mod.Comparisons(key, rec) or { { scales = rec.scales } }

    -- what each comparison measures against; all loaded before any line is added
    local rows = {}
    for _, c in ipairs(comps) do
        local old, fromSet = equipped, false
        local setLink = slot and mod.SetItemLink and mod.SetItemLink(key, slot, c.set)
        if setLink then old, fromSet = setLink, true end
        local off
        if twoHander then
            local setOff = mod.SetItemLink and mod.SetItemLink(key, 17, c.set)
            off = setOff or mod.EquippedLink(key, 17)
            if setOff then fromSet = true end
            if off and off == old then off = nil end
        end
        local oldStats = old and mod.ItemStats(old)
        local offStats = off and mod.ItemStats(off)
        if (old and not oldStats) or (off and not offStats) then tip:AddLine("Pawn: loading item...", 0.6, 0.6, 0.6) return end
        rows[#rows + 1] = { c = c, oldStats = oldStats, offStats = offStats, fromSet = fromSet }
    end

    tip:AddLine(" ")
    tip:AddLine(("Pawn: hovered item for %s%s"):format(name, exact and "" or " (approx., no Pawn here)"), 0.6, 0.6, 0.6)
    for _, r in ipairs(rows) do
        local what
        if not (r.oldStats or r.offStats) then what = "nothing equipped"
        elseif r.offStats then what = "main + off hand"
        else what = "equipped" end
        if r.c.set then
            -- the set's own item, or what is worn where the set has nothing
            what = r.fromSet and ("set %s%s"):format(r.c.set.name, r.offStats and ", main + off hand" or "")
                or ("set %s (worn here)"):format(r.c.set.name)
        end
        tip:AddLine("  " .. what .. " -> hovered", 0.5, 0.5, 0.5)
        AddScaleLines(tip, key, hovered, newStats, r.oldStats, r.offStats, r.c.scales)
    end
end

local done = {}   -- [tip] = true once the Pawn lines are in its current content

-- the inventory slot an Item Compare tip shows: named in the header when the item fits
-- more than one ("Ring 2", "Off Hand"), else the item's one slot
local HEADER_SLOTS = { ["Ring 1"] = 11, ["Ring 2"] = 12, ["Trinket 1"] = 13, ["Trinket 2"] = 14,
    ["Main Hand"] = 16, ["Off Hand"] = 17 }
local function TipSlot(header, hovered)
    for name, slot in pairs(HEADER_SLOTS) do
        if header:find(name, 1, true) then return slot end
    end
    local slots = mod.SLOTS and mod.SLOTS[EquipLoc(hovered) or ""]
    return slots and slots[1]
end
mod.TipSlot = TipSlot   -- (tests)

local function AddPawn(tip)
    if done[tip] or not (M.enabled and M.db.showInCompare) then return end
    local hovered = HoveredLink()
    if not hovered then return end
    local key = MemberOf(tip)
    if not key then return end
    if M.db.hideOffline and not MMT.IsSelf(key) and not MMT.IsOnline(key) then return end
    local first = _G[tip:GetName() .. "TextLeft1"]
    local firstText = first and first:GetText() or ""
    if firstText:find("^No item data") then return end

    local equipped
    if tip.GetItem then
        local ok, _, l = pcall(tip.GetItem, tip)
        if ok and type(l) == "string" then equipped = l end
    end

    done[tip] = true
    -- a two-hander replaces both hands: on the main hand tip it is compared against
    -- main + off hand together, the off-hand tip only points there.
    -- Item Compare names the slot in the header.
    local header = tip.header and tip.header.text and tip.header.text:GetText() or ""
    local offHandTip = header:find("Off Hand", 1, true) or (equipped and OFFHAND_ONLY[EquipLoc(equipped) or ""])
    local twoHander = EquipLoc(hovered) == "INVTYPE_2HWEAPON"
    if twoHander and offHandTip then
        tip:AddLine(" ")
        tip:AddLine("Pawn: two-hander, compared on the main hand", 0.6, 0.6, 0.6)
    else
        -- equipment sets (Sets.lua): their item in the tip's slot instead of the worn one
        local ok, err = pcall(AddLines, tip, key, hovered, equipped, TipSlot(header, hovered), twoHander)
        if not ok then M:Debug("tooltip error: %s", tostring(err)) end
    end
    -- Item Compare calls tip:Show() right after setting the header: that resizes it
end

local hooked, headerHooked = {}, {}

-- the header is made by Item Compare right after the tooltip frame
local function HookHeader(tip)
    local text = tip.header and tip.header.text
    if text and not headerHooked[tip] then
        headerHooked[tip] = true
        hooksecurefunc(text, "SetText", function() AddPawn(tip) end)
    end
end

local function Hook(frame)
    if frame and not hooked[frame] and frame.HookScript then
        hooked[frame] = true
        -- Item Compare starts every tooltip with SetOwner: new content, header comes later
        hooksecurefunc(frame, "SetOwner", function(tip) done[tip] = nil; HookHeader(tip) end)
        pcall(frame.HookScript, frame, "OnTooltipCleared", function(tip) done[tip] = nil end)
        HookHeader(frame)
        M:Debug("hooked %s", frame:GetName() or "?")
    end
end

-- tips that already exist (normally none, Item Compare creates them on first use)
for i = 1, 40 do Hook(_G[PREFIX .. i]) end

-- and every one created later, before it is first shown
hooksecurefunc("CreateFrame", function(_, name)
    if type(name) == "string" and name:find("^" .. PREFIX .. "%d+$") then Hook(_G[name]) end
end)
