-- MMT Quality of life: a fix for SmartBuff on WoW: Forever (on whenever this module is
-- loaded, also without the SmartBuff alerts).
--
-- In combat the game hands addons the range of a party member as a "secret" value
-- (UnitInRange, C_Spell.IsSpellInRange). SmartBuff's SMARTBUFF_UnitIsOutOfBuffRange
-- compares it (Cast.lua: "attempt to compare local 'inRange' (a secret boolean
-- value)"), every frame, so BugGrabber fills up. We wrap that function of SmartBuff's
-- (its own global, not one of the game's): when the range can't be read, the unit
-- counts as in range - as SmartBuff itself does when the game says nothing. Outside
-- combat it answers as before.

local _, mod = ...

local wrapped = false
mod.sbRange = { caught = 0 }

local function Wrap()
    if wrapped then return true end
    local orig = rawget(_G, "SMARTBUFF_UnitIsOutOfBuffRange")
    if type(orig) ~= "function" then return false end
    _G.SMARTBUFF_UnitIsOutOfBuffRange = function(spellRef, unit)
        local ok, out = pcall(orig, spellRef, unit)
        if ok then return out end
        mod.sbRange.caught = mod.sbRange.caught + 1
        return false
    end
    wrapped = true
    return true
end
mod.WrapSmartBuffRange = Wrap

if not Wrap() then
    local f = CreateFrame("Frame")
    f:RegisterEvent("ADDON_LOADED")
    f:SetScript("OnEvent", function(self, _, name)
        if name == "SmartBuff" and Wrap() then self:UnregisterEvent("ADDON_LOADED") end
    end)
end
