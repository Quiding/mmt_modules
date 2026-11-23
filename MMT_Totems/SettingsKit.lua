-- Settings helpers shared by MMT_Cooldowns and MMT_Buffs (they ship the same
-- copy of this file: KEEP BOTH IDENTICAL):
--   mod.Tabs(page, { {id, text, icon}, ... } [, opts]) -> panels[id]   tab strip like /mmt > Help
--                                          (opts.key: remembers its own choice - sub-tabs inside a tab;
--                                          opts.bottom: room below the panels, default 50; sub-tabs 0)
--   mod.TileStack(parent, x, y, w, { {title, icon, build(col, tile)}, ... }) -> y below   MMT 1.0.0 tiles, stacked
--   mod.ShareBar(page, status)             bottom bar on every tab: Import / Export,
--                                          Reset to defaults, the core's "Sync to team"
--   mod.ResetSettings()                    every setting of the module back to its default
--   mod.TAB_KEYS = { [tab id or "tab.sub"] = { M.db keys } }  (optional): the share bar's reset becomes
--                                          "Reset..." = this tab's settings or everything; mod.ResetKeys(keys)
--   mod.LookIconSizes / LookWindowSizes(col, Opt), LookText(col, Opt, apply, timer)
--   mod.LookBackground / LookRows(col, Opt, apply)   look options for tiles: background + border, member rows
--   mod.DragReorder(list, getData, moved)  drag the rows of a ConfigHelpers.List to reorder its data
--   mod.DragGrip(row)                      -> the dotted handle at a draggable row's left edge
--   mod.MoveTab(frame, opts)               -> the move tab above a movable window's top-left corner
-- Opt(key) returns getter, setter for M.db[key]; apply() redraws.

local ADDON, mod = ...
local MMT = MMT

local current = {}   -- [mod or opts.key] = selected tab id (kept while the game runs)
local tabText = {}   -- [tab id] = its button text
local BOTTOM = 50    -- room below the tabs' panels: status line + share bar

-- list = { { id, text, icon [, blocked = function() return why | nil end] }, ... }: the core's tab strip look
-- (MMT 1.0.0 ConfigHelpers.TabStrip: an icon per tab, the chosen one in the accent colour and underlined);
-- icon = a file name in Interface\Icons (default a gear). A blocked tab is greyed, can't be opened and says
-- why in its tooltip (e.g. the addon it needs is missing)
local TAB_H = 26

