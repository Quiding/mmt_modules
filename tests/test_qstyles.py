"""Styles (MMT_qStyles): builds MMT's REAL widgets (MMT/Widgets.lua, read only) on stand-in frames
that keep their regions / children in creation order, colours, anchors, sizes and fonts, then
switches None -> ElvUI -> EllesmereUI -> None and checks what changed and that None gives back
exactly what MMT set. Also: frames built after a style was picked, the accent / font options,
coloured fills left alone, the core's background picker (pull request "settings-background"),
the QStyles API (Team Inventory's bags window), the settings window's nav bars, the module
switched off, and a hook problem never breaking the core's call."""
import os, sys
from lupa.lua51 import LuaRuntime
os.chdir(sys.argv[1])

STUBS = r'''
local unpack = unpack
local Object = {}
Object.__index = Object
local function new(kind, parent, layer, sub)
  local o = setmetatable({ _kind = kind, _parent = parent, _points = {}, _regions = {}, _children = {},
    _shown = true, _w = 0, _h = 0, _layer = layer, _sub = sub, _scripts = {} }, Object)
  return o
end
function Object:GetObjectType() return self._kind end
function Object:GetParent() return self._parent end
function Object:GetName() return self._name end
local function Sized(self) local fn = self._scripts and self._scripts.OnSizeChanged; if fn then fn(self, self._w, self._h) end end
function Object:SetSize(w, h) self._w, self._h = w, h; Sized(self) end
function Object:SetWidth(w) self._w = w end
function Object:SetHeight(h) self._h = h end
function Object:GetWidth() return self._w end
function Object:GetHeight() return self._h end
function Object:SetPoint(p, rel, rp, x, y)
  if type(rel) == "number" then rel, rp, x, y = nil, p, rel, rp end
  self._points[#self._points + 1] = { p, rel or self._parent, rp or p, x or 0, y or 0 }
end
function Object:SetAllPoints() self:SetPoint("TOPLEFT"); self:SetPoint("BOTTOMRIGHT") end
function Object:ClearAllPoints() self._points = {} end
function Object:GetNumPoints() return #self._points end
function Object:GetPoint(i) local p = self._points[i or 1]; if p then return p[1], p[2], p[3], p[4], p[5] end end
function Object:Show() self._shown = true; if self._scripts.OnShow then self._scripts.OnShow(self) end end
function Object:Hide() self._shown = false; if self._scripts.OnHide then self._scripts.OnHide(self) end end
function Object:SetShown(v) if v then self:Show() else self:Hide() end end
function Object:IsShown() return self._shown end
function Object:IsVisible() return self._shown end
function Object:GetRegions() return unpack(self._regions) end
function Object:GetNumRegions() return #self._regions end
function Object:GetChildren() return unpack(self._children) end
function Object:GetNumChildren() return #self._children end
function Object:SetScript(k, fn) self._scripts[k] = fn end
function Object:GetScript(k) return self._scripts[k] end
function Object:HookScript(k, fn) self._scripts = self._scripts or {}; local old = self._scripts[k]; self._scripts[k] = function(...) if old then old(...) end fn(...) end end
function Object:GetFrameLevel() return 1 end
function Object:GetEffectiveScale() return 1 end
function Object:GetBottom() return 300 end
-- textures
function Object:CreateTexture(_, layer, _, sub)
  local t = new("Texture", self, layer or "ARTWORK", sub)
  self._regions[#self._regions + 1] = t
  return t
end
function Object:SetColorTexture(r, g, b, a) self._color = { r, g, b, a or 1 }; self._file = nil end
function Object:SetTexture(f) self._file = f end
function Object:SetVertexColor(r, g, b, a) self._vertex = { r, g, b, a or 1 }; self._gradient = nil end
function Object:SetGradient(o, c1, c2) self._gradient = { o, c1, c2 } end
function Object:GetDrawLayer() return self._layer, self._sub or 0 end
function Object:SetTexCoord() end
function Object:SetDesaturated() end
function Object:SetAlpha() end
-- font strings
local FONTS = { GameFontHighlightSmall = { "Fonts\\FRIZQT__.TTF", 10, "" }, GameFontNormal = { "Fonts\\FRIZQT__.TTF", 12, "" },
  GameFontNormalLarge = { "Fonts\\FRIZQT__.TTF", 16, "" } }
function Object:CreateFontString(_, layer, template)
  local fs = new("FontString", self, layer)
  local f = assert(FONTS[template or "GameFontHighlightSmall"], "no template " .. tostring(template))
  fs._font = { f[1], f[2], f[3] }
  fs._shadow = { 1, -1 }
  fs._tc = (template or "GameFontHighlightSmall"):find("Highlight") and { 1, 1, 1, 1 } or { 1, 0.82, 0, 1 }
  self._regions[#self._regions + 1] = fs
  return fs
end
function Object:SetFontObject(name) local f = FONTS[name]; self._font = { f[1], f[2], f[3] }; self._shadow = { 1, -1 } end
function Object:SetFont(path, size, flags)
  if path == "BAD" then return false end
  self._font = { path, size, flags }
  return true
end
function Object:GetFont() if self._font then return self._font[1], self._font[2], self._font[3] end end
function Object:SetShadowOffset(x, y) self._shadow = { x, y } end
function Object:GetShadowOffset() return self._shadow[1], self._shadow[2] end
function Object:SetText(t) self._text = t end
function Object:GetText() return self._text or "" end
function Object:SetFormattedText(f, ...) self._text = f:format(...) end
function Object:SetTextColor(r, g, b, a) self._tc = { r, g, b, a or 1 } end
function Object:GetTextColor() return self._tc[1], self._tc[2], self._tc[3], self._tc[4] end
function Object:GetStringHeight() if self._shFn then return self._shFn(self) end return 12 end
function Object:GetStringWidth() if self._swPer and self._font then return #self:GetText() * self._swPer * self._font[2] end return 50 end
-- any other method: a no-op (fields stay nil)
setmetatable(Object, { __index = function(_, k) if type(k) == "string" and k:match("^%u") and not k:find("Backdrop") then return function() end end end })
-- sliders
function Object:SetThumbTexture(t) self._thumb = t end
function Object:GetThumbTexture() return self._thumb end
-- textures for Classic
function Object:SetTexture(f) self._file = f; self._atlas = nil; self._color = nil end
function Object:SetAtlas(a) self._atlas = a; self._file = nil; self._color = nil end
function Object:SetTexCoord(...) self._coord = { ... } end
function Object:SetBlendMode(m) self._blend = m end
function Object:SetAlpha(a) self._alpha = a end
function Object:GetAlpha() return self._alpha or 1 end
function Object:IsProtected() return self._protected or false end
function Object:SetMovable(v) self._movable = v end
function Object:IsMovable() return self._movable or false end
function Object:StartMoving() self._moving = true end
function Object:StopMovingOrSizing() self._moving = false end
function Object:CreateLine(_, layer)
  local l = new("Line", self, layer)
  self._regions[#self._regions + 1] = l
  return l
end
function Object:SetStartPoint(...) self._start = { ... } end
function Object:SetEndPoint(...) self._end = { ... } end
function Object:SetThickness(t) self._thick = t end
BackdropTemplateMixin = {
  SetBackdrop = function(self, def) self._backdrop = def end,
  ClearBackdrop = function(self) self._backdrop = nil end,
  SetBackdropColor = function(self, ...) self._bdColor = { ... } end,
  SetBackdropBorderColor = function(self, ...) self._bdEdge = { ... } end,
  OnBackdropSizeChanged = function() end,
}
function Mixin(o, m) for k, v in pairs(m) do o[k] = v end return o end
ATLASES = {}
C_Texture = { GetAtlasInfo = function(n) return ATLASES[n] end }
MOUSE = nil
function GetMouseFoci() return { MOUSE } end

function CreateFrame(kind, name, parent, template)
  local f = new(kind, parent)
  if template == "BackdropTemplate" then for k, v in pairs(BackdropTemplateMixin) do f[k] = v end end
  f._name = name
  if parent then parent._children[#parent._children + 1] = f end
  if kind == "EditBox" then f._font = { "Fonts\\FRIZQT__.TTF", 10, "" }; f._shadow = { 0, 0 } end
  if name then _G[name] = f end
  return f
end
UIParent = CreateFrame("Frame", "UIParent")
function UIParent:GetEffectiveScale() return 1 end
function hooksecurefunc(tbl, name, fn)
  if type(tbl) == "string" then tbl, name, fn = _G, tbl, name end
  local orig = tbl[name]
  tbl[name] = function(...) local r = { orig(...) }; fn(...); return unpack(r) end
end
function CreateColor(r, g, b, a) return { r = r, g = g, b = b, a = a } end
PixelUtil = { SetHeight = function(t, v) t._h = v; t._pixel = true end, SetWidth = function(t, v) t._w = v; t._pixel = true end }
C_Timer = { After = function() end, NewTicker = function() return { Cancel = function() end } end }
function InCombatLockdown() return false end
function GetTime() return 1000 end
SlashCmdList = {}
LibStub = nil

-- the core: its real widgets, the rest stood in for
ns = { version = "test" }
function ns.Refresh() end
function ns.Trim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
function ns.IsSecret() return false end
function ns.Print() end
function ns.ConfigScale() return 1 end
MMT = ns
'''

