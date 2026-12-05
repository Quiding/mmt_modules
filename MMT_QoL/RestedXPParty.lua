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
    local a = RXP()
    local guide = a and (a.RXPFrame or rawget(_G, "RXPFrame"))
    if not guide then return end
    anchoring = true
    frame:ClearAllPoints()
    frame:SetPoint("TOPLEFT", guide, "TOPRIGHT", 4, 0)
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
local GREEN, YELLOW, GREY = "|cff60e060", "|cffffd040", "|cff9a9a9a"

local function Tab(i)
    if tabs[i] then return tabs[i] end
    local t = CreateFrame("Button", nil, strip, BackdropTemplateMixin and "BackdropTemplate" or nil)
    t:SetHeight(18)
    if t.SetBackdrop then
        t:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8x8", edgeFile = "Interface\\Buttons\\WHITE8x8", edgeSize = 1 })
        t:SetBackdropColor(0.06, 0.07, 0.12, 0.9)
        t:SetBackdropBorderColor(0.25, 0.28, 0.4, 1)
    end
    t.text = t:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    t.text:SetPoint("LEFT", 4, 0)
    t.text:SetPoint("RIGHT", -4, 0)
    t.text:SetJustifyH("CENTER")
    if t.text.SetWordWrap then t.text:SetWordWrap(false) end
    t.pin = t:CreateTexture(nil, "OVERLAY")
    t.pin:SetColorTexture(1, 0.82, 0.25, 1)
    t.pin:SetHeight(2)
    t.pin:SetPoint("BOTTOMLEFT", 1, 1)
    t.pin:SetPoint("BOTTOMRIGHT", -1, 1)
    t.pin:Hide()
    t:SetScript("OnEnter", function(self)
        if self.SetBackdropBorderColor then self:SetBackdropBorderColor(0.55, 0.6, 0.85, 1) end
        if not pinned or showing ~= self.member then pinned = false ShowPopup(self.member) end
        for _, o in ipairs(tabs) do o.pin:SetShown(pinned and o.member == showing) end
    end)
    t:SetScript("OnLeave", function(self)
        if self.SetBackdropBorderColor then self:SetBackdropBorderColor(0.25, 0.28, 0.4, 1) end
    end)
    t:SetScript("OnClick", function(self)
        if pinned and showing == self.member then
            HidePopup()
        else
            ShowPopup(self.member)
            pinned = true
        end
        for _, o in ipairs(tabs) do o.pin:SetShown(pinned and o.member == showing) end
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
    local guide = a.RXPFrame or rawget(_G, "RXPFrame")
    if not guide then return end
    if not strip then
        strip = CreateFrame("Frame", "MMTQoLRxpPartyStrip", guide)
        strip:SetHeight(18)
        strip:SetScript("OnUpdate", WatchMouse)
    end
    strip:ClearAllPoints()
    local below = not (a.settings and a.settings.profile and a.settings.profile.anchorOrientation == "bottom")
    if below then
        strip:SetPoint("TOPLEFT", guide, "BOTTOMLEFT", 2, -1)
        strip:SetPoint("TOPRIGHT", guide, "BOTTOMRIGHT", -2, -1)
    else
        strip:SetPoint("BOTTOMLEFT", guide, "TOPLEFT", 2, 1)
        strip:SetPoint("BOTTOMRIGHT", guide, "TOPRIGHT", -2, 1)
    end
    local list, mine = Members(), MyIndex()
    local n = #list
    local width = (guide:GetWidth() or 240) - 4
    local each = n > 0 and (width - (n - 1) * 2) / n or width
    for i, m in ipairs(list) do
        local t = Tab(i)
        t.member = m.name
        t:ClearAllPoints()
        t:SetPoint("TOPLEFT", strip, "TOPLEFT", (i - 1) * (each + 2), 0)
        t:SetWidth(math.max(20, each))
        local col = (not m.index or not mine) and GREY or (m.index == mine and GREEN or YELLOW)
        t.text:SetText(m.index and ("%s %s%d|r"):format(m.name, col, m.index) or m.name)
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