-- an icon: a file name in Interface\Icons, or a whole path / file ID (an addon's own logo)
local function IconPath(i)
    if type(i) == "number" or (type(i) == "string" and i:find("[\\/]")) then return i, true end
    return "Interface\\Icons\\" .. (i or "INV_Misc_Gear_01"), false
end
mod.IconPath = IconPath
function mod.Tabs(page, list, opts)
    local UI = MMT.UI
    local A = UI.ACCENT
    local id0 = opts and opts.key or mod
    local bottom = opts and opts.bottom or BOTTOM
    local W = MMT.ConfigHelpers.PAGE_W
    local panels, buttons = {}, {}
    -- more than 6 tabs: two rows (opts.perRow sets how many per row), so their names stay readable
    local perRow = opts and opts.perRow or (#list > 6 and math.ceil(#list / 2) or #list)
    local rows = math.ceil(#list / perRow)
    local bw = math.floor((W - 6 * (perRow - 1)) / perRow)
    local function Blocked(t) return t.blocked and t.blocked() or nil end
    local function Show(id)
        current[id0] = id
        for k, p in pairs(panels) do p:SetShown(k == id) end
        for _, t in ipairs(list) do
            local b = buttons[t[1]]
            local on = t[1] == id
            if Blocked(t) then b.label:SetTextColor(0.35, 0.35, 0.35)
            elseif on then b.label:SetTextColor(A[1], A[2], A[3])
            else b.label:SetTextColor(0.7, 0.7, 0.7) end
            b.bar:SetShown(on)
            if b.icon.SetDesaturated then b.icon:SetDesaturated(Blocked(t) and true or false) end
        end
    end
    local line = page:CreateTexture(nil, "ARTWORK")
    line:SetColorTexture(1, 1, 1, 0.08)
    line:SetHeight(1)
    line:SetPoint("TOPLEFT", 0, -TAB_H * rows)
    line:SetPoint("TOPRIGHT", 0, -TAB_H * rows)
    for i, t in ipairs(list) do
        tabText[t[1]] = t[2]
        local b = CreateFrame("Button", nil, page)
        b:SetSize(bw, TAB_H)
        b:SetPoint("TOPLEFT", ((i - 1) % perRow) * (bw + 6), -math.floor((i - 1) / perRow) * TAB_H)
        local hl = b:CreateTexture(nil, "HIGHLIGHT")
        hl:SetAllPoints(); hl:SetColorTexture(1, 1, 1, 0.04)
        local icon = b:CreateTexture(nil, "ARTWORK")
        icon:SetSize(16, 16)
        icon:SetPoint("LEFT", 6, 0)
        local path, whole = IconPath(t[3] or t.icon)
        icon:SetTexture(path)
        if whole then icon:SetTexCoord(0, 1, 0, 1) else icon:SetTexCoord(0.08, 0.92, 0.08, 0.92) end
        b.icon = icon
        b.label = UI.Label(b, t[2], "GameFontNormal")
        b.label:SetPoint("LEFT", icon, "RIGHT", 6, 0)
        b.label:SetPoint("RIGHT", -4, 0)
        b.label:SetJustifyH("LEFT")
        b.label:SetWordWrap(false)
        b.bar = b:CreateTexture(nil, "OVERLAY")
        b.bar:SetColorTexture(A[1], A[2], A[3], 0.9)
        b.bar:SetHeight(2)
        b.bar:SetPoint("BOTTOMLEFT"); b.bar:SetPoint("BOTTOMRIGHT")
        b:SetScript("OnClick", function() if not Blocked(t) then Show(t[1]) end end)
        if t.blocked then
            b:HookScript("OnEnter", function(self)
                local why = Blocked(t)
                if not why then return end
                GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
                GameTooltip:SetText(t[2])
                GameTooltip:AddLine(why, 1, 0.35, 0.35, true)
                GameTooltip:Show()
            end)
            b:HookScript("OnLeave", function() GameTooltip:Hide() end)
        end
        buttons[t[1]] = b
        local p = CreateFrame("Frame", nil, page)
        p:SetPoint("TOPLEFT", 0, -(TAB_H * rows + 8))
        p:SetSize(W, math.max(100, (page:GetHeight() or 560) - (TAB_H * rows + 8) - bottom))
        p.mmtTab = { label = t[2], show = function() if not Blocked(t) then Show(t[1]) end end }   -- MMT's settings search opens it
        panels[t[1]] = p
    end
    local function First()
        for _, t in ipairs(list) do if not Blocked(t) then return t[1] end end
    end
    -- opts.first: every time the page is opened again, it starts on the first tab
    if opts and opts.first and page.HookScript then
        page:HookScript("OnShow", function() Show(First() or list[1][1]) end)
    end
    -- the tab shown last, else the first one that isn't blocked
    local start = current[id0] and panels[current[id0]] and current[id0]
    for _, t in ipairs(list) do
        if t[1] == start and Blocked(t) then start = nil end
    end
    if not start then start = First() end
    Show(start or list[1][1])
    return panels
end

-- MMT 1.0.0's tiles, stacked: items = { { title, icon, function(col, tile) ... end }, ... } (icon = a file name
-- in Interface\Icons); each tile is as tall as what its function put in the column (widgets made on the tile,
-- not the panel). Returns the y below the last tile. Two stacks side by side: x = 0 and H.TILE_W + H.TILE_GAP.
function mod.TileStack(parent, x, y, w, items)
    local H = MMT.ConfigHelpers
    for _, it in ipairs(items) do
        local t, col = H.Tile(parent, x, y, w, 200, it[1], (IconPath(it[2])))
        it[3](col, t)
        local h = -(tonumber(col.y) or -190) + 10
        t:SetHeight(h)
        y = y - h - 8
    end
    return y
end

-- the share bar at the bottom of the page, like the tab buttons at the top:
-- Import / Export in the bottom left; the core puts its "Sync to team"
-- button (sync = true in NewModule) in the bottom right after M.Page
function mod.ShareBar(page, status)
    local UI = MMT.UI
    local W = MMT.ConfigHelpers.PAGE_W
    local ie = UI.Button(page, 176, "Import / Export...", function() mod.OpenTransfer() end)
    ie:SetPoint("BOTTOMLEFT", 0, 2)
    UI.Tooltip(ie, "Import / Export", "Choose parts and copy them as a text string, or paste one to take it over.")
    local reset
    if mod.TAB_KEYS then
        -- this tab (or sub-tab) only, or everything; asked once more before it happens
        reset = UI.Button(page, 150, "Reset...", function(self)
            local id, name = mod.CurrentTab()
            local items = {}
            if mod.TAB_KEYS[id] then items[#items + 1] = { value = "TAB", text = "This tab: " .. name } end
            items[#items + 1] = { value = "ALL", text = "Everything (all tabs)" }
            UI.OpenList(self, items, nil, function(v)
                local text = v == "TAB" and ("Reset the settings of " .. name .. " to their defaults?")
                    or ("Reset every setting of " .. mod.M.title .. " (all tabs, lists, window position) to its default?")
                UI.Confirm(text, "Reset", function()
                    if v == "TAB" then
                        mod.ResetKeys(mod.TAB_KEYS[id])
                        status.Show_(name .. " is back to its defaults.")
                    else
                        mod.ResetSettings()
                        status.Show_("Every setting is back to its default.")
                    end
                end, "Cancel")
            end)
        end)
        UI.Tooltip(reset, "Reset to defaults", "The settings of the tab you are on (a Look sub-tab: just that one), or every setting of this module.")
    else
        reset = MMT.ConfigHelpers.ConfirmButton(page, 150, "Reset to defaults", function()
            mod.ResetSettings()
            status.Show_("Every setting is back to its default.")
        end)
        UI.Tooltip(reset, "Reset to defaults", "Puts every setting of this module (all tabs, lists, window position) back to the default of a new profile. Click twice.")
    end
    reset:SetPoint("LEFT", ie, "RIGHT", 8, 0)
    status:ClearAllPoints()
    status:SetPoint("BOTTOMLEFT", 0, 32)
    status:SetWidth(W)
    return ie
end

-- the tab shown now: "look.timer" for a sub-tab (its tabs were made with opts.key = the tab's id), and its name
function mod.CurrentTab()
    local t = current[mod]
    local sub = t and current[t]
    if sub then return t .. "." .. sub, (tabText[t] or t) .. ": " .. (tabText[sub] or sub) end
    return t, tabText[t] or tostring(t)
end

-- some settings back to their defaults (missing in the defaults = cleared, e.g. font)
function mod.ResetKeys(keys)
    local M = mod.M
    for _, k in ipairs(keys) do
        local v = M.defaults and M.defaults[k]
        M.db[k] = v ~= nil and MMT.CopyTable(v) or nil
    end
    if mod.AfterReset then mod.AfterReset(keys) end   -- settings shared with another module (Stance.lua)
    if M.OnProfileChanged then M.OnProfileChanged(M) end
    if MMT.RefreshConfig then MMT.RefreshConfig() end
end

-- every setting back to the default (the same table, so the core's profile keeps it)
-- takenFrom stays: without it Cooldown / Buff Timers' OnProfileChanged took the old module's settings over again
function mod.ResetSettings()
    local M = mod.M
    local taken = M.db.takenFrom
    for k in pairs(M.db) do M.db[k] = nil end
    for k, v in pairs(M.defaults or {}) do M.db[k] = MMT.CopyTable(v) end
    M.db.takenFrom = taken
    if mod.AfterReset then mod.AfterReset(nil) end   -- nil = everything
    if M.OnProfileChanged then M.OnProfileChanged(M) end
    if MMT.RefreshConfig then MMT.RefreshConfig() end
    MMT.Print("%s: settings reset to defaults.", M.title)
end

-- shift-clicking a spell (spellbook, chat link) while box has focus puts the
-- link into it. This client sends links through ChatFrameUtil.InsertLink (the
-- old ChatEdit_InsertLink is only a fallback), so hook whichever exists, once.
local spellBoxes, spellHooked = {}, false
local function OnInsertLink(link)
    if type(link) ~= "string" or not link:find("|Hspell:", 1, true) then return end
    for box, onLink in pairs(spellBoxes) do
        if box:IsVisible() and box:HasFocus() then
            box:SetText(link)
            if box.UpdatePlaceholder then box:UpdatePlaceholder() end
            if onLink then onLink(link, box) end
            return
        end
    end
end
function mod.AcceptSpellLinks(box, onLink)
    spellBoxes[box] = onLink or false
    if spellHooked then return end
    spellHooked = true
    if ChatFrameUtil and ChatFrameUtil.InsertLink then hooksecurefunc(ChatFrameUtil, "InsertLink", OnInsertLink)
    elseif ChatEdit_InsertLink then hooksecurefunc("ChatEdit_InsertLink", OnInsertLink) end
end

-- preset picker for the list editor: a dropdown + Add to list / Replace list (no header: put it in a tile).
-- listKey() = the list being edited, id(e) tells entries apart, changed() redraws
function mod.PresetBox(col, parent, listKey, id, changed, status)
    local UI, H = MMT.UI, MMT.ConfigHelpers
    local COL_W = tonumber(col.width) or H.COL_W   -- a tile's column is narrower
    local chosen, chosenFor
    local function Current()
        if chosenFor ~= listKey() or not chosen then chosen, chosenFor = mod.DefaultPreset(listKey()), listKey() end
        return chosen
    end
    col:Cycle("Preset", function() return mod.PresetChoices(listKey()) end, Current,
        function(v) chosen, chosenFor = v, listKey() end)
    local half = (COL_W - 8) / 2
    local add = UI.Button(parent, half, "Add to list", function()
        local p = mod.PresetByKey(Current())
        if not p then return end
        local n = mod.ApplyPreset(listKey(), p.key, false, id)
        status.Show_(n > 0 and ("Added %d entries from \"%s\"."):format(n, p.name) or "The list already has every entry of that preset.")
        changed()
    end)
    UI.Tooltip(add, "Add to list", "Adds the preset's entries this list doesn't have yet (on or off as in the preset). Your own entries stay.")
    col:Add(add, 0)
    local replace = H.ConfirmButton(parent, half, "Replace list", function()
        local p = mod.PresetByKey(Current())
        if not p then return end
        mod.ApplyPreset(listKey(), p.key, true, id)
        status.Show_(("The list is now \"%s\"."):format(p.name))
        changed()
    end)
    replace:SetPoint("LEFT", add, "RIGHT", 8, 0)
    col:Space(UI.ROW + 2)
end

-- texture choices from LibSharedMedia (brought by other addons), plus a plain one
function mod.MediaChoices(kind, plainValue, plainText)
    local t = { { value = plainValue, text = plainText } }
    local LSM = LibStub and LibStub("LibSharedMedia-3.0", true)
    if LSM then
        for _, name in ipairs(LSM:List(kind)) do
            if name ~= "None" then t[#t + 1] = { value = name, text = name } end
        end
    end
    return t
end

local function FontChoices()
    local t = { { value = "", text = "Game font" } }
    for _, f in ipairs(MMT.fonts or {}) do t[#t + 1] = { value = f.name, text = f.name } end
    return t
end

-- a colour setting through Opt (getter, setter that applies), so the Look pieces work on any settings table
local function Color(col, text, Opt, key)
    local g, s = Opt(key)
    col:Color(text, g, function(c) s({ r = c.r, g = c.g, b = c.b }) end)
end

-- the pieces of the Look tab (column `col`), for modules that place them on sub-tabs
function mod.LookIconSizes(col, Opt)   -- icon size, zoom, spacing
    local gi, si = Opt("iconSize")
    col:Slider("Icon size", 16, 64, 1, gi, si)
    local gz, sz = Opt("iconZoom")
    col:Slider("Icon zoom", 0, 30, 1, function() return gz() or 8 end, sz, "%d%%")
    local gsp, ssp = Opt("spacing")
    col:Slider("Icon spacing", 0, 20, 1, gsp, ssp)
end

function mod.LookWindowSizes(col, Opt)   -- scale, row spacing
    local gs, ss = Opt("scale")
    col:Slider("Scale", 0.5, 2, 0.05, gs, ss, "%.2f")
    local grg, srg = Opt("rowGap")
    col:Slider("Row spacing", 0, 30, 1, grg, srg)
end

function mod.LookText(col, Opt, apply, timer)   -- font, [timer size / colour], name size
    local gf, sf = Opt("font")
    col:Cycle("Font", FontChoices, function() return gf() or "" end, function(v) sf((v ~= "") and v or nil) end)
    if timer then
        local gt, st = Opt("timerSize")
        col:Slider("Timer size", 8, 32, 1, gt, st)
        Color(col, "Timer colour", Opt, "timerColor")
    end
    local gn, sn = Opt("nameSize")
    col:Slider("Name size", 8, 20, 1, gn, sn)
end

-- MMT 1.0.0's tiles: background and border in one tile, member rows in another
function mod.LookBackground(col, Opt, apply)
    col:Cycle("Background", function() return mod.MediaChoices("background", "FLAT", "Flat") end, Opt("bgTexture"))
    Color(col, "Background colour", Opt, "bgColor")
    local gti, sti = Opt("bgTint")
    col:Slider("Colour strength", 0, 1, 0.05, gti, sti, "%.2f")
    local gb, sb = Opt("bgAlpha")
    col:Slider("Background opacity", 0, 1, 0.05, gb, sb, "%.2f")
    col:Cycle("Border", function() return mod.MediaChoices("border", "NONE", "None") end, Opt("borderTexture"))
    Color(col, "Border colour", Opt, "borderColor")
    local gz, sz = Opt("borderSize")
    col:Slider("Border size", 4, 32, 1, gz, sz)
end

function mod.LookRows(col, Opt, apply)
    Color(col, "Row background", Opt, "rowColor")
    local gr, sr = Opt("rowAlpha")
    col:Slider("Row opacity", 0, 1, 0.05, gr, sr, "%.2f")
end

-- The move tab (like MMT's XP window): a small tab above the top-left corner of a movable
-- window, shown while it can be moved and the mouse is over the window (or opts.always());
-- dragging it runs the window's own move code. opts = { locked = fn -> true when it can't
-- move, start = fn, stop = fn, always = fn (optional), tip = text (optional) }.
-- Load this file before the windows that use it.
function mod.MoveTab(frame, opts)
    local A = MMT.UI and type(MMT.UI.ACCENT) == "table" and MMT.UI.ACCENT or { 0.31, 0.70, 1.00 }
    local tab = CreateFrame("Frame", nil, frame)
    tab:SetSize(40, 12)
    tab:SetPoint("BOTTOMLEFT", frame, "TOPLEFT", 0, 0)
    tab:SetFrameLevel(frame:GetFrameLevel() + 10)
    local bg = tab:CreateTexture(nil, "BACKGROUND")
    bg:SetAllPoints()
    bg:SetColorTexture(0, 0, 0, 0.6)
    local line = tab:CreateTexture(nil, "BORDER")
    line:SetPoint("TOPLEFT"); line:SetPoint("TOPRIGHT")
    line:SetHeight(1)
    line:SetColorTexture(A[1], A[2], A[3], 0.8)
    for c = 0, 4 do
        for r = 0, 1 do
            local d = tab:CreateTexture(nil, "ARTWORK")
            d:SetSize(2, 2)
            d:SetPoint("CENTER", (c - 2) * 5, r == 0 and 2 or -2)
            d:SetColorTexture(1, 1, 1, 0.8)
        end
    end
    local moving = false
    tab:EnableMouse(true)
    tab:RegisterForDrag("LeftButton")
    tab:SetScript("OnDragStart", function()
        if opts.locked() then return end
        moving = true
        opts.start()
    end)
    tab:SetScript("OnDragStop", function()
        if not moving then return end
        moving = false
        opts.stop()
    end)
    tab:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_TOP")
        GameTooltip:SetText("Drag to move")
        GameTooltip:AddLine(opts.tip or "Lock its position in its settings.", 1, 1, 1, true)
        GameTooltip:Show()
    end)
    tab:SetScript("OnLeave", function() GameTooltip:Hide() end)
    tab:Hide()
    -- HUF's unlock mode (HUF loaded): every window with a move tab gets a box
    -- there too. HUF puts the window where it's dropped; the window's own
    -- start / stop then store the place (a locked window: no box, as here).
    mod.moveTabs = (mod.moveTabs or 0) + 1
    local n = mod.moveTabs
    local short = tostring(ADDON):gsub("^MMT_", "")
    if MMT and MMT.OnLogin then
        local function Register()
            if not MMT.HUFMover then return end
            -- right-click on the box: the module's settings page
            MMT.HUFMover(short .. ":" .. n, (opts.label or short) .. (n > 1 and (" " .. n) or ""), frame,
                function() opts.start() opts.stop() end,
                function() return not opts.locked() end, (mod.M and mod.M.name) or short)
        end
        -- a tab made after login (e.g. a bar shown later): at once
        if MMT.ready then Register() else MMT.OnLogin(Register) end
    end
    -- shown or not, checked a few times a second while the window is shown
    local wait = 0
    frame:HookScript("OnUpdate", function(_, elapsed)
        wait = wait + elapsed
        if wait < 0.15 then return end
        wait = 0
        local want = moving or (not opts.locked() and ((opts.always and opts.always())
            or frame:IsMouseOver(14, 0, 0, 0) or tab:IsMouseOver()))
        tab:SetShown(want and true or false)
    end)
    return tab
end

-- Moves data[from] so it ends up before what is now data[slot] (slot = 1 .. #data + 1).
-- Returns its new index, or nil when nothing moves.
function mod.MoveEntry(data, from, slot)
    if not data[from] or slot == from or slot == from + 1 or slot < 1 or slot > #data + 1 then return end
    local e = table.remove(data, from)
    local to = (slot > from) and slot - 1 or slot
    table.insert(data, to, e)
    return to
end

-- The dotted handle (2 x 3 dots, 6 x 10 px) at the left edge of a draggable row: anchor the row's
-- content to its right. DragReorder lights it while the cursor is on the row.
local GRIP_DIM, GRIP_LIT = 0.35, 0.9
function mod.DragGrip(row)
    local g = CreateFrame("Frame", nil, row)
    g:SetSize(6, 10)
    g:SetPoint("LEFT", 3, 0)
    g.dots = {}
    for c = 0, 1 do
        for r = 0, 2 do
            local d = g:CreateTexture(nil, "ARTWORK")
            d:SetSize(2, 2)
            d:SetPoint("TOPLEFT", c * 4, -r * 4)
            d:SetColorTexture(1, 1, 1, GRIP_DIM)
            g.dots[#g.dots + 1] = d
        end
    end
    row.grip = g
    return g
end

local function LightGrip(row, on)
    if not row.grip then return end
    for _, d in ipairs(row.grip.dots) do d:SetColorTexture(1, 1, 1, on and GRIP_LIT or GRIP_DIM) end
end

-- Drag to reorder the rows of an MMT.ConfigHelpers.List (fixed row pool + mouse-wheel offset).
-- Rows need row.index (their data index, set in fillRow). getData() -> the table to reorder;
-- moved(from, to) runs after an entry moved (redraw, ...). A line shows where it lands; holding
-- the cursor above / below the list scrolls it.
function mod.DragReorder(list, getData, moved)
    local UI = MMT.UI
    local rows = list.rows
    local rh = list:GetHeight() / #rows
    local marker = list:CreateTexture(nil, "OVERLAY")
    marker:SetColorTexture(UI.ACCENT[1], UI.ACCENT[2], UI.ACCENT[3], 1)
    marker:SetHeight(2)
    marker:Hide()
    local from, nextScroll
    -- where the cursor is: data slot it would land before, visible row gap, distance from the top
    local function Slot()
        local top = list:GetTop()
        local data = getData()
        if not top or not data then return end
        local _, y = GetCursorPosition()
        local dy = top - y / list:GetEffectiveScale()
        local gap = math.max(0, math.min(#rows, math.floor(dy / rh + 0.5)))
        local slot = math.max(1, math.min(#data + 1, list.offset + gap + 1))
        return slot, slot - list.offset - 1, dy
    end
    local function Dim()
        for _, row in ipairs(rows) do row:SetAlpha((from and row.index == from) and 0.4 or 1) end
    end
    local function Stop()
        list:SetScript("OnUpdate", nil)
        marker:Hide()
        from = nil
        Dim()
    end
    local function Update()
        local slot, gap, dy = Slot()
        if not slot then return end
        -- scroll while the cursor is past the top / bottom edge
        local now = GetTime()
        if (dy < 0 or dy > list:GetHeight()) and (not nextScroll or now >= nextScroll) then
            nextScroll = now + 0.15
            list:GetScript("OnMouseWheel")(list, dy < 0 and 1 or -1)
            Dim()
            slot, gap = Slot()
        end
        if slot == from or slot == from + 1 then marker:Hide() return end
        marker:ClearAllPoints()
        marker:SetPoint("TOPLEFT", list, "TOPLEFT", 0, -gap * rh + 1)
        marker:SetPoint("TOPRIGHT", list, "TOPRIGHT", 0, -gap * rh + 1)
        marker:Show()
    end
    for _, row in ipairs(rows) do
        row:RegisterForDrag("LeftButton")
        row:HookScript("OnEnter", function(self) LightGrip(self, true) end)
        row:HookScript("OnLeave", function(self) LightGrip(self, false) end)
        row:SetScript("OnDragStart", function(self)
            if not self.index then return end
            GameTooltip:Hide()
            from, nextScroll = self.index, nil
            Dim()
            list:SetScript("OnUpdate", Update)
        end)
        row:SetScript("OnDragStop", function()
            local data, f = getData(), from
            local slot = f and Slot()
            Stop()
            local to = slot and data and mod.MoveEntry(data, f, slot)
            if to then moved(f, to) end
        end)
    end
    list:HookScript("OnHide", Stop)
end