MODULE = r'''
local function copy(t) if type(t) ~= "table" then return t end local r = {} for k, v in pairs(t) do r[k] = copy(v) end return r end
MMT.CopyTable = copy
MMT.ConfigHelpers = { COL_W = 248, COL2_X = 270, PAGE_W = 698, TILE_W = 344, TILE_GAP = 10 }
-- the core's tiles (MMT 1.0.0, ConfigPages.lua): a frame with a column inside
function MMT.ConfigHelpers.Tile(parent, x, y, w, h) local t = CreateFrame("Frame", nil, parent); t:SetSize(w, h); return t, MMT.UI.Column(t, 8, -42, w - 16) end
function MMT.ConfigHelpers.Intro(page, text) return -22, MMT.UI.Label(page, text) end
function MMT.ConfigHelpers.StatusLine(page) local fs = MMT.UI.Label(page, ""); fs.Show_ = function() end; return fs end
function MMT.ConfigHelpers.ConfirmButton(page, w, text, fn) local b = MMT.UI.Button(page, w, text, fn); CONFIRMS[#CONFIRMS + 1] = fn; return b end
CONFIRMS = {}
function MMT.RefreshConfig() end
function MMT.ToggleConfig() end
-- the background picker of the pull request "settings-background" (absent in MMT's main branch: then no hook)
BGKEY = "NONE"
function MMT.ConfigBackground() return BGKEY end
function MMT.ApplyBackground(frame) if frame.baseFill then frame.baseFill:SetColorTexture(0.05, 0.05, 0.06, BGKEY == "NONE" and 0.94 or 0.4) end end
function MMT.NewModule(def)
  local M = def
  M.enabled = false
  M.db = copy(def.defaults)
  M.store = {}
  function M:On() end
  function M:Listen() end
  function M:Debug(...) DEBUGS[#DEBUGS + 1] = string.format(...) end
  function M:SyncData() return copy(self.db) end   -- the core's: M.db without syncExclude keys
  return M
end
DEBUGS = {}
'''

