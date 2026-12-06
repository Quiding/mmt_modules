-- MMT Pawn Compare: settings page (MODULES > Pawn Compare in /mmt) and the
-- module's part of the debug report.

local _, mod = ...
local MMT = MMT
local M = mod.M
local UI = MMT.UI
local H = MMT.ConfigHelpers

local function Opt(key)
    return function() return M.db[key] end,
           function(v) M.db[key] = v end
end

local function ScaleNames(rec)
    local t = {}
    for _, sc in ipairs(rec.scales) do t[#t + 1] = sc.name end
    return table.concat(t, ", ")
end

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

-- tiles of one row get the height of the tallest one's content
local function FitRow(row)
    local h = 0
    for _, r in ipairs(row) do h = math.max(h, -(tonumber(r[2].y) or -290) + 10) end
    for _, r in ipairs(row) do r[1]:SetHeight(h) end
    return h
end

-- Loot by Upgrade tab: switch, minimum gain and the scale each character's loot is judged by.
-- Returns its refresh function.
function mod.LootPage(panel, status)
    local Tile, TILE_W, X2 = H.Tile, H.TILE_W, H.TILE_W + H.TILE_GAP
    local IN = TILE_W - 16

    local lt, L = Tile(panel, 0, 0, TILE_W, 300, "Master Loot by Upgrade", "Interface\\Icons\\INV_Misc_Coin_02")
    local gl, sl = Opt("lootByUpgrade")
    L:Check("Give gear to the biggest upgrade", gl, sl,
        "As master looter, Loot Distribution hands each gear item to the team member it is the biggest upgrade for, judged by the Pawn scale chosen for them on the right. Needs Pawn and Loot Distribution 1.4.0 or newer.")
    local gb, sb = Opt("bopChat")
    L:Check("Bind on Pickup: say who it's an upgrade for", gb, sb,
        "When Loot Distribution leaves a Bind on Pickup item to you (\"MMT: [item] is BOP. Master Looter > please assign\"), a second line in the same chat names who in the group it is the biggest upgrade for and by how much (up to three: \"Pawn: Arolan +12% (Warrior: Arms), Bertouz +4% (Shaman: Resto)\"), or that it is an upgrade for nobody. Works without \"Give gear to the biggest upgrade\" too. Needs Pawn.")
    local gm, sm = Opt("lootMinGain")
    L:Slider("Minimum upgrade (%)", 0, 25, 1, gm, sm)
    local gon, son = Opt("upgradesOnline")
    L:Check("Junk / bank checks: online members only", gon, son,
        "Disenchant Loot never junks, and Quality of life's Valuable loot never puts on a role, an item that is an upgrade for someone on the team. On: only members online now (and you) count. Off: offline members too, by their stored gear and scale. Master loot itself always goes by the members at the corpse.")
    L:Note("Upgrade = percent over what the member wears in that slot (the weaker ring or trinket; a two-hander against both hands). An empty slot beats any percentage. Equal: team order.")
    L:Note("Left out: classes that can't use the item, members below its level, members without scales or known equipment, and members the game doesn't offer the item to or whose bags are full. An upgrade for nobody: the roles and round robin decide as before. Bind on Pickup and quest items are never part of it.")
    local state = UI.Label(lt, "")
    state:SetWidth(IN)
    state:SetJustifyH("LEFT")
    state:SetWordWrap(true)
    L:Add(state, 44)

    local rt, R = Tile(panel, X2, 0, TILE_W, 300, "Scale per Character", "Interface\\Icons\\INV_Misc_Book_09")
    R:Note("The Pawn scale each character's loot is judged by. Default: their first visible scale. Shared with the team by the Sync button.")
    local members = MMT.SortedMembers()
    for i = 1, math.min(#members, 10) do
        local key = members[i]
        local cycle = R:Cycle(MMT.FirstName(key), function()
            local rec = mod.ScalesOf(key)
            local list = {}
            for _, sc in ipairs(rec and rec.scales or {}) do list[#list + 1] = { value = sc.name, text = sc.name } end
            if #list == 0 then list[1] = { value = "", text = "no scales yet" } end
            return list
        end, function()
            local sc = mod.LootScale(key)
            return sc and sc.name or ""
        end, function(v)
            M.db.lootScale = M.db.lootScale or {}
            M.db.lootScale[key] = (v ~= "") and v or nil
        end)
        MMT.HoverMember(cycle, function() return key end)
    end
    if #members == 0 then R:Note("No team members yet.") end
    FitRow({ { lt, L }, { rt, R } })

    return function()
        local why
        if not mod.LootHookAvailable() then why = "|cffff5555Loot Distribution 1.4.0 or newer is needed|r (switched on, with Master Looter)."
        elseif not mod.PawnReady() then why = "|cffff5555Pawn is not loaded on this character.|r"
        elseif not M.db.lootByUpgrade then why = "|cff888888Off: Loot Distribution's roles decide.|r"
        else why = "|cff55ff55On|r while this character is master looter. Check an item: /mmtpc loot <item>." end
        state:SetText(why)
    end
end

-- Equipment Sets tab: the set each character is compared against, and a Pawn scale per set.
-- Returns its refresh function.
function mod.SetsPage(panel, status)
    local Tile, TILE_W, X2 = H.Tile, H.TILE_W, H.TILE_W + H.TILE_GAP
    local IN = TILE_W - 16

    -- first: the entries above the sets
    local function SetChoices(key, first)
        local list = {}
        for _, f in ipairs(first) do list[#list + 1] = f end
        local sets = mod.SetsOf(key)
        if not sets then
            list[#list + 1] = { header = true, text = "sets not known yet" }
        elseif #sets == 0 then
            list[#list + 1] = { header = true, text = "no equipment sets" }
        end
        for _, s in ipairs(sets or {}) do
            list[#list + 1] = { value = s.name, text = s.name .. (s.worn and " (worn)" or "") }
        end
        return list
    end

    local lt, L = Tile(panel, 0, 0, TILE_W, 300, "Compare Against", "Interface\\Icons\\INV_Chest_Chain_10")
    L:Note("Upgrades (tooltips, Loot by Upgrade, the junk and bank checks) are measured against the chosen equipment set's item in that slot instead of what the character wears. A slot the set leaves empty or ignores, or an item of the set that can't be found: what is worn. One scale can have its own choice (right). The sets come from the game's Equipment Manager on each character and are shared with the team.")
    local members = MMT.SortedMembers()
    for i = 1, math.min(#members, 10) do
        local key = members[i]
        local cycle = L:Cycle(MMT.FirstName(key), function()
            return SetChoices(key, { { value = "", text = "What is worn" } })
        end, function()
            return (M.db.compareSet or {})[key] or ""
        end, function(v)
            M.db.compareSet = M.db.compareSet or {}
            M.db.compareSet[key] = (v ~= "") and v or nil
            if PawnResetTooltips then pcall(PawnResetTooltips) end
        end)
        MMT.HoverMember(cycle, function() return key end)
    end
    if #members == 0 then L:Note("No team members yet.") end

    local rt, R = Tile(panel, X2, 0, TILE_W, 300, "Set per Scale", "Interface\\Icons\\INV_Misc_Book_09")
    R:Note("What one Pawn scale is compared against, whatever is chosen for the character on the left: e.g. Enhancement against what is worn and Restoration against the set \"Heal\". Each scale still shows once; Loot by Upgrade uses the choice of the loot scale. Pick the character, the scale, then what it is compared against.")
    local pick = { key = members[1], scale = nil }
    local function PickedScale()
        local rec = pick.key and mod.ScalesOf(pick.key)
        local first
        for _, sc in ipairs(rec and rec.scales or {}) do
            if sc.name == pick.scale then return sc.name end
            first = first or sc.name
        end
        return first
    end
    local DEFAULT = "="   -- as the character (left)
    R:Cycle("Character", function()
        local list = {}
        for _, key in ipairs(members) do list[#list + 1] = { value = key, text = MMT.FirstName(key) } end
        if #list == 0 then list[1] = { value = "", text = "no team members" } end
        return list
    end, function() return pick.key or "" end, function(v) pick.key, pick.scale = (v ~= "") and v or nil, nil end)
    R:Cycle("Scale", function()
        local rec = pick.key and mod.ScalesOf(pick.key)
        local list = {}
        for _, sc in ipairs(rec and rec.scales or {}) do list[#list + 1] = { value = sc.name, text = sc.name } end
        if #list == 0 then list[1] = { value = "", text = "no scales yet" } end
        return list
    end, function() return PickedScale() or "" end, function(v) pick.scale = v end)
    R:Cycle("Compare against", function()
        return SetChoices(pick.key or "", { { value = DEFAULT, text = "As the character (left)" }, { value = "", text = "What is worn" } })
    end, function()
        local sc = PickedScale()
        local t = pick.key and M.db.scaleSet and M.db.scaleSet[pick.key]
        local v = sc and t and t[sc]
        if v == nil then return DEFAULT end
        return v
    end, function(v)
        local sc = PickedScale()
        if not (pick.key and sc) then return end
        M.db.scaleSet = M.db.scaleSet or {}
        local t = M.db.scaleSet[pick.key] or {}
        if v == DEFAULT then t[sc] = nil else t[sc] = v end
        M.db.scaleSet[pick.key] = next(t) and t or nil
        if PawnResetTooltips then pcall(PawnResetTooltips) end
    end)
    local ties = UI.Label(rt, "")
    ties:SetWidth(IN)
    ties:SetJustifyH("LEFT")
    ties:SetWordWrap(true)
    R:Add(ties, 120)
    FitRow({ { lt, L }, { rt, R } })

    return function()
        local lines = {}
        for _, key in ipairs(members) do
            for scale, set in pairs((M.db.scaleSet or {})[key] or {}) do
                lines[#lines + 1] = ("%s: %s |cff888888against|r %s"):format(MMT.FirstName(key), scale, set ~= "" and set or "what is worn")
            end
        end
        table.sort(lines)
        ties:SetText(#lines > 0 and table.concat(lines, "\n") or "|cff888888No scale with its own choice: as the character.|r")
    end
end

M.Page = function(_, page)
    if mod.TypedSliders then mod.TypedSliders(page) end   -- click a slider's value to type it
    ResetButton(page)
    local status = H.StatusLine(page)
    status:SetPoint("BOTTOMLEFT", 0, 32)
    status:SetWidth(H.PAGE_W)
    local Tile, TILE_W, X2 = H.Tile, H.TILE_W, H.TILE_W + H.TILE_GAP
    local IN = TILE_W - 16
    local TOP = H.Intro(page, "Adds Pawn scores to the Item Compare tooltips: the hovered item is scored with each member's own Pawn scales and compared with what they have equipped.")

    local panels = H.TabStrip(page, TOP, {
        { "tips", "Tooltips and Scales", "INV_Misc_Spyglass_03" }, { "loot", "Loot by Upgrade", "INV_Misc_Coin_02" },
        { "sets", "Equipment Sets", "INV_Chest_Chain_10" } }, 50)
    local tips = panels.tips

    -- Tooltips (left) ------------------------------------------------------------------------------------
    local lt, L = Tile(tips, 0, 0, TILE_W, 356, "Tooltips", "Interface\\Icons\\INV_Misc_Note_01")
    local state = UI.Label(lt, "")
    state:SetWidth(IN)
    state:SetJustifyH("LEFT")
    state:SetWordWrap(true)
    L:Add(state, 40)
    local gc, sc = Opt("showInCompare")
    L:Check("Show Pawn scores in Item Compare", gc, sc)
    local ga, sa = Opt("allScales")
    L:Check("Show every scale of the member", ga, sa, "Off: only their first visible Pawn scale.")
    local gp, sp = Opt("showPercent")
    L:Check("Show the change in percent", gp, sp)
    local ge, se = Opt("countEnchants")
    L:Check("Count enchants", ge, se, "On: enchants on the worn items count, like AutoGear's Pawn score (what swapping costs right now). Off: items without their enchants, like Pawn's own upgrade check (the enchant doesn't move to the new item).")
    local gu, su = Opt("hideUnusable")
    L:Check("Skip classes that can't use the item", gu, su, "No values for members whose class can never use it, e.g. a bow for a shaman or plate for a mage. Mail and plate count from the start for the classes that learn them at 40.")
    local gf, sf = Opt("specFit")
    L:Check("Skip gear the spec or level wouldn't wear", gf, sf, "No values (tooltips, loot, the Bind on Pickup line) for gear the member's class can use but wouldn't: mail for hunters and shamans and plate for warriors and paladins before level 40, a shield for an Enhancement, Fury, Arms or Retribution scale, a two-hander for a Fury or Protection scale, a \"Held in Off-hand\" item (book, orb) for an Enhancement, Fury, Arms, Protection, Retribution or Feral scale or for a warrior, rogue or hunter (specs by the words in the scale's name).")
    local go, so = Opt("hideOffline")
    L:Check("Don't show offline team members", go, so, "Leaves members who are offline out of the team list in the item tooltip and out of the Pawn lines in Item Compare's tooltips. Off: their stored scales and gear are still compared.")
    local gt, st = Opt("teamTooltip")
    L:Cycle("Team in the item tooltip", {
        { value = "REPLACE", text = "Replace Pawn's lines" },
        { value = "ADD", text = "Add below Pawn's lines" },
        { value = "OFF", text = "Off" },
    }, gt, st)
    local glc = Opt("laterCategory")
    L:Check("Baganator: \"Later upgrades\" category", glc, function(v)
        M.db.laterCategory = v
        if not mod.LaterSchedule then return end   -- Later.lua not loaded yet: a new file needs a game restart
        if v then mod.LaterSchedule(0.1) else mod.LaterClear() end
    end, "Gear in your bags that this character can't wear yet (its required level is higher, or mail / plate before 40) but that is an upgrade for one of its Pawn scales goes into a Baganator category \"Later upgrades\" (made at the top of your categories the first time; move it where you like). When the character can wear it, it goes back to its usual category. The category is kept by Pawn Compare: items put into it by hand are taken out again. Needs Baganator.")
    local gg, sg = Opt("greetOnLogin")
    L:Check("Message in chat on login", gg, sg)
    local gd, sd = Opt("askDelete")
    L:Check("Ask before changing scales for the team", gd, sd, "When a team member deletes or hides Pawn scales here and on the team, ask before doing the same on this character. Off: it is done right away. Also done right away while \"Auto-accept synced settings\" is on (MMT > Profiles).")

    -- Team scales (right) -----------------------------------------------------------------------------------
    local rt, R = Tile(tips, X2, 0, TILE_W, 356, "Team Scales", "Interface\\Icons\\INV_Misc_Book_09")
    R:Note("The scales visible in Pawn on each character, stored here so offline members and clients without Pawn can be compared too.")
    local lines, lineKeys = {}, {}
    for i = 1, 10 do
        local row = CreateFrame("Frame", nil, rt)
        row:SetSize(IN, 18)
        local fs = UI.Label(row, "")
        fs:SetPoint("LEFT")
        fs:SetPoint("RIGHT")
        fs:SetJustifyH("LEFT")
        fs:SetWordWrap(false)
        MMT.HoverMember(row, function() return lineKeys[i] end, function(tip, key)
            local rec = mod.ScalesOf(key)
            if not rec then tip:AddLine("No scales stored yet", 0.7, 0.7, 0.7) return end
            if rec.noPawn then tip:AddLine("Pawn is not installed on this character", 1, 0.5, 0.3) end
            for _, s in ipairs(rec.scales) do
                local n = 0
                for _ in pairs(s.values) do n = n + 1 end
                tip:AddLine(("%s (%d stats)"):format(s.name, n), 0.8, 0.8, 0.8)
            end
            tip:AddLine("Updated " .. MMT.Ago(rec.time), 0.6, 0.6, 0.6)
        end)
        R:Add(row, 18)
        lines[i] = fs
    end
    R:Space(6)
    R:Button("Send my scales to the team", function()
        mod.UpdateOwn(false)
        mod.SendScales()
        status.Show_("Your scales were sent.")
    end)
    R:Button("Request scales from team", function()
        mod.RequestAll()
        status.Show_("Asked the online team for their scales.")
    end)
    local clear = H.ConfirmButton(rt, IN, "Clear stored scales", function()
        mod.Clear()
        status.Show_("Stored scales cleared. They fill in again as members come online.")
        MMT.RefreshConfig()
    end)
    R:Add(clear, UI.ROW + 2)
    R:Space(6)
    R:Button("Pawn scales: list / delete...", function(self) mod.OpenScales(self) end)
    local manageNote = UI.Label(rt, "")
    manageNote:SetWidth(IN)
    manageNote:SetJustifyH("LEFT")
    manageNote:SetWordWrap(true)
    manageNote:SetTextColor(0.6, 0.6, 0.6)
    R:Add(manageNote, 30)
    FitRow({ { lt, L }, { rt, R } })

    local LootRefresh = mod.LootPage(panels.loot, status)
    local SetsRefresh = mod.SetsPage(panels.sets, status)
    -- members' sets are asked for while this page is open (Sets.lua)
    if page.HookScript then pcall(page.HookScript, page, "OnHide", function() mod.SetsPageOpen(false) end) end

    page.OnRefresh = function()
        LootRefresh()
        SetsRefresh()
        mod.SetsPageOpen(true)
        mod.RequestSets()
        local pawn = mod.PawnInstalled() and "|cff55ff55found|r" or "|cffff5555NOT installed|r (stored scales, approximate stats)"
        local ic = mod.ItemCompareActive() and "|cff55ff55on|r" or "|cffff5555OFF|r - switch it on, Pawn Compare needs it"
        state:SetText("Pawn: " .. pawn .. "\nItem Compare: " .. ic)
        manageNote:SetText(mod.PawnReady() and "Every Pawn scale here and on the team; delete them here and on the alts."
            or "|cffff5555Pawn is not loaded here:|r the list shows the team's scales; they can be deleted on the team.")

        local members = MMT.SortedMembers()
        for i, fs in ipairs(lines) do
            local key = members[i]
            lineKeys[i] = key
            if key then
                local rec = mod.ScalesOf(key)
                local info
                if rec and #rec.scales > 0 then info = ScaleNames(rec)
                elseif rec and rec.noPawn then info = "no Pawn"
                else info = "no data yet" end
                local colour = MMT.IsOnline(key) and "|cffffffff" or "|cff999999"
                fs:SetText(("%s%s|r  |cff888888%s|r"):format(colour, MMT.FirstName(key), info))
            elseif i == 1 then
                fs:SetText("|cff888888No team members yet.|r")
            else
                fs:SetText("")
            end
        end
    end
    M:Listen("PAWN_SCALES_CHANGED", function() if page:IsVisible() then page.OnRefresh() end end)
end

M.Report = function(_, add)
    add(("-- Pawn Compare %s  pawn=%s itemCompare=%s own hash=%s"):format(mod.VERSION,
        tostring(mod.PawnInstalled()), tostring(mod.ItemCompareActive()), tostring(mod.OwnHash())))
    for key, rec in pairs(M.store.scales or {}) do
        add(("scales %s: %d (%s), hash %s, %s%s"):format(MMT.Repr(key), #rec.scales, ScaleNames(rec),
            tostring(rec.hash), MMT.Ago(rec.time), rec.noPawn and ", no Pawn" or ""))
    end
    for key, p in pairs(M.store.pendingDel or {}) do
        local t = {}
        for _, action in ipairs({ "names", "del", "hide", "show" }) do
            for n in pairs(p[action] or {}) do t[#t + 1] = action .. " " .. n end
        end
        add(("scale changes waiting for %s: %s"):format(MMT.Repr(key), table.concat(t, ", ")))
    end
    add(("later upgrades=%s baganator=%s items=%d waiting=%d checks=%d made=%s%s"):format(tostring(M.db.laterCategory),
        tostring(mod.BaganatorLoaded()), mod.later.items, mod.later.waiting, mod.later.checks, tostring(mod.later.made or 0),
        mod.later.lastError and (" error=" .. mod.later.lastError) or (mod.later.lastSkip and (" skip=" .. mod.later.lastSkip) or "")))
    add(("loot by upgrade=%s active=%s hook=%s minGain=%s%%"):format(tostring(M.db.lootByUpgrade),
        tostring(mod.LootActive()), tostring(mod.LootHookAvailable()), tostring(M.db.lootMinGain)))
    for _, key in ipairs(MMT.SortedMembers()) do
        local sc = mod.LootScale(key)
        add(("  loot scale %s: %s%s"):format(MMT.Repr(key), sc and sc.name or "none",
            (M.db.lootScale or {})[key] and "" or " (first)"))
    end
    for _, key in ipairs(MMT.SortedMembers()) do
        local sets = mod.SetsOf(key)
        local names, per = {}, {}
        for _, s in ipairs(sets or {}) do names[#names + 1] = s.name .. (s.worn and "*" or "") end
        for scale, set in pairs((M.db.scaleSet or {})[key] or {}) do per[#per + 1] = scale .. "=" .. (set ~= "" and set or "worn") end
        add(("  sets %s: %s; compare=%s per scale: %s"):format(MMT.Repr(key),
            sets and table.concat(names, ", ") or "unknown", tostring((M.db.compareSet or {})[key]),
            #per > 0 and table.concat(per, ", ") or "-"))
    end
    if mod.DeleteWaiting() > 0 then add(("scale change dialogs waiting: %d"):format(mod.DeleteWaiting())) end
end
