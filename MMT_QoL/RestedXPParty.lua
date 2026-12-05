-- MMT Quality of life: RestedXP's "Active Party Steps" folded into its guide window.
--
-- RestedXP (4.11+) shows the party's current steps in a big window of its own
-- (RXPActivePartyStepsFrame, one tab per party member). With rxPartyStrip on, that
-- window stays hidden; a slim row of the party's names hangs on the guide window
-- (below it, or above it when RestedXP puts its active steps below), each with the
-- step that member is on: green = the same as yours, yellow = another. Hovering a
-- name opens RestedXP's own window beside the guide window on that member's tab
-- (nothing of its rendering is copied); it goes again when the mouse leaves both.
-- A click pins it open (click again: unpinned). Its data stays RestedXP's own
-- (addon.v2.state.player[name].pendingActivePartySteps); we only read it.

local _, mod = ...
local MMT = MMT
local M = mod.M

local strip, tabs = nil, {}
local showing = nil      -- the member whose steps RestedXP's window shows for us
local pinned = false
local hookedFrames = {}  -- RestedXP's window frames we watch (AceGUI recycles them)
local hooked = false

local function RXP()
    local a = rawget(_G, "RXP")
    if type(a) == "table" and type(a.v2) == "table" and type(a.v2.state) == "table" then return a end
end

local function On()
    return mod.RxpFeature and mod.Active(mod.RxpFeature) and M.db.rxPartyStrip ~= false and RXP() ~= nil
end