TESTS = r'''
local UI = MMT.UI
local mod = QS
local M = mod.M
local function near(a, b) return math.abs((a or -1) - b) < 0.001 end
local function col(t) return t._color end
local function eq(c, r, g, b, a) return c and near(c[1], r) and near(c[2], g) and near(c[3], b) and near(c[4], a) end
local function fail(msg) error(msg, 2) end
local A = UI.ACCENT

-- built with MMT's look, before the module is on (as at login)
local win = CreateFrame("Frame", "MMTTestWindow", UIParent)
win:SetSize(400, 300)
local winFill = UI.Fill(win, 0.05, 0.05, 0.06, 0.94)
UI.Border(win, 0.22, 0.22, 0.24, 1)
local winEdges = { select(2, win:GetRegions()) }
local title = UI.Label(win, "Title", "GameFontNormalLarge")
local btn = UI.Button(win, 120, "Press", function() end)
btn._h = 20
local btnFill = select(1, btn:GetRegions())
local check = UI.Check(win, 200, "Check me", function() return true end, function() end)
local box = select(1, check:GetChildren())
local boxMark
for _, r in ipairs({ box:GetRegions() }) do if r._layer == "ARTWORK" then boxMark = r end end
local slider = UI.Slider(win, 200, "Size", 1, 10, 1, function() return 5 end, function() end)
local s = select(1, slider:GetChildren())
local track
for _, r in ipairs({ s:GetRegions() }) do if r._layer == "BACKGROUND" then track = r end end
local thumb = s:GetThumbTexture()
local dd = UI.Dropdown(win, 200, "Pick", { { value = 1, text = "One" } }, function() return 1 end, function() end)
local cyc = UI.Cycle(win, 200, "Old name", { { value = 1, text = "One" } }, function() return 1 end, function() end)
local edit = UI.EditBox(win, 200, "type here")
local area = UI.TextArea(win, 200, 100)
local warn = CreateFrame("Frame", nil, win)
local warnFill = UI.Fill(warn, 1, 0.85, 0.2, 0.08)   -- a coloured notice: never touched
local tint = UI.Fill(CreateFrame("Frame", nil, win), 1, 1, 1, 0.025)
local sync = UI.SyncButton(win, "Sync to team", function() end)
local syncFill = select(1, sync:GetRegions())

assert(eq(col(winFill), 0.05, 0.05, 0.06, 0.94), "style None changed a fill")
assert(eq(col(winEdges[1]), 0.22, 0.22, 0.24, 1), "style None changed an edge")
assert(title._font[1] == "Fonts\\FRIZQT__.TTF" and title._font[2] == 16, "style None changed a font")
local c = mod.Counts()
assert(c.fills >= 8 and c.borders >= 6 and c.fonts >= 8 and c.colors >= 3 and c.texts >= 8 and c.widgets >= 4,
  ("not everything recorded: fills %d edges %d fonts %d colours %d texts %d widgets %d"):format(c.fills, c.borders, c.fonts, c.colors, c.texts, c.widgets))
assert(mod.roles[btn] == "button" and mod.roles[box] == "check" and mod.roles[dd] == "dropdown" and mod.roles[edit] == "input", "roles")

-- the module goes on with ElvUI chosen (stored per account)
M.store.style = "ELVUI"
M.enabled = true
M.OnEnable(M)
assert(QStyles.Current() == "ELVUI", "ElvUI not current")
assert(eq(col(winFill), 0.06, 0.06, 0.06, 0.9), "ElvUI panel: " .. table.concat(col(winFill), ","))
assert(eq(col(btnFill), 0.1, 0.1, 0.1, 1), "ElvUI button fill")
assert(eq(col(winEdges[1]), 0, 0, 0, 1) and winEdges[1]._pixel, "ElvUI edges not black pixel lines")
local inner = mod.records.borders[winEdges[1]].rings.inner
assert(inner and inner[1]._shown and eq(col(inner[1]), 1, 1, 1, 0.07), "ElvUI inner line missing")
assert(title._font[1] == "Fonts\\ARIALN.TTF" and title._font[2] == 18 and title._font[3] == "OUTLINE", "ElvUI font: " .. tostring(title._font[1]) .. " " .. tostring(title._font[2]))
assert(title._shadow[1] == 0, "ElvUI keeps the shadow")
assert(edit._font[1] == "Fonts\\ARIALN.TTF" and area.edit._font[1] == "Fonts\\ARIALN.TTF", "edit boxes not styled")
assert(eq(col(boxMark), 0.09, 0.52, 0.82, 1), "check mark not in ElvUI's accent")
assert(eq(col(thumb), 0.09, 0.52, 0.82, 1) and eq(col(track), 0.1, 0.1, 0.1, 1), "slider")
assert(near(dd.valueLabel._tc[1], 0.09) and near(cyc.valueLabel._tc[1], 0.09), "dropdown value colour (both names)")
assert(eq(col(warnFill), 1, 0.85, 0.2, 0.08) and eq(col(tint), 1, 1, 1, 0.025), "a coloured fill / tint was changed")
assert(eq(col(syncFill), 0.09, 0.52, 0.82, 0.22), "sync button fill not in the accent")
sync.Update()   -- the core colours it again
assert(eq(col(syncFill), 0.09, 0.52, 0.82, 0.22), "sync button lost the style after its Update")

-- built after the style was picked: styled at once (popups, confirm dialog)
UI.Confirm("Really?", "Yes", function() end)
local cf = MMTConfirmFrame
assert(eq(col(select(1, cf:GetRegions())), 0.06, 0.06, 0.06, 0.9), "confirm dialog not styled")
local acc = select(2, cf:GetRegions())
assert(eq(col(acc), 0, 0, 0, 1), "accent edge of the dialog not black in ElvUI")
local list = CreateFrame("Button", nil, win); list:SetSize(100, 20)
UI.OpenList(list, { { value = 1, text = "a" }, { value = 2, text = "b" } }, 1, function() end)
local p = MMTDropdownList
assert(eq(col(select(1, p:GetRegions())), 0.06, 0.06, 0.06, 0.9), "dropdown list not styled")
local row = p.rows[1]
assert(eq(col(row.sel), 0.09, 0.52, 0.82, 0.18), "selected list row not in the accent")
assert(row.text._font[1] == "Fonts\\ARIALN.TTF", "list row text font")

-- EllesmereUI: gradient panels, faint edges, soft corners, shadow on windows only
mod.SetStyle("ELLESMERE")
local g = winFill._gradient
assert(g and g[1] == "VERTICAL" and near(g[2].r, 0.069) and near(g[3].r, 0.105) and near(g[2].a, 0.94 * 0.94), "Ellesmere gradient")
assert(eq(col(winFill), 1, 1, 1, 1), "gradient needs a white texture")
assert(eq(col(winEdges[1]), 1, 1, 1, 0.10), "Ellesmere window edge")
local btnEdge = select(2, btn:GetRegions())
assert(eq(col(btnEdge), 1, 1, 1, 0.25), "Ellesmere button edge")
local rec = mod.records.borders[winEdges[1]]
assert(not rec.rings.inner[1]._shown, "ElvUI's inner line still shown")
assert(rec.rings.shadow1 and rec.rings.shadow1[1]._shown and rec.rings.shadow2[1]._shown, "window has no shadow")
local brec = mod.records.borders[btnEdge]
assert(not (brec.rings.shadow1 and brec.rings.shadow1[1]._shown), "a small button got a shadow")
local top = winEdges[1]   -- TOPLEFT / TOPRIGHT
assert(top._points[1][4] == 1 and top._points[2][4] == -1, "corners not soft")
assert(near(col(boxMark)[1], 220 / 255), "EllesmereUI accent (bronze without EllesmereUI)")
assert(title._font[1] == "Fonts\\ARIALN.TTF" and title._font[2] == 18 and title._font[3] == "", "Ellesmere font")
assert(title._shadow[1] == 1, "Ellesmere should keep the shadow")
EllesmereUI = { ELLESMERE_GREEN = { r = 0.05, g = 0.8, b = 0.6 } }
mod.Apply()
assert(near(col(boxMark)[1], 0.05), "EllesmereUI's own accent not used")

-- options: accent and fonts off
mod.SetOpt("accent", false)
assert(eq(col(boxMark), A[1], A[2], A[3], 1), "accent off: mark not MMT's blue")
assert(near(dd.valueLabel._tc[1], A[1]), "accent off: dropdown value")
mod.SetOpt("fonts", false)
assert(title._font[1] == "Fonts\\FRIZQT__.TTF" and title._font[2] == 16, "fonts off: font not back")
-- "Keep the game's own font": EllesmereUI swapped all game text to Expressway; a window's own pick stays
STANDARD_TEXT_FONT = "Fonts\\Expressway.ttf"
EllesmereUI._clientFontPath = "Fonts\\FRIZQT__.TTF"
local fpage = CreateFrame("Frame", nil, UIParent)
local swappedFs = fpage:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall"); swappedFs._font = { "Fonts\\Expressway.ttf", 13, "" }
local pickedFs = fpage:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall"); pickedFs._font = { "Fonts\\Picked.ttf", 11, "" }
local _ = 0
mod.AddFont(swappedFs); mod.AddFont(pickedFs)
assert(swappedFs._font[1] == "Fonts\\Expressway.ttf", "game font changed while the option is off")
mod.SetOpt("gameFont", true)
assert(swappedFs._font[1] == "Fonts\\FRIZQT__.TTF" and swappedFs._font[2] == 13, "game font option: swapped text not back to the client's font")
assert(pickedFs._font[1] == "Fonts\\Picked.ttf", "game font option changed a window's own font")
mod.SetOpt("fonts", true)
assert(swappedFs._font[1] == "Fonts\\ARIALN.TTF", "the style's font should win over the game font option")
mod.SetOpt("fonts", false)
mod.SetOpt("gameFont", false)
assert(swappedFs._font[1] == "Fonts\\Expressway.ttf", "game font option off: swapped face not back")
mod.SetOpt("gameFont", true); mod.SetStyle("NONE")
assert(swappedFs._font[1] == "Fonts\\FRIZQT__.TTF", "game font option should work with None")
mod.SetStyle("ELLESMERE"); mod.SetOpt("gameFont", false)
STANDARD_TEXT_FONT = nil; EllesmereUI._clientFontPath = nil
mod.SetOpt("accent", true); mod.SetOpt("fonts", true)

-- None: exactly what MMT set
mod.SetStyle("NONE")
assert(QStyles.Current() == "NONE")
assert(eq(col(winFill), 0.05, 0.05, 0.06, 0.94) and winFill._gradient == nil and eq(winFill._vertex, 1, 1, 1, 1), "None: window fill")
assert(eq(col(btnFill), 0.12, 0.12, 0.12, 1), "None: button fill")
for i, e in ipairs(winEdges) do assert(eq(col(e), 0.22, 0.22, 0.24, 1), "None: edge " .. i) end
assert(top._points[1][4] == 0 and top._points[2][4] == 0 and top._h == 1, "None: edge anchors / thickness")
for _, ring in pairs(rec.rings) do for _, t in ipairs(ring) do assert(not t._shown, "None: extra lines shown") end end
assert(title._font[1] == "Fonts\\FRIZQT__.TTF" and title._font[2] == 16 and title._font[3] == "" and title._shadow[1] == 1, "None: font")
assert(edit._font[2] == 10, "None: edit box font")
assert(eq(col(boxMark), A[1], A[2], A[3], 1) and eq(col(track), 0.18, 0.18, 0.18, 1) and eq(col(thumb), A[1], A[2], A[3], 1), "None: check / slider")
assert(near(dd.valueLabel._tc[1], A[1]), "None: dropdown value")
assert(eq(col(row.sel), A[1], A[2], A[3], 0.18), "None: list row")

-- the settings window: the selected page's bar in the nav list; the background picker owns the base fill while it shows a picture
local w = CreateFrame("Frame", "MMTConfigFrame", UIParent); w:SetSize(880, 620)
w.baseFill = UI.Fill(w, 0.05, 0.05, 0.06, 0.94)
MMT.ApplyBackground(w)
w.tabs = {}
local tab = CreateFrame("Button", nil, w); tab:SetSize(150, 26)
UI.Fill(tab, 1, 1, 1, 0)
local bar = tab:CreateTexture(nil, "ARTWORK"); bar:SetColorTexture(A[1], A[2], A[3], 1); bar:SetWidth(2)
w.tabs[1] = tab
local navThumb = w:CreateTexture(nil, "OVERLAY"); navThumb:SetColorTexture(A[1], A[2], A[3], 0.6); navThumb:SetWidth(2)
MMT.ToggleConfig()
mod.SetStyle("ELVUI")
assert(eq(col(bar), 0.09, 0.52, 0.82, 1), "nav bar not in the accent")
assert(eq(col(navThumb), 0.09, 0.52, 0.82, 0.6), "nav scroll marker not in the accent")
assert(eq(col(w.baseFill), 0.06, 0.06, 0.06, 0.9), "base fill not styled with no background")
MMT.ApplyBackground(w)   -- opening the window again
assert(eq(col(w.baseFill), 0.06, 0.06, 0.06, 0.9), "the background picker's colour stayed over the style")
BGKEY = "WOODS"
MMT.ApplyBackground(w)
assert(eq(col(w.baseFill), 0.05, 0.05, 0.06, 0.4), "the style painted over the background picture's fill")
mod.SetStyle("NONE")
assert(eq(col(w.baseFill), 0.05, 0.05, 0.06, 0.4), "None put MMT's fill over the background picture")
assert(eq(col(bar), A[1], A[2], A[3], 1), "None: nav bar")
BGKEY = "NONE"
-- a nav entry too long for the column (the core's labels have no width): a smaller size until it fits
local tab2 = CreateFrame("Button", nil, w); tab2:SetSize(150, 26)
local navLabel = UI.Label(tab2, "Trade / Mail / Vendor", "GameFontNormal"); navLabel._swPer = 0.55   -- 21 chars: 139 px at 12
local navState = UI.Label(tab2, "")
w.tabs[2] = tab2
MMT.ToggleConfig()
assert(navLabel._font[2] == 11, "nav label not fitted to its entry: " .. tostring(navLabel._font[2]))
mod.SetStyle("ELLESMERE")
assert(navLabel._font[1] == "Fonts\\ARIALN.TTF" and navLabel._font[2] == 11, "nav label with the style's bigger font not fitted: " .. tostring(navLabel._font[1]) .. " " .. tostring(navLabel._font[2]))
navState:SetText("off")
mod.Apply()
assert(navLabel._font[2] == 8, "nav label: the 'off' text not left room (stops at 8)")
navState:SetText(""); navLabel:SetText("Team")
mod.SetStyle("NONE")
assert(navLabel._font[1] == "Fonts\\FRIZQT__.TTF" and navLabel._font[2] == 12, "None: nav label not back to MMT's size")
w.tabs[2] = nil
-- a tiled page built in None (the core's Intro: tiles at -max(22, height + 10)); the style's bigger font made
-- the intro taller than that room (FTL's red line under the Settings tile): a smaller size until it fits
local tpage = CreateFrame("Frame", nil, UIParent); tpage:SetSize(700, 564)
local intro = UI.Label(tpage, "FTL is short for ...")
intro:SetPoint("TOPLEFT", 0, 0); intro:SetWidth(700)
intro._shFn = function(s) return 3 * s._font[2] end   -- three lines
local tile = CreateFrame("Frame", nil, tpage); tile:SetPoint("TOPLEFT", tpage, "TOPLEFT", 0, -40); tile:SetSize(344, 500)   -- 3 x 10 + 10
local other = UI.Label(tpage, "not an intro"); other:SetPoint("TOPLEFT", 0, -200); other:SetWidth(700); other._shFn = intro._shFn
mod.SetStyle("ELLESMERE")
assert(intro._font[2] == 10, "intro under the tiles: not fitted into its room: " .. tostring(intro._font[2]))
assert(other._font[2] == 12, "a label that isn't an intro was shrunk")
tile:ClearAllPoints(); tile:SetPoint("TOPLEFT", tpage, "TOPLEFT", 0, -60)   -- a page built with the style's font: room enough
mod.Apply()
assert(intro._font[2] == 12, "an intro with room enough was shrunk")
mod.SetStyle("NONE")
assert(intro._font[2] == 10, "None: intro not back to MMT's size")

-- the API (Team Inventory's own-skinned bags window): the colours it passes are the originals
local bags = CreateFrame("Frame", "MMTTeamBagsWindow", UIParent); bags:SetSize(500, 400)
local bg = bags:CreateTexture(nil, "BACKGROUND")
local edges = {}
for i = 1, 4 do edges[i] = bags:CreateTexture(nil, "BORDER") end
edges[1]:SetPoint("TOPLEFT"); edges[1]:SetPoint("TOPRIGHT"); edges[1]:SetHeight(1)
QStyles.Paint(bg, 0.05, 0.05, 0.06, 0.94)
QStyles.PaintEdges(bags, edges, 0.22, 0.22, 0.24, 1)
assert(eq(col(bg), 0.05, 0.05, 0.06, 0.94) and eq(col(edges[2]), 0.22, 0.22, 0.24, 1), "API with None")
mod.SetStyle("ELVUI")
assert(eq(col(bg), 0.06, 0.06, 0.06, 0.9) and eq(col(edges[2]), 0, 0, 0, 1), "API with ElvUI")
QStyles.Paint(bg, 0.3, 0.1, 0.1, 1)   -- the player picks a red background in its Look tab: kept
assert(eq(col(bg), 0.3, 0.1, 0.1, 1), "a coloured background from its own settings was styled")
QStyles.Paint(bg, 0.05, 0.05, 0.06, 0.94)
mod.SetStyle("NONE")
assert(eq(col(bg), 0.05, 0.05, 0.06, 0.94), "API back to None")

-- switched off in /mmt: MMT's look; on again: the style
mod.SetStyle("ELLESMERE")
M.enabled = false; M.OnDisable(M)
assert(eq(col(btnFill), 0.12, 0.12, 0.12, 1) and title._font[2] == 16, "module off: not MMT's look")
M.enabled = true; M.OnEnable(M)
assert(eq(col(btnFill), 0.103, 0.095, 0.088, 0.9), "module on again: style not back")

-- straight from ElvUI (no shadow) to None
mod.SetStyle("ELVUI")
assert(title._shadow[1] == 0)
mod.SetStyle("NONE")
assert(title._shadow[1] == 1 and title._shadow[2] == -1, "None after ElvUI: text shadow not back")
mod.SetStyle("ELLESMERE")

-- a font the client can't load: MMT's font stays
local bad = mod.STYLES.ELLESMERE.font
mod.STYLES.ELLESMERE.font = function() return "BAD" end
local late = UI.Label(win, "late")
assert(late._font[1] == "Fonts\\FRIZQT__.TTF" and late._font[2] == 10, "a failed SetFont left a broken font")
mod.STYLES.ELLESMERE.font = bad

-- a problem in a hook never breaks the core's call
local odd = CreateFrame("Frame", nil, win)
function odd:GetRegions() error("boom") end
local t = UI.Fill(odd, 0.05, 0.05, 0.05, 1)
assert(t and eq(col(t), 0.05, 0.05, 0.05, 1), "UI.Fill broke because of the hook")
assert(#DEBUGS > 0, "hook error not reported in debug")

-- text levels, headers, hover, arrows (ElvUI / EllesmereUI)
local column = UI.Column(win, 0, 0, 200)
local head = column:Header("Section")
local hline
for _, r in ipairs({ win:GetRegions() }) do if r._layer == "ARTWORK" and r._color and near(r._color[4], 0.08) then hline = r end end
local plain = UI.Label(win, "plain text")
local grey = UI.Label(win, "grey note"); grey:SetTextColor(0.6, 0.6, 0.6)
local arrow
for _, r in ipairs({ dd:GetRegions() }) do if r._kind == "FontString" and r._text == "v" then arrow = r end end
local close = UI.TextButton(win, "x", function() end, 20)
local navHead = UI.Label(win, "MODULES"); navHead:SetTextColor(A[1], A[2], A[3], 0.8)
mod.SetStyle("ELLESMERE")
assert(head._text == "SECTION" and near(head._tc[4], 0.45), "Ellesmere header: " .. tostring(head._text))
assert(near(plain._tc[4], 0.8) and near(grey._tc[1], 0.6) and near(grey._tc[4], 1), "Ellesmere text levels (a grey note stays grey) " .. table.concat(plain._tc, ",") .. " / " .. table.concat(grey._tc, ","))
assert(near(btn.label._tc[4], 0.7), "Ellesmere button text")
assert(arrow._alpha == 0, "the v is still shown")
local lines = {}
for _, r in ipairs({ dd:GetRegions() }) do if r._kind == "Line" then lines[#lines + 1] = r end end
assert(#lines == 2 and lines[1]._shown, "no chevron")
-- hover: the widget under the mouse
local btnEdge = select(2, btn:GetRegions())
MOUSE = btn; mod.HoverTick()
assert(eq(col(btnEdge), 1, 1, 1, 0.45) and near(btn.label._tc[4], 1), "Ellesmere hover")
MOUSE = nil; mod.HoverTick()
assert(eq(col(btnEdge), 1, 1, 1, 0.25) and near(btn.label._tc[4], 0.7), "Ellesmere hover not undone")
MOUSE = check; mod.HoverTick()
local boxEdge = select(2, box:GetRegions())
assert(eq(col(boxEdge), 1, 1, 1, 0.45), "check box edge on hover")
mod.SetStyle("ELVUI")   -- switching while hovered: the light goes, ElvUI's look comes
assert(eq(col(boxEdge), 0, 0, 0, 1), "hover light left after a switch")
MOUSE = nil; mod.HoverTick()
MOUSE = dd; mod.HoverTick()
local ddEdge = select(2, dd:GetRegions())
assert(eq(col(ddEdge), 0.09, 0.52, 0.82, 1), "ElvUI hover: accent edge")
MOUSE = nil; mod.HoverTick()
assert(eq(col(ddEdge), 0, 0, 0, 1), "ElvUI hover not undone")
assert(head._text == "Section" and near(head._tc[1], 0.09), "ElvUI header in the accent")
assert(near(plain._tc[4], 1), "ElvUI keeps plain text")
-- a tab label the page colours again (selected tab): the style follows at once
btn.label:SetTextColor(A[1], A[2], A[3])
assert(near(btn.label._tc[1], A[1]), "ElvUI has no button text colour: the owner's stays")
mod.SetStyle("ELLESMERE")
btn.label:SetTextColor(A[1], A[2], A[3])
assert(near(btn.label._tc[1], 0.05), "selected tab label not in the style's accent: " .. btn.label._tc[1])
btn.label:SetTextColor(1, 1, 1)
assert(near(btn.label._tc[4], 0.7), "tab label back to the style's button text")

-- Classic: the game's own art (the old button file: no atlases on this stand-in client)
local big = CreateFrame("Frame", nil, UIParent); big:SetSize(500, 400)
local bigFill = UI.Fill(big, 0.05, 0.05, 0.06, 0.94)
UI.Border(big, 0.22, 0.22, 0.24, 1)
local small = CreateFrame("Frame", nil, UIParent); small:SetSize(150, 80)
UI.Fill(small, 0.07, 0.07, 0.08, 0.98)
UI.Border(small, A[1], A[2], A[3], 0.5)
local secure = CreateFrame("Button", nil, UIParent); secure:SetSize(30, 30); secure._protected = true
local side = CreateFrame("Frame", nil, big); side:SetSize(230, 200)   -- Team Inventory's Team panel: beside its window
side:SetPoint("TOPLEFT", big, "TOPRIGHT", 2, 0)
UI.Fill(side, 0.05, 0.05, 0.06, 0.94)
UI.Border(side, 0.22, 0.22, 0.24, 1)
local narrow = CreateFrame("Frame", "MMTTestNarrow", UIParent); narrow:SetSize(290, 500)   -- the ForeverAuras send window
UI.Fill(narrow, 0.05, 0.05, 0.06, 0.96)
UI.Border(narrow, 0.22, 0.24, 0.28, 1)
local graph = CreateFrame("Frame", nil, win); graph:SetSize(800, 210)   -- a big panel inside a page (Statistics' graph)
UI.Fill(graph, 0.05, 0.05, 0.06, 0.9)
UI.Border(graph, 0.22, 0.22, 0.24, 1)
UI.Fill(secure, 0, 0, 0, 0.85)
UI.Border(secure, 0.35, 0.35, 0.35, 1)
mod.SetStyle("CLASSIC")
local function EdgeOf(f) for _, c in ipairs(f._children) do if c._backdrop and c._backdrop.edgeFile and c._shown then return c end end end
assert(big._backdrop and big._backdrop.bgFile:find("UI%-Background%-Rock") and not big._backdrop.edgeFile, "Classic window: no stone background")
local bigEdge = EdgeOf(big)
assert(bigEdge and bigEdge._backdrop.edgeFile:find("UI%-DialogBox%-Border") and bigEdge._backdrop.edgeSize == 32, "Classic window: the carved border isn't on its own frame above")
assert(mod.seen[bigEdge], "the border frame would count as a widget")
assert(near(big._bdColor[1], 0.75), "stone not dimmed")
assert(eq(col(bigFill), 0, 0, 0, 0), "Classic window fill not see-through")
assert(col(select(2, big:GetRegions()))[4] == 0, "Classic window: MMT's edges still shown")
assert(small._backdrop and small._backdrop.bgFile:find("UI%-Tooltip%-Background") and EdgeOf(small) and EdgeOf(small)._backdrop.edgeFile:find("UI%-Tooltip%-Border"), "Classic small panel: thin border")
assert(EdgeOf(small)._points[1][4] == -3 and EdgeOf(small)._points[2][4] == 3, "thin border not outside the panel")
assert(bigEdge._points[1][4] == -10 and bigEdge._points[1][5] == 10, "window border not outside the window")
-- a selected row (accent fill) gets the quest log's glow
local rowSel = UI.Fill(CreateFrame("Button", nil, win), A[1], A[2], A[3], 0.2, "BORDER")
assert(rowSel._file and rowSel._file:find("UI%-QuestTitleHighlight") and rowSel._blend == "ADD", "Classic selected row")
-- a label the window colours blue later (the selected row's text) turns gold at once
local rowText = UI.Label(win, "All auras"); rowText:SetTextColor(A[1], A[2], A[3])
assert(near(rowText._tc[2], 0.82), "a label coloured blue after it was built isn't gold")
assert(type(mod.Describe()) == "table", "describe")
assert(near(small._bdColor[1], 0.09) and near(small._bdColor[3], 0.19), "thin panel not the tooltip blue")
assert(col(select(1, small:GetRegions()))[4] == 0, "thin panel: MMT's black fill still shown")
-- side by side: our modules add QStyles.WindowGap() and place again on QStyles.OnChange
assert(QStyles.WindowGap() == 18, "Classic's window gap")
local changed
QStyles.OnChange(function(key) changed = key end)
mod.SetStyle("ELVUI")
assert(changed == "ELVUI" and QStyles.WindowGap() == 0, "OnChange / gap after a switch")
mod.SetStyle("CLASSIC")
assert(changed == "CLASSIC", "OnChange back to Classic")
-- a window built while Classic is on: Fill first, then Border (the Team Gear window)
local gear = CreateFrame("Frame", "MMTTestGear", UIParent); gear:SetSize(540, 438)
local gearFill = UI.Fill(gear, 0.05, 0.05, 0.06, 0.95)
UI.Border(gear, 0.25, 0.25, 0.25, 1)
assert(col(gearFill)[4] == 0 and gear._backdrop and gear._backdrop.bgFile, "a window built in Classic keeps a black fill over its background")
-- a window sized after it was built (it grows with its content) becomes a dialog then
local late = CreateFrame("Frame", nil, UIParent)
UI.Fill(late, 0.05, 0.05, 0.06, 0.94)
UI.Border(late, 0.22, 0.22, 0.24, 1)
assert(late._backdrop and EdgeOf(late)._backdrop.edgeFile:find("Tooltip"), "unsized frame: thin first")
late:SetSize(600, 400)
assert(not late._backdrop.edgeFile and EdgeOf(late)._backdrop.edgeFile:find("DialogBox"), "resized window didn't become a dialog")
-- widgets built on a window after its border frame are still found
local afterEdge = UI.Button(late, 100, "After", function() end)
assert(mod.roles[afterEdge] == "button", "the border frame hid a new widget from its hook")
-- the background choice, and a file the client doesn't have
mod.SetOpt("classicBg", "MARBLE")
assert(big._backdrop.bgFile:find("Marble"), "marble background")
GetFileIDFromPath = function(p) if p:find("Marble") then return nil end return 1 end
mod.Apply()
assert(big._backdrop.bgFile:find("UI%-DialogBox%-Background"), "missing file: no fallback to the old dialog background")
GetFileIDFromPath = nil
mod.SetOpt("classicBg", "ROCK")
assert(EdgeOf(graph) and EdgeOf(graph)._backdrop.edgeFile:find("Tooltip"), "a panel inside a page got the window border")
assert(EdgeOf(side) and EdgeOf(side)._backdrop.edgeFile:find("DialogBox") and side._backdrop.bgFile:find("Rock"), "a side panel beside its window isn't a window")
-- the border sits outside the window: dragging it moves the window (its own drag scripts: the position is saved)
big:SetMovable(true)
local saved = 0
big:SetScript("OnDragStart", function(self) self:StartMoving() end)
big:SetScript("OnDragStop", function(self) self:StopMovingOrSizing(); saved = saved + 1 end)
mod.Apply()
local function GripsOf(f) local e = EdgeOf(f); local out = {} for _, c in ipairs(e and e._children or {}) do if c._scripts.OnDragStart then out[#out + 1] = c end end return out end
local grips = GripsOf(big)
assert(#grips == 4 and grips[1]._shown and grips[1]._points[1][1] == "BOTTOMLEFT" and grips[1]._points[1][3] == "TOPLEFT", "no drag strips outside the window's edges")
grips[1]._scripts.OnDragStart(grips[1])
assert(big._moving, "dragging the border doesn't move the window")
grips[1]._scripts.OnDragStop(grips[1])
assert(not big._moving and saved == 1, "the window's own OnDragStop (saves the position) didn't run")
-- a side panel: its border moves the window it belongs to
local sideGrips = GripsOf(side)
assert(#sideGrips == 4 and sideGrips[3]._shown, "side panel without drag strips")
sideGrips[3]._scripts.OnDragStart(sideGrips[3])
assert(big._moving, "dragging the side panel's border doesn't move its window")
sideGrips[3]._scripts.OnDragStop(sideGrips[3])
-- a window that can't move: no strips (clicks there go to the world as before)
local fixedGrips = GripsOf(narrow)
assert(#fixedGrips == 4 and not fixedGrips[1]._shown, "drag strips on a window that can't move")
assert(EdgeOf(narrow) and EdgeOf(narrow)._backdrop.edgeFile:find("DialogBox") and EdgeOf(narrow)._backdrop.edgeSize == 24, "a narrow window isn't a window")
assert(EdgeOf(MMTDropdownList) and EdgeOf(MMTDropdownList)._backdrop.edgeFile:find("Tooltip"), "the dropdown list got the window border")
assert(not secure._backdrop and eq(col(select(2, secure:GetRegions())), 0.6, 0.6, 0.6, 1), "a secure frame got a backdrop")
-- buttons: three pieces of the red button file
assert(btnFill._file == "Interface\\Buttons\\UI-Panel-Button-Up" and near(btnFill._coord[1], 0.09375), "Classic button middle: " .. tostring(btnFill._file))
local caps = {}
for _, r in ipairs({ btn:GetRegions() }) do if r._file == "Interface\\Buttons\\UI-Panel-Button-Up" and r ~= btnFill then caps[#caps + 1] = r end end
assert(#caps == 2 and caps[1]._shown and caps[2]._shown, "Classic button: no end pieces")
btn:GetScript("OnMouseDown")(btn)
assert(btnFill._file == "Interface\\Buttons\\UI-Panel-Button-Down", "Classic button not pressed")
btn:GetScript("OnMouseUp")(btn)
assert(btnFill._file == "Interface\\Buttons\\UI-Panel-Button-Up", "Classic button stays pressed")
assert(near(btn.label._tc[1], 1) and near(btn.label._tc[2], 0.82), "Classic button text not gold")
-- the Sync button: the core colours it again on every show (OnShow holds its unhooked Update)
sync:Hide(); sync:Show()
assert(syncFill._file == "Interface\\Buttons\\UI-Panel-Button-Up" and not syncFill._color, "Sync button: the core's colour came back over the red button")
assert(boxMark._file == "Interface\\Buttons\\UI-CheckBox-Check" and select(1, box:GetRegions())._file == "Interface\\Buttons\\UI-CheckBox-Up", "Classic check box")
assert(thumb._file and thumb._file:find("SliderBar%-Button") and thumb._w == 32, "Classic slider knob")
assert(s._backdrop and s._backdrop.edgeFile:find("SliderBar%-Border"), "Classic slider bar")
assert(arrow._alpha == 0 and not lines[1]._shown, "Classic dropdown arrow")
assert(close.label._alpha == 0, "Classic close button")
local function Shown(f, file) local n = 0 for _, r in ipairs({ f:GetRegions() }) do if r._file == file and r._shown then n = n + 1 end end return n end
assert(Shown(edit, "Interface\\Common\\Common-Input-Border") == 3 and not edit._backdrop, "Classic edit box: not the old input box")
assert(Shown(dd, "Interface\\Glues\\CharacterCreate\\CharacterCreate-LabelFrame") == 3, "Classic dropdown: not the old dropdown frame")
assert(col(select(1, dd:GetRegions()))[4] == 0 and col(select(2, dd:GetRegions()))[4] == 0, "Classic dropdown: MMT's box still shown")
assert(area._backdrop and EdgeOf(area) and EdgeOf(area)._backdrop.edgeFile:find("Tooltip"), "Classic text area: thin border")
-- MMT-blue plain labels (the nav list's CORE / MODULES) are gold
assert(near(navHead._tc[1], 1) and near(navHead._tc[2], 0.82) and near(navHead._tc[4], 0.8), "a blue label isn't gold in Classic")
assert(head._text == "Section" and near(head._tc[2], 0.82), "Classic header gold")
-- the modern client's atlases win when it has them
ATLASES["128-RedButton-Left"] = { width = 12, height = 22 }; ATLASES["128-RedButton-Center"] = {}; ATLASES["128-RedButton-Right"] = {}
QS.ResetArtCache()
local b2 = UI.Button(win, 100, "Atlas", function() end)
local b2Fill = select(1, b2:GetRegions())
assert(b2Fill._atlas == "128-RedButton-Center", "atlas not used: " .. tostring(b2Fill._atlas))
ATLASES = {}
QS.ResetArtCache()
-- Modern Blizzard: the client's current art where it has it
NineSliceUtil = { ApplyLayout = function(c, layout) c._layout = layout end }
for _, n in ipairs({ "UI-Frame-Metal-CornerTopLeft", "_UI-Frame-Metal-EdgeTop", "Options_List_Active", "Minimal_SliderBar_Button",
    "Minimal_SliderBar_Left", "Minimal_SliderBar_Right", "_Minimal_SliderBar_Middle", "common-dropdown-a-button", "RedButton-Exit",
    "128-RedButton-Left", "128-RedButton-Center", "128-RedButton-Right" }) do ATLASES[n] = { width = 12, height = 22 } end
QS.ResetArtCache()
mod.SetStyle("MODERN")
assert(QStyles.Current() == "MODERN" and QStyles.WindowGap() == 20, "Modern not current")
local function MetalOf(f) for _, c in ipairs(f._children) do if c._layout and c._shown then return c end end end
local metal = MetalOf(big)
assert(metal and metal._layout.TopLeftCorner.atlas == "UI-Frame-Metal-CornerTopLeft" and metal._points[1][5] == 22 and metal._points[2][4] == 5 and metal._points[2][5] == -9, "Modern window: no metal rim (title band above, bottom / right outside)")
local metalGrips = {}
for _, c in ipairs(metal._children) do if c._scripts.OnDragStart and c._shown then metalGrips[#metalGrips + 1] = c end end
assert(#metalGrips == 4 and metalGrips[1]._h == 26 and metalGrips[2]._h == 15, "Modern: no drag strip over the title band / below the rim")
assert(not EdgeOf(big) and not big._backdrop, "Modern window still has Classic's border / background")
assert(eq(col(bigFill), 0.08, 0.08, 0.09, 0.95), "Modern window: not the dark colour")
assert(col(select(2, big:GetRegions()))[4] == 0, "Modern window: MMT's 1 px edges under the rim")
assert(not EdgeOf(small) and not small._backdrop and eq(col(select(2, small:GetRegions())), 1, 0.82, 0, 0.5), "Modern panel: not dark with a (gold accent) edge")
assert(btnFill._atlas == "128-RedButton-Center", "Modern button: not the red button atlas")
assert(rowSel._atlas == "Options_List_Active", "Modern selected row: " .. tostring(rowSel._atlas))
assert(thumb._atlas == "Minimal_SliderBar_Button" and thumb._w == 20, "Modern slider knob")
local barShown = 0
for _, r in ipairs({ s:GetRegions() }) do if r ~= thumb and r._atlas and r._atlas:find("Minimal_SliderBar") and r._shown then barShown = barShown + 1 end end
assert(barShown == 3 and not s._backdrop, "Modern slider bar")
local arrowTex
for _, r in ipairs({ dd:GetRegions() }) do if r._atlas == "common-dropdown-a-button" and r._shown then arrowTex = r end end
assert(arrowTex and arrow._alpha == 0, "Modern dropdown arrow")
assert(Shown(dd, "Interface\\Glues\\CharacterCreate\\CharacterCreate-LabelFrame") == 0 and not EdgeOf(dd), "Modern dropdown: Classic's frame")
local closeTex
for _, r in ipairs({ close:GetRegions() }) do if r._atlas == "RedButton-Exit" and r._shown then closeTex = r end end
assert(closeTex and close.label._alpha == 0, "Modern close button")
-- a client without the metal rim: the window keeps the colour look (no Classic border either)
ATLASES["UI-Frame-Metal-CornerTopLeft"] = nil
mod.Apply()
assert(not MetalOf(big) and not EdgeOf(big) and col(select(2, big:GetRegions()))[4] == 1, "no metal rim: window not in the colour look")
ATLASES = {}
QS.ResetArtCache()
mod.SetStyle("CLASSIC")

-- None again: no art left
mod.SetStyle("NONE")
assert(not big._backdrop and eq(col(bigFill), 0.05, 0.05, 0.06, 0.94), "None: window backdrop")
assert(eq(col(rowSel), A[1], A[2], A[3], 0.2) and rowSel._blend == "BLEND", "None: selected row")
assert(near(rowText._tc[1], A[1]), "None: blue row text")
assert(eq(col(btnFill), 0.12, 0.12, 0.12, 1) and btnFill._points[1][4] == 0 and near(btnFill._coord[2], 1), "None: button middle")
for _, c in ipairs(caps) do assert(not c._shown, "None: button end pieces") end
assert(eq(col(boxMark), A[1], A[2], A[3], 1) and boxMark._points[1][1] == "TOPLEFT" and #boxMark._points == 2, "None: check mark")
assert(eq(col(thumb), A[1], A[2], A[3], 1) and thumb._w == 8 and thumb._h == 12 and not s._backdrop, "None: slider")
assert(arrow._alpha == 1 and close.label._alpha == 1 and not lines[1]._shown, "None: arrow / close")
assert(head._text == "Section" and near(head._tc[2], 0.82) and eq(col(hline), 1, 1, 1, 0.08), "None: header")
assert(near(btn.label._tc[1], 1) and near(btn.label._tc[4], 1) and near(plain._tc[4], 1) and near(grey._tc[1], 0.6), "None: text colours")
assert(not edit._backdrop and Shown(edit, "Interface\\Common\\Common-Input-Border") == 0, "None: edit box")
assert(Shown(dd, "Interface\\Glues\\CharacterCreate\\CharacterCreate-LabelFrame") == 0, "None: dropdown pieces")
assert(not EdgeOf(big), "None: border frame still shown")
assert(not MetalOf(big), "None: metal rim still shown")
local barLeft = 0
for _, r in ipairs({ s:GetRegions() }) do if r ~= thumb and r._atlas and r._atlas:find("Minimal_SliderBar") and r._shown then barLeft = barLeft + 1 end end
assert(barLeft == 0, "None: Modern's slider bar still shown")
assert(near(navHead._tc[1], A[1]), "None: blue label")

-- EllesmereUI / ElvUI loaded: their style is offered once, only while no style was ever picked
local saved = {}
for k, v in pairs(M.store) do saved[k] = v end
for k in pairs(saved) do M.store[k] = nil end
local loaded = { EllesmereUI = true, ElvUI = true }
C_AddOns = { IsAddOnLoaded = function(n) return loaded[n] end }
MMTConfirmFrame:Hide()
mod.OfferStyle()
assert(MMTConfirmFrame:IsShown() and MMTConfirmFrame.text._text:find("EllesmereUI is installed"), "EllesmereUI's style not offered")
MMTConfirmFrame.accept:GetScript("OnClick")(MMTConfirmFrame.accept)
assert(M.store.style == "ELLESMERE" and QStyles.Current() == "ELLESMERE", "accepting didn't switch the style")
MMTConfirmFrame:Hide()
mod.OfferStyle()
assert(not MMTConfirmFrame:IsShown(), "asked again although a style is picked")
M.store.style = nil   -- ElvUI is offered next time (EllesmereUI was asked already); "No thanks" = still nothing picked
mod.OfferStyle()
assert(MMTConfirmFrame:IsShown() and MMTConfirmFrame.text._text:find("ElvUI is installed"), "ElvUI's style not offered after EllesmereUI's")
MMTConfirmFrame.cancel:GetScript("OnClick")(MMTConfirmFrame.cancel)
assert(M.store.style == nil and QStyles.Current() == "NONE", "No thanks changed the style")
mod.OfferStyle()
assert(not MMTConfirmFrame:IsShown(), "asked a second time for the same addon")
loaded = {}
C_AddOns = nil
for k in pairs(M.store) do M.store[k] = nil end
for k, v in pairs(saved) do M.store[k] = v end
mod.Apply()

-- the settings page (real Column / widgets), then reset to defaults: back to None, options on
local page = CreateFrame("Frame", nil, UIParent); page:SetSize(518, 564); page.widgets = {}
M.Page(M, page)
for _, wd in ipairs(page.widgets) do wd.Refresh() end
page.OnRefresh()
assert(#CONFIRMS == 1, "no reset button")
mod.SetOpt("fonts", false)
CONFIRMS[1]()
assert(M.store.style == nil and mod.Opt("style") == "NONE" and mod.Opt("fonts") == true, "reset")
assert(eq(col(btnFill), 0.12, 0.12, 0.12, 1), "reset: look not back to MMT's")
local lines = {}
M.Report(M, function(l) lines[#lines + 1] = l end)
-- Sync to team (0.4.0): the account's look travels in M.db.look and becomes the receiver's look
do
  local function copy(t) if type(t) ~= "table" then return t end local r = {} for k, v in pairs(t) do r[k] = copy(v) end return r end
  local keepStore, keepDb = M.store, M.db
  M.store, M.db = { style = "CLASSIC", fonts = false, classicBg = "MARBLE", offered = { ElvUI = true } }, copy(M.defaults)
  local sent = M:SyncData()
  if not (sent.look and sent.look.style == "CLASSIC" and sent.look.fonts == false and sent.look.classicBg == "MARBLE") then fail("look not in the sync") end
  if sent.look.offered then fail("the style offers travelled") end
  -- the receiver: another account, its own look; the core replaces M.db, runs OnProfileChanged, then OnSyncReceived
  M.store, M.db = { style = "ELVUI", offered = { EllesmereUI = true } }, sent
  M.OnProfileChanged(M)
  M.OnSyncReceived(M, "Anna-Smith")
  if M.store.style ~= "CLASSIC" or M.store.fonts ~= false or M.store.classicBg ~= "MARBLE" then fail("synced look not taken: " .. tostring(M.store.style)) end
  if not (M.store.offered and M.store.offered.EllesmereUI) then fail("the receiver's own offers were lost") end
  -- a style this client doesn't know is skipped
  M.db = { look = { style = "MADEUP", accent = false } }
  M.OnSyncReceived(M, "Anna-Smith")
  if M.store.style ~= "CLASSIC" or M.store.accent ~= false then fail("unknown style taken / known key skipped") end
  M.store, M.db = keepStore, keepDb
  mod.Apply()
  lines[#lines + 1] = "sync ok"
end
-- the core's tiles and tab strips (MMT 1.0.0): title / tab text, the line and the bar take the style's accent
do
  local keepAfter = C_Timer.After
  C_Timer.After = function(_, fn) fn() end
  mod.SetStyle("ELVUI"); mod.SetOpt("accent", true)
  local ar, ag, ab = mod.STYLES.ELVUI.accent()
  local A = UI.ACCENT
  local tile = CreateFrame("Frame", nil, UIParent)
  local title = UI.Label(tile, "Tile title", "GameFontNormalLarge")
  title:SetTextColor(A[1], A[2], A[3])
  local line = tile:CreateTexture(nil, "ARTWORK"); line:SetColorTexture(A[1], A[2], A[3], 0.35); line:SetHeight(1)
  tile.title = title
  mod.TileBits(tile, title)
  assert(near(title._tc[1], ar) and near(title._tc[3], ab), "tile title not in the style's accent")
  assert(near(line._color[1], ar) and near(line._color[4], 0.35), "tile line not in the style's accent")
  local tab = CreateFrame("Button", nil, UIParent)
  tab.label = UI.Label(tab, "Tab", "GameFontNormal")
  tab.label:SetTextColor(0.7, 0.7, 0.7)
  tab.bar = tab:CreateTexture(nil, "OVERLAY"); tab.bar:SetColorTexture(A[1], A[2], A[3], 0.9)
  mod.TileBits(tab, tab.label)
  assert(near(tab.label._tc[1], 0.7) and near(tab.label._tc[3], 0.7), "an unselected tab isn't grey")
  assert(near(tab.bar._color[1], ar) and near(tab.bar._color[4], 0.9), "tab bar not in the style's accent")
  tab.label:SetTextColor(A[1], A[2], A[3])   -- selected
  assert(near(tab.label._tc[1], ar) and near(tab.label._tc[3], ab), "selected tab not in the style's accent")
  mod.SetStyle("NONE")
  assert(near(title._tc[1], A[1]) and near(line._color[1], A[1]) and near(tab.bar._color[1], A[1]), "None: MMT's accent not back")
  C_Timer.After = keepAfter
  lines[#lines + 1] = "tiles ok"
end
-- RestedXP's guide window: our theme while styled, its own back on None
do
  local function Fr(kids)
    local f = { _kids = kids or {}, _alpha = 1 }
    function f:GetChildren() return unpack(self._kids) end
    function f:SetBackdrop(d) self._bd = d end
    function f:GetBackdrop() return self._bd end
    function f:SetBackdropBorderColor(r, g, b, a) self._edge = { r, g, b, a } end
    return f
  end
  local banner = { SetAlpha = function(self, a) self._a = a end }
  local step = Fr()
  local name = Fr(); name.bg = banner
  local F = Fr({ name, step })
  F.GuideName = name
  F.backdrop = { edge = { bgFile = "W", edgeFile = "rxp-borders", edgeSize = 8, insets = { left = 4 } },
                 guideName = { edgeFile = "rxp-borders", edgeSize = 8 }, bottom = { bgFile = "W" } }
  local own = { name = "RXP Blue", background = { 0, 0, 0.1, 1 }, font = "own.ttf", textColor = { 1, 1, 1 } }
  local A = { RXPFrame = F, settings = { profile = {} } }
  function A:LoadActiveTheme() F.backdrop.edge.edgeFile = "rxp-borders"; self.activeTheme = own; self.font = own.font end
  function F:UpdateVisuals() step:SetBackdrop(F.backdrop.edge); name:SetBackdrop(F.backdrop.guideName) end
  function A.RenderFrame() A:LoadActiveTheme(); A.colors = A.activeTheme; F:UpdateVisuals() end
  function A.SetStep() end
  RXP = A
  A:LoadActiveTheme()
  mod.SetStyle("ELVUI")
  assert(A.activeTheme ~= own and A.activeTheme.background[1] < 0.1, "RestedXP: not our theme")
  assert(F.backdrop.edge.edgeSize == 1 and F.backdrop.edge.edgeFile:find("WHITE8X8"), "RestedXP: edges not flat")
  assert(step._edge and step._edge[1] == 0 and step._edge[4] == 1, "RestedXP: step edge not the style's")
  assert(banner._a == 0, "RestedXP: banner not hidden")
  mod.SetStyle("NONE")
  assert(A.activeTheme == own and F.backdrop.edge.edgeSize == 8 and F.backdrop.edge.insets.left == 4, "RestedXP: own look not back")
  assert(banner._a == 1 and step._edge[1] == 1, "RestedXP: banner / edges not back")
  mod.SetStyle("CLASSIC")
  assert(F.backdrop.edge.edgeSize == 12, "RestedXP: classic border missing")
  mod.SetStyle("NONE")
  -- the live tracker in the meter look: the damage meter's colours (HUF's meter here)
  MMT.modules = MMT.modules or {}
  local keepStats = MMT.modules.Statistics
  MMT.modules.Statistics = { db = { liveLook = "METER" } }
  HUF = { db = { damageMeter = { bgColor = { r = 0.2, g = 0.2, b = 0.2 }, bgAlpha = 0.7, titleColor = { r = 0.3, g = 0.3, b = 0.3 } } } }
  name._bd = F.backdrop.guideName
  function name:SetBackdropColor(r, g, b, a) self._bg = { r, g, b, a } end
  mod.SetStyle("ELVUI")
  assert(near(A.activeTheme.background[1], 0.2) and near(A.activeTheme.background[4], 0.7), "RestedXP: not the meter's background")
  assert(A.activeTheme.bottomFrameBG[4] < 0.1, "RestedXP: list rows still a dark layer")
  assert(name._bg and near(name._bg[1], 0.3), "RestedXP: title bar not the meter's header colour")
  assert(near(step._edge[1], 0.15), "RestedXP: edge not the meter's")
  mod.SetStyle("NONE")
  MMT.modules.Statistics, HUF = keepStats, nil
  RXP = nil
  lines[#lines + 1] = "restedxp ok"
end
return "ok: " .. table.concat(lines, " | ")
'''

lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute(STUBS)
# the core: beside the modules (an AddOns folder), else the MMT-src clone (this repo lives in D:\Games\MMT-modules)
widgets = os.path.join("MMT", "Widgets.lua")
if not os.path.exists(widgets):
    widgets = os.path.join(os.environ.get("MMT_SRC", r"D:\Games\MMT-src"), "MMT", "Widgets.lua")
if not os.path.exists(widgets):
    print("MMT/Widgets.lua not found (no MMT core here or in MMT_SRC): skipped")
    sys.exit(0)
lua.eval('function(src, name) assert(loadstring(src, name))("MMT", ns) end')(open(widgets, encoding="utf-8").read(), "MMT/Widgets.lua")
lua.execute(MODULE)
folder = "MMT_qStyles"
toc = [l.strip() for l in open(os.path.join(folder, folder + ".toc"), encoding="utf-8") if l.strip().endswith(".lua")]
mod = lua.eval("{}")
lua.globals().QS = mod
for f in toc:
    lua.eval('function(src, name, m) assert(loadstring(src, name))("MMT_qStyles", m) end')(
        open(os.path.join(folder, f), encoding="utf-8").read(), folder + "/" + f, mod)
print(lua.execute(TESTS))
