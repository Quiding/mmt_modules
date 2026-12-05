-- MMT Quality of life: settings page and debug report.
-- One tab per feature (SettingsKit's mod.Tabs): its on/off checkbox (greyed
-- out with the reason when its addon isn't loaded), then its options (greyed
-- out while it is off), all in a tile; f.notes = lines for a tile on the right.

local _, mod = ...
local MMT = MMT
local M = mod.M
local UI = MMT.UI
local H = MMT.ConfigHelpers

-- "Reset to defaults" (click twice), left of the core's "Sync to team" button
local function ResetButton(page, done)
    local b = H.ConfirmButton(page, 150, "Reset to defaults", function()
        for k in pairs(M.db) do M.db[k] = nil end
        for k, v in pairs(M.defaults or {}) do M.db[k] = MMT.CopyTable(v) end
        if M.OnProfileChanged then M.OnProfileChanged(M) end
        if done then done() end
        if MMT.RefreshConfig then MMT.RefreshConfig() end
        MMT.Print("%s: settings reset to defaults.", M.title)
    end)
    b:SetPoint("BOTTOMRIGHT", M.sync and -(176 + 8) or 0, 2)
    UI.Tooltip(b, "Reset to defaults", "Puts every setting of this module back to the default of a new profile. Click twice.")
    return b
end

-- the feature in MMT 1.0.0's tiles: its switch and options on the left, f.notes on the right
local function FeatureColumn(page, f, x, status)
    local W = H.TILE_W
    local IN = W - 16
    local main
    local gated = {}
    local function Gate(w) gated[#gated + 1] = w; return w end
    local function Set(key) return function(v) if mod.Active(f) then M.db[key] = v end end end
    mod.TileStack(page, x, 0, W, {
        { f.title, mod.FeatureIcon(f) or "INV_Misc_Gear_01", function(col, tile)
            main = col:Check(f.checkText,
                function() return M.db[f.key] and (f.sendOnly or (mod.AddonState(f.addon))) and true or false end,
                function(v)
                    if not f.sendOnly and not (mod.AddonState(f.addon)) then return end
                    M.db[f.key] = v
                    if v and M.enabled and f.OnEnable then f.OnEnable() end
                    if not v and f.OnDisable then f.OnDisable() end
                end, f.tip)
            local ui = { status = status, col = col }
            -- after(v) (optional): runs once the value is set
            function ui.Check(text, key, tip, after)
                local set = Set(key)
                return Gate(col:Check(text, function() return M.db[key] end,
                    function(v) set(v) if after and mod.Active(f) then after(v) end end, tip))
            end
            function ui.Cycle(text, choices, key)
                return Gate(col:Cycle(text, choices, function() return M.db[key] end, Set(key)))
            end
            function ui.Button(text, onClick, tip)
                local b = col:Button(text, function() if mod.Active(f) then onClick() end end)
                if tip then UI.Tooltip(b, text, tip) end
                return Gate(b)
            end
            function ui.Confirm(text, onClick, tip)
                local b = H.ConfirmButton(tile, IN, text, function() if mod.Active(f) then onClick() end end)
                col:Add(b, UI.ROW + 2)
                if tip then UI.Tooltip(b, text, tip) end
                return Gate(b)
            end
            function ui.Note(text) return col:Note(text) end
            function ui.Slider(text, min, max, step, key, fmt)
                return Gate(col:Slider(text, min, max, step, function() return M.db[key] end, Set(key), fmt))
            end
            f.Page(ui)
        end },
    })
    if f.notes then
        mod.TileStack(page, x + W + H.TILE_GAP, 0, W, {
            { "How It Works", "INV_Misc_Book_09", function(R)
                for _, n in ipairs(f.notes) do R:Note(n) end
            end },
        })
    end

    return function()
        local ok, why = mod.AddonState(f.addon)
        main:SetAlpha((ok or f.sendOnly) and 1 or 0.4)
        UI.Tooltip(main, f.checkText, ok and f.tip
            or f.sendOnly and (f.tip .. "\n\n" .. tostring(why) .. " This character only receives.")
            or ("Can't be switched on: " .. tostring(why)))
        local on = mod.Active(f)
        for _, w in ipairs(gated) do w:SetAlpha(on and 1 or 0.4) end
        if f.Refresh then f.Refresh() end
    end
end

M.Page = function(_, page)
    if mod.TypedSliders then mod.TypedSliders(page) end   -- click a slider's value to type it
    local status = H.StatusLine(page)
    status:SetPoint("BOTTOMLEFT", 0, 32)
    status:SetWidth(H.PAGE_W)
    ResetButton(page)

    local tabs = {}
    for _, f in ipairs(mod.features) do
        -- the tab of a feature whose addon isn't loaded is greyed and says why (SettingsKit)
        tabs[#tabs + 1] = { f.key, f.tabText or f.title, mod.FeatureIcon(f), blocked = f.addon and not f.sendOnly and function()
            local ok, why = mod.AddonState(f.addon)
            if not ok then return (why or "") .. " This tab needs it." end
        end or nil }
    end
    local panels = mod.Tabs(page, tabs, { first = true })   -- opens on the first tab, not the one seen last
    local refresh = {}
    for _, f in ipairs(mod.features) do
        refresh[#refresh + 1] = FeatureColumn(panels[f.key], f, 0, status)
    end

    page.OnRefresh = function()
        for _, r in ipairs(refresh) do r() end
        local off = {}
        for _, f in ipairs(mod.features) do
            local ok, why = mod.AddonState(f.addon)
            if not ok and not f.sendOnly then off[#off + 1] = why end
        end
        status.Show_(#off > 0 and table.concat(off, " ") or "")
    end
    page.OnRefresh()
end

M.Report = function(_, add)
    local on = {}
    for _, f in ipairs(mod.features) do on[#on + 1] = ("%s=%s"):format(f.key, tostring(mod.Active(f))) end
    add(("-- Quality of life %s: %s asks waiting=%d"):format(mod.VERSION, table.concat(on, " "), mod.AskWaiting()))
    for _, f in ipairs(mod.features) do if f.Report then f.Report(add) end end
end
