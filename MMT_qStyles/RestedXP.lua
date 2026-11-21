-- MMT Styles: RestedXP Guides' guide window in the style's look ("RestedXP guide window"
-- in the Windows list).
--
-- RestedXP draws its (classic, V1) guide window from its own theme: addon.activeTheme
-- gives the colours (background, guide list rows, highlight), the font and the folder its
-- pictures come from; RXPFrame.backdrop holds the backdrop tables every piece is drawn
-- with (window, title bar, footer, each step and its number). Nothing of Blizzard's is
-- touched and none of RestedXP's settings are changed (its chosen theme stays saved):
--   * post-hook RXP:LoadActiveTheme (it runs on every redraw): while styled, put our own
--     theme table in place of the one it picked, and make the backdrop tables flat
--     (1 px edges, the style's panel colour; Classic / Modern: the background picked under
--     "Classic: window background" with the game's thin tooltip border)
--   * post-hook RXPFrame:UpdateVisuals, RXP.SetStep and RXP:LoadGuide (they set the
--     backdrops): edge colours, which RestedXP never sets (white otherwise), and the
--     title / footer banner pictures hidden
--   * a style switch: RXP.RenderFrame(true) draws it all again; None puts RestedXP's own
--     theme and backdrop sizes back.
-- The new (beta, V2) guide window is left alone.

local _, mod = ...

local DARK_ICONS = "Interface/AddOns/RXPGuides/Textures/DarkMode/"   -- RestedXP's grey pictures (logo, cog, arrows)
local WHITE = "Interface/BUTTONS/WHITE8X8"
local TIP_EDGE = "Interface\\Tooltips\\UI-Tooltip-Border"

local hooked, saved, styledNow = false, nil, false
local rs = { redraws = 0, err = nil }

local function RXP()
    local a = rawget(_G, "RXP")
    if type(a) == "table" and type(a.LoadActiveTheme) == "function" and type(a.RenderFrame) == "function"
        and type(a.RXPFrame) == "table" and type(a.RXPFrame.backdrop) == "table" then return a end
end

local function V2(a)
    return a.v2 and type(a.v2.IsGuideWindowEnabled) == "function" and a.v2:IsGuideWindowEnabled() and true or false
end

-- the style for RestedXP's window (nil: its own look)
local function Style()
    local S = mod.Current()
    if not S or not mod.TargetOn("restedxp") then return nil end
    return S
end

local function UseFont()
    local v = mod.TargetOpt("restedxp", "font", "INHERIT")
    if v == "ON" then return true elseif v == "OFF" then return false end
    return mod.Opt("fonts") and true or false
end

local function Accent(S)
    if S.accent and mod.Opt("accent") then return S.accent() end
    return 0.31, 0.70, 1.00
end

-- The live tracker's look, so the two read alike. In its "Meter look" (MMT Statistics, liveLook
-- "METER") the tracker takes the damage meter's colours: read the same settings it reads (HUF's
-- damage meter, else EllesmereUI's): { bg, hdr, border } as { r, g, b, a }. Otherwise nil:
-- the tracker's own see-through background (black at 0.6) in the style's panel colour.
local TRACKER_ALPHA = 0.6
local function MeterColours()
    local mods = MMT and rawget(MMT, "modules")
    local st = type(mods) == "table" and mods.Statistics
    if not (st and st.db and st.db.liveLook == "METER") then return nil end
    local H = rawget(_G, "HUF")
    local c = type(H) == "table" and type(H.db) == "table" and H.db.damageMeter
    if type(c) == "table" and c.enabled ~= false then
        local bg, tc = c.bgColor or { r = 0.04, g = 0.04, b = 0.05 }, c.titleColor or { r = 0.08, g = 0.08, b = 0.09 }
        local ba = c.bgAlpha or 0.75
        local ta = (c.titleAlpha or -1) >= 0 and c.titleAlpha or math.min(1, ba + 0.15)
        return {
            bg = { bg.r or 0, bg.g or 0, bg.b or 0, ba },
            hdr = { tc.r or 0, tc.g or 0, tc.b or 0, ta },
            border = c.windowBorder ~= false and { 0.15, 0.15, 0.17, 1 } or nil,
        }
    end
    local d = rawget(_G, "_EDM_DB")
    local dm = type(d) == "table" and type(d.profile) == "table" and d.profile.dm
    if type(dm) == "table" then
        local hc = dm.hdrBgColor
        return {
            bg = { dm.bgR or 0, dm.bgG or 0, dm.bgB or 0, dm.bgAlpha or 0.75 },
            hdr = { hc and hc.r or 0x1B / 255, hc and hc.g or 0x1B / 255, hc and hc.b or 0x1B / 255, dm.hdrBgAlpha or 1 },
        }
    end