-- the guide window on screen: RestedXP's new one (RXPV2GuideWindow) when it is on,
-- else the old RXPFrame (the new look leaves that one hidden at the screen's left edge)
local function Guide()
    local a = RXP()
    if not a then return nil end
    if type(a.v2.GetGuideWindowAnchorFrame) == "function" then
        local ok, f = pcall(a.v2.GetGuideWindowAnchorFrame, a.v2)
        if ok and f then return f end
    end
    return a.RXPFrame or rawget(_G, "RXPFrame")
end
mod.RxpGuideFrame = Guide

local function PartyWidget()
    local a = RXP()
    return a and a.v2.state.activePartyStepFrame
end

-- my current step index in the guide (nil without a guide)
local function MyIndex()
    local a = RXP()
    if not (a and a.currentGuide and type(a.GetGuideProgress) == "function") then return nil end
    local ok, i = pcall(a.GetGuideProgress)
    return ok and tonumber(i) or nil
end

-- { { name, index, title } } of the party members RestedXP has steps for, sorted
local function Members()
    local a = RXP()
    local out = {}
    if not a or type(a.v2.GetActivePartyPlayers) ~= "function" then return out end
    local ok, players = pcall(a.v2.GetActivePartyPlayers, a.v2)
    if not ok or type(players) ~= "table" then return out end
    for _, name in ipairs(players) do
        local data = a.v2.state.player[name]
        local steps = data and data.pendingActivePartySteps
        local first = type(steps) == "table" and steps[1] or nil
        out[#out + 1] = { name = name, index = first and tonumber(first.index), title = first and first.title }
    end
    return out
end
mod.RxpPartyMembers = Members

---------------------------------------------------------------------------
-- RestedXP's own window: hidden unless we show it
---------------------------------------------------------------------------
-- while we show it, it stays beside the guide window: RestedXP puts it back at its
-- saved place (ApplyStatus, LoadFramePosition) and its tabs drag it - both undone
local anchoring = false
local function Ours(frame)
    local w = PartyWidget()
    return On() and showing ~= nil and w ~= nil and w.frame == frame
end
local function Anchor(frame)
    if anchoring then return end
    local guide = Guide()
    if not guide then return end
    anchoring = true
    frame:ClearAllPoints()
    if strip and strip:IsShown() and strip.mode == "left" then
        frame:SetPoint("TOPRIGHT", strip, "TOPLEFT", -4, 0)
        anchoring = false
        return
    elseif strip and strip:IsShown() and strip.mode == "right" then
        frame:SetPoint("TOPLEFT", strip, "TOPRIGHT", 4, 0)
        anchoring = false
        return
    end
    -- beside the guide window, on the side with room (it is often at the screen's right edge)
    local right = (guide.GetRight and guide:GetRight() or 0) * (guide.GetEffectiveScale and guide:GetEffectiveScale() or 1)
    local width = (frame.GetWidth and frame:GetWidth() or 265) * (frame.GetEffectiveScale and frame:GetEffectiveScale() or 1)
    local screen = (UIParent and UIParent.GetWidth and UIParent:GetWidth() or 0) * (UIParent and UIParent.GetEffectiveScale and UIParent:GetEffectiveScale() or 1)
    if screen > 0 and right + width + 4 > screen then
        frame:SetPoint("TOPRIGHT", guide, "TOPLEFT", -4, 0)
    else
        frame:SetPoint("TOPLEFT", guide, "TOPRIGHT", 4, 0)
    end
    anchoring = false
end

local function Watch(widget)
    local f = widget and widget.frame
    if not f or hookedFrames[f] then return end
    hookedFrames[f] = true
    f:HookScript("OnShow", function(self)
        if not On() then return end
        if Ours(self) then Anchor(self) else self:Hide() end
    end)
    hooksecurefunc(f, "SetPoint", function(self) if Ours(self) then Anchor(self) end end)
    hooksecurefunc(f, "StartMoving", function(self) if Ours(self) then self:StopMovingOrSizing() Anchor(self) end end)
    hooksecurefunc(f, "StopMovingOrSizing", function(self) if Ours(self) then Anchor(self) end end)
end

local function HidePopup()
    showing, pinned = nil, false
    local w = PartyWidget()
    if w and w.frame and On() then w.frame:Hide() end
    for _, t in ipairs(tabs) do t.pin:Hide() end
end

local function ShowPopup(name)
    local a, w = RXP(), PartyWidget()
    if not (a and w and w.frame) then return end
    Watch(w)
    showing = name
    pcall(w.SetActiveTab, w, name)
    a.v2.state.activePartyPlayer = name
    Anchor(w.frame)
    w.frame:Show()
    if w.RefreshActiveContent then pcall(w.RefreshActiveContent, w) end
end

mod.RxpPartyShow, mod.RxpPartyHide = ShowPopup, HidePopup

---------------------------------------------------------------------------
-- The strip
---------------------------------------------------------------------------
local COLUMN_W = 110
local GREEN, YELLOW, GREY = "|cff60e060", "|cffffd040", "|cff9a9a9a"

-- RestedXP's look: its v2 theme (font, colours, edge) with its own backdrop helper, as on
-- its party tabs; without it (old look) a plain dark one
local function Theme()
    local a = RXP()
    if not (a and type(a.v2.GetTheme) == "function") then return nil end
    local ok, th = pcall(a.v2.GetTheme, a.v2)
    if ok and type(th) == "table" then return th, a end
end

local function Color(c, fallback)
    if type(c) == "table" and c[1] then return c[1], c[2], c[3], c[4] or 1 end
    return unpack(fallback)
end

local function Style(t, hot)
    local th, a = Theme()
    local helper = th and a.ui and a.ui.v2 and a.ui.v2.ApplyFrameBackdrop
    local themed = false
    if type(helper) == "function" and th.edge and th.backgroundColors and th.borderColors then
        themed = pcall(helper, a.ui.v2, t, th.edge, th.backgroundColors.common, th.borderColors.commonEdge)
    end
    if not themed and t.SetBackdrop then
        t:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8x8", edgeFile = "Interface\\Buttons\\WHITE8x8", edgeSize = 1 })
        t:SetBackdropColor(0.06, 0.07, 0.12, 0.9)
        t:SetBackdropBorderColor(0.25, 0.28, 0.4, 1)
    end
    local font = th and th.font
    local size = 11
    if a and type(a.v2.GetGuideFontSize) == "function" then
        local ok, v = pcall(a.v2.GetGuideFontSize, a.v2)
        if ok and tonumber(v) then size = tonumber(v) - 1 end
    end
    if font then pcall(t.text.SetFont, t.text, font, size, "") end
    local tc = th and th.textColor or {}
    local active = hot or (pinned and showing == t.member)
    t.text:SetTextColor(Color(active and tc.title or tc.inactivePartyTab, active and { 1, 1, 1, 1 } or { 0.8, 0.8, 0.8, 1 }))
    t.pin:SetColorTexture(Color(tc.title, { 1, 0.82, 0.25, 1 }))
end

local function Tab(i)
    if tabs[i] then return tabs[i] end
    local t = CreateFrame("Button", nil, strip, BackdropTemplateMixin and "BackdropTemplate" or nil)
    t:SetHeight(20)
    -- (above the backdrop frames RestedXP's helper puts on the tab)
    t.fg = CreateFrame("Frame", nil, t)
    t.fg:SetAllPoints(t)
    t.fg:SetFrameLevel((t:GetFrameLevel() or 1) + 3)
    t.text = t.fg:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    t.text:SetPoint("LEFT", 4, 0)
    t.text:SetPoint("RIGHT", -4, 0)
    t.text:SetJustifyH("CENTER")
    if t.text.SetWordWrap then t.text:SetWordWrap(false) end
    t.pin = t.fg:CreateTexture(nil, "OVERLAY")
    t.pin:SetHeight(2)
    t.pin:SetPoint("BOTTOMLEFT", 1, 1)
    t.pin:SetPoint("BOTTOMRIGHT", -1, 1)
    t.pin:Hide()
    t:SetScript("OnEnter", function(self)
        Style(self, true)
        if not pinned or showing ~= self.member then pinned = false ShowPopup(self.member) end
        for _, o in ipairs(tabs) do o.pin:SetShown(pinned and o.member == showing) end
    end)
    t:SetScript("OnLeave", function(self)
        Style(self, false)
    end)
    t:SetScript("OnClick", function(self)
        if pinned and showing == self.member then
            HidePopup()
        else
            ShowPopup(self.member)
            pinned = true
        end
        for _, o in ipairs(tabs) do o.pin:SetShown(pinned and o.member == showing) Style(o, o == self) end
    end)
    tabs[i] = t
    return t
end

-- hover: the window goes once the mouse is over neither the strip nor the window
local function WatchMouse(self, elapsed)
    if not showing or pinned then return end
    self.idle = (self.idle or 0) + elapsed
    if self.idle < 0.25 then return end
    self.idle = 0
    local w = PartyWidget()
    if self:IsMouseOver() or (w and w.frame and w.frame:IsShown() and w.frame:IsMouseOver()) then return end
    HidePopup()
end

function mod.RxpPartyRefresh()
    local a = RXP()
    if not a then return end
    local w = PartyWidget()
    if not On() then
        if strip then strip:Hide() end
        return
    end
    Watch(w)
    if w and w.frame and w.frame:IsShown() and not showing then w.frame:Hide() end
    local guide = Guide()
    if not guide then return end
    if not strip then
        strip = CreateFrame("Frame", "MMTQoLRxpPartyStrip", guide)
        strip:SetHeight(20)
        strip:SetScript("OnUpdate", WatchMouse)
    end
    -- (RestedXP may make its new guide window after us, or switch looks)
    if strip.GetParent and strip:GetParent() ~= guide then strip:SetParent(guide) end
    local list, mine = Members(), MyIndex()
    local n = #list
    -- a row below the guide window when there is room (and RestedXP's active steps aren't
    -- there); else a column on its outer side (left when the window is on the screen's right half)
    strip:ClearAllPoints()
    local stepsBelow = a.settings and a.settings.profile and a.settings.profile.anchorOrientation == "bottom"
    local bottom = guide.GetBottom and guide:GetBottom() or 100
    local screenW = UIParent and UIParent.GetWidth and UIParent:GetWidth() or 0
    local centre = ((guide.GetLeft and guide:GetLeft() or 0) + (guide.GetRight and guide:GetRight() or 0)) / 2
    local gs = guide.GetEffectiveScale and guide:GetEffectiveScale() or 1
    local us = UIParent and UIParent.GetEffectiveScale and UIParent:GetEffectiveScale() or 1
    if not stepsBelow and bottom > 24 then
        strip.mode = "row"
        strip:SetPoint("TOPLEFT", guide, "BOTTOMLEFT", 2, -1)
        strip:SetPoint("TOPRIGHT", guide, "BOTTOMRIGHT", -2, -1)
        strip:SetHeight(20)
    else
        strip.mode = (screenW > 0 and centre * gs > screenW * us / 2) and "left" or "right"
        if strip.mode == "left" then
            strip:SetPoint("TOPRIGHT", guide, "TOPLEFT", -2, 0)
        else
            strip:SetPoint("TOPLEFT", guide, "TOPRIGHT", 2, 0)
        end
        strip:SetWidth(COLUMN_W)
        strip:SetHeight(math.max(20, n * 22 - 2))
    end
    local width = (guide:GetWidth() or 240) - 4
    local each = n > 0 and (width - (n - 1) * 2) / n or width
    for i, m in ipairs(list) do
        local t = Tab(i)
        t.member = m.name
        t:ClearAllPoints()
        if strip.mode == "row" then
            t:SetPoint("TOPLEFT", strip, "TOPLEFT", (i - 1) * (each + 2), 0)
            t:SetWidth(math.max(20, each))
        else
            t:SetPoint("TOPLEFT", strip, "TOPLEFT", 0, -(i - 1) * 22)
            t:SetWidth(COLUMN_W)
        end
        local col = (not m.index or not mine) and GREY or (m.index == mine and GREEN or YELLOW)
        local first = m.name:match("^(%S+)") or m.name   -- (RestedXP's names can have a second word)
        t.text:SetText(m.index and ("%s %s%d|r"):format(first, col, m.index) or first)
        Style(t, false)
        t.pin:SetShown(pinned and showing == m.name)
        t:Show()
    end
    for i = n + 1, #tabs do tabs[i]:Hide() end
    if showing then
        local still = false
        for _, m in ipairs(list) do if m.name == showing then still = true end end
        if not still then HidePopup() end
    end
    strip:SetShown(n > 0)
end

local function Safe() local ok, err = pcall(mod.RxpPartyRefresh) if not ok then M:Debug("RestedXP party strip: %s", tostring(err)) end end

function mod.RxpPartyHook()
    if hooked then return true end
    local a = RXP()
    if not a then return false end
    for _, fn in ipairs({ "RefreshActivePartyTabs", "RenderActivePartyStepsFrame", "HideUnusedActiveStepFrames", "UpdateActiveStepTheme" }) do
        if type(a.v2[fn]) == "function" then hooksecurefunc(a.v2, fn, function() C_Timer.After(0, Safe) end) end
    end
    if type(a.SetStep) == "function" then hooksecurefunc(a, "SetStep", function() C_Timer.After(0, Safe) end) end
    hooked = true
    Safe()
    return true
end

-- switched off (the option or the feature): RestedXP's window as RestedXP has it
function mod.RxpPartyOff()
    showing, pinned = nil, false
    if strip then strip:Hide() end
    local a, w = RXP(), PartyWidget()
    if not (a and w) then return end
    -- back where RestedXP keeps it
    if w.frame and a.settings and type(a.settings.LoadFramePosition) == "function" then
        pcall(a.settings.LoadFramePosition, a.settings, "RXPActivePartyStepsFrame", w)
    end
    if type(a.v2.RefreshActivePartyTabs) == "function" then pcall(a.v2.RefreshActivePartyTabs, a.v2) end
end
