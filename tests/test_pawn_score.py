# Pawn Compare Score.lua: worn enchants don't count (Pawn's UnenchantedStats), like Pawn's upgrade check
import sys, os
from lupa.lua51 import LuaRuntime
os.chdir(sys.argv[1] if len(sys.argv) > 1 else ".")
lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute('''
MMT = { IsSelf = function(k) return k == "me" end }
ITEMS = {
  ["item:1493:803"] = { Stats = { MeleeDps = 21.08, Strength = 4 }, UnenchantedStats = { MeleeDps = 17.08, Strength = 4 } },
  ["item:16886"] = { Stats = { MeleeDps = 20.37, Ap = 16 }, UnenchantedStats = { MeleeDps = 20.37, Ap = 16 } },
  ["item:5"] = { Stats = { Strength = 2 }, UnenchantedStats = {} },
}
function PawnGetItemData(link) return ITEMS[link] end
function GetInventoryItemLink(_, slot) if slot == 16 then return "item:1493:803" end end
C_Item = { GetItemInfoInstant = function() return nil end }
''')
mod = lua.eval("{}")
mod.PawnReady = lua.eval("function() return true end")
mod.M = lua.eval("{ db = {} }")
lua.eval('function(src, m) assert(loadstring(src, "Score.lua"))("MMT_PawnCompare", m) end')(
    open("MMT_PawnCompare/Score.lua", encoding="utf-8").read(), mod)
print(lua.eval('''function(mod)
  local scale = { values = { MeleeDps = 6, Strength = 1, Ap = 0.45 } }
  local gain = mod.Gain("me", "INVTYPE_WEAPONMAINHAND", (mod.ItemStats("item:16886")), scale)
  assert(gain > 20, "enchant on the worn weapon counted: gain " .. tostring(gain))
  assert(mod.ItemStats("item:5").Strength == 2, "empty base stats: the item's stats not used")
  mod.M.db.countEnchants = true
  local withEnchant = mod.Gain("me", "INVTYPE_WEAPONMAINHAND", (mod.ItemStats("item:16886")), scale)
  assert(withEnchant < gain - 20, "Count enchants on: the worn enchant not counted: " .. tostring(withEnchant))
  mod.M.db.countEnchants = false
  return "ok: unenchanted gain " .. string.format("%.1f", gain)
end''')(mod))