end

-- our theme from the style (RestedXP's theme fields, see its Themes.lua)
local function Theme(S, own)
    local p = S.panel
    local a = S.panelAlpha and S.panelAlpha(TRACKER_ALPHA) or TRACKER_ALPHA
    local r, g, b = Accent(S)
    local meter = not S.art and MeterColours() or nil
    local t = {}
    for k, v in pairs(own or {}) do t[k] = v end
    t.name = own and own.name or "MMT Styles"
    t.texturePath = DARK_ICONS
    t.headerTexture = "rxp-banner"
    t.mapPins = { r, g, b, 1 }
    t.bottomFrameHighlight = { r, g, b, 0.25 }
    -- the guide list's rows sit on the window's background: a faint lift, not a second dark layer
    t.bottomFrameBG = { 1, 1, 1, 0.03 }
    t.meter = meter
    if S.art then
        local bg = mod.ClassicBg and mod.ClassicBg()
        if S.modern then
            for _, x in ipairs(mod.CLASSIC_BGS or {}) do if x.value == "DARK" then bg = x end end
        end
        local tint = bg and bg.tint or { 1, 1, 1 }
        t.background = { tint[1], tint[2], tint[3], 1 }
        t.artBg = bg
    elseif meter then
        t.background = { meter.bg[1], meter.bg[2], meter.bg[3], meter.bg[4] }
    else
        t.background = { p[1], p[2], p[3], a }
    end
    local tc = S.plainText or { 1, 1, 1, 1 }
    t.textColor = { tc[1], tc[2], tc[3] }
    if UseFont() and S.font then t.font = S.font() or t.font end
    return t
end

---------------------------------------------------------------------------
-- The backdrop tables
---------------------------------------------------------------------------
local KEYS = { "bgFile", "edgeSize", "tileSize", "tile", "insets" }

local function Save(bd)
    if saved then return end
    saved = {}
    for name, d in pairs(bd) do
        local s = {}
        for _, k in ipairs(KEYS) do
            local v = d[k]
            if type(v) == "table" then local c = {} for kk, vv in pairs(v) do c[kk] = vv end v = c end
            s[k] = v
        end
        s.has = {}
        for _, k in ipairs(KEYS) do s.has[k] = d[k] ~= nil end
        saved[name] = s
    end
end

local function Restore(bd)
    if not saved then return end
    for name, s in pairs(saved) do
        local d = bd[name]
        if d then for _, k in ipairs(KEYS) do d[k] = s[k] end end
    end
    saved = nil   -- once: RestedXP's own redraws set them from here on
end

local function Flatten(bd, theme, S)
    Save(bd)
    local art = S.art and theme.artBg
    for name, d in pairs(bd) do
        if name ~= "bottom" then   -- "bottom": the guide list rows, colour only
            if S.art then
                d.edgeFile = TIP_EDGE
                d.edgeSize = 12
                d.insets = { left = 3, right = 3, top = 3, bottom = 3 }
                if art and art.file then
                    d.bgFile = art.file
                    d.tile = true
                    d.tileSize = art.tile or 64
                end
            else
                d.edgeFile = WHITE
                d.edgeSize = 1
                d.insets = { left = 1, right = 1, top = 1, bottom = 1 }
                d.bgFile = WHITE   -- the title bar and footer too (their banner picture is hidden)
            end
        end
    end
end

---------------------------------------------------------------------------
-- Edge colours and banners on the frames (after RestedXP set their backdrops)
---------------------------------------------------------------------------
local function EdgeColour(S, meter)
    if S.art then return 1, 1, 1, 1 end
    local c = (meter and meter.border) or S.border or { 0, 0, 0, 1 }
    return c[1], c[2], c[3], c[4] or 1
end

local function Walk(f, fn, depth)
    if depth > 8 then return end
    fn(f)
    for _, child in ipairs({ f:GetChildren() }) do Walk(child, fn, depth + 1) end
end

local function Banners(a, show)
    local F = a.RXPFrame
    for _, part in ipairs({ F.GuideName, F.Footer }) do
        if part and part.bg and part.bg.SetAlpha then part.bg:SetAlpha(show and 1 or 0) end
    end
end

local function Touch()
    local a = RXP()
    if not a or V2(a) then return end
    local S = styledNow and Style()
    if not S then return end
    local meter = type(a.activeTheme) == "table" and a.activeTheme.meter or nil
    local r, g, b, al = EdgeColour(S, meter)
    local ok, err = pcall(Walk, a.RXPFrame, function(f)
        if f.GetBackdrop and f.SetBackdropBorderColor then
            local bd = f:GetBackdrop()
            if bd and bd.edgeFile then f:SetBackdropBorderColor(r, g, b, al) end
        end
    end, 0)
    if not ok then rs.err = err end
    Banners(a, false)
    -- the title bar and footer in the meter's header band colour, like the tracker's header
    if meter and meter.hdr then
        local h = meter.hdr
        for _, part in ipairs({ a.RXPFrame.GuideName, a.RXPFrame.Footer }) do
            if part and part.SetBackdropColor and part.GetBackdrop and part:GetBackdrop() then
                part:SetBackdropColor(h[1], h[2], h[3], h[4])
            end
        end
    end
end

---------------------------------------------------------------------------
-- Hooks
---------------------------------------------------------------------------
local function AfterLoadTheme(a)
    a = (type(a) == "table" and a) or RXP()
    if not a or V2(a) then styledNow = false return end
    local S = Style()
    local bd = a.RXPFrame.backdrop
    if not S then
        styledNow = false
        Restore(bd)
        return
    end
    local theme = Theme(S, a.activeTheme)
    a.activeTheme = theme
    a.colors = theme
    a.font = theme.font
    Flatten(bd, theme, S)
    styledNow = true
end

local function Hook(a)
    if hooked then return end
    hooked = true
    hooksecurefunc(a, "LoadActiveTheme", AfterLoadTheme)
    local F = a.RXPFrame
    if type(F.UpdateVisuals) == "function" then hooksecurefunc(F, "UpdateVisuals", function() pcall(Touch) end) end
    if type(a.SetStep) == "function" then hooksecurefunc(a, "SetStep", function() pcall(Touch) end) end
    if type(a.LoadGuide) == "function" then hooksecurefunc(a, "LoadGuide", function() pcall(Touch) end) end
end

-- draw RestedXP's window again in the current look (a style switch, or found)
local function Redraw()
    local a = RXP()
    if not a or not a.settings or not a.settings.profile then return end
    Hook(a)
    if V2(a) then return end
    local want = Style() ~= nil
    if not want and not styledNow then return end   -- never styled: leave it exactly as it is
    rs.redraws = rs.redraws + 1
    local ok, err = pcall(a.RenderFrame, true)
    if not ok then rs.err = err return end
    if not want then
        Banners(a, true)
        -- edges back to RestedXP's (it never sets a colour: white)
        pcall(Walk, a.RXPFrame, function(f)
            if f.GetBackdrop and f.SetBackdropBorderColor and f:GetBackdrop() then f:SetBackdropBorderColor(1, 1, 1, 1) end
        end, 0)
    else
        Touch()
    end
end

-- RestedXP sets itself up after it loads (its OnInitialize / login): look until it's there
local finder
local function Find()
    local a = RXP()
    if a and a.settings and a.settings.profile and a.activeTheme then
        if finder then finder:Cancel() finder = nil end
        Redraw()
    end
end
finder = C_Timer.NewTicker(2, Find, 30)
C_Timer.After(0, Find)

mod.listeners = mod.listeners or {}
table.insert(mod.listeners, function() pcall(Redraw) end)

function mod.RestedXPReport()
    local a = RXP()
    if not a then return "RestedXP: not loaded" end
    return string.format("RestedXP: %s, %s, redraws %d%s", V2(a) and "new (V2) window: left alone" or "V1 window",
        styledNow and "styled" or "own look", rs.redraws, rs.err and (", error " .. tostring(rs.err)) or "")
end
