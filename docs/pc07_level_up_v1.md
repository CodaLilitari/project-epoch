# Schala levels up

**Evidence level** `verified-runtime` on the private g1 SNES diagnostic in Mesen 2.1.1.
This is a test checkpoint. The public download is unchanged.

On p2 Schala received no XP from any win that would have raised her level. g1 removes that
block and gives her a growth row of her own. She now levels up in battle, the game says
"Schala's level up!", and the new level survives a save and a fresh load.

| Case | Before the win | Result |
| --- | --- | --- |
| `short` | Level 53, 23 XP to go | No level, 1 XP to go |
| `exact` | Level 53, 22 XP to go | Level 54, then an in-game save at Gaspar |
| `status` | The save above | Her status page shows level 54, 795 HP, 96 MP, Magic 65 and 16,270 XP to go |
| `again` | The same save | Wins again. Dreamfall uses the new level and Magic |
| `party` | Crono 10, Marle 22, Schala 5 XP to go | All three level up in one battle, with three banners |
| `control` | The same battery on p2 | Crono and Marle end exactly as in `party`. Schala gets nothing |
| `bracket` | Level 30, 22 XP to go | Level 31. HP gain moves from 14 to 15 a level and MP from 2 to 1 |
| `cap` | Level 98, 22 XP to go | Level 99, 0 XP to go |
| `learn` | Level 53, 22 XP and 1 TP to go | Level 54 and Dreamfall from the same win, with both banners |
| `old_save` | Her p2 stats, 22 XP to go | Level 54, see [older saves](#older-saves) |

This encounter gives each fighter 22 XP. Every case ran twice, with power-on RAM filled with `$00`
and with `$FF`. The two runs agreed on every record, banner and damage number.

## Her stats

Until now her record was a copy of Crono's. These tests give her the
[caster stats authored in July](schala_progression_foundation_v0.md).

| Level 53 | HP | MP | Power | Stamina | Speed | Hit | Evade | Magic | M. Def |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Copy of Crono | 969 | 93 | 86 | 93 | 16 | 23 | 27 | 28 | 85 |
| Schala | 780 | 95 | 15 | 38 | 10 | 22 | 32 | 64 | 88 |

Her spells needed no rebalancing. Damage before defense is
`power × 12 × (level + Magic) / 15`, rounded down, and each Dream Tech has the same power
byte as the Magus Tech it is built on. At level 53 with no Tabs, level + Magic is 113 for
Lucca, 117 for Schala and 121 for Magus. With Crono's Magic she had 81.

| Spell, on two Imp Aces | Copy of Crono, 53 | Schala, 53 | Schala, 54 |
| --- | ---: | ---: | ---: |
| Dreamfall | 1,264 and 1,264 | 1,822 and 1,826 | 1,853 and 1,857 |
| Dream Mist | 833 and 833 | 1,200 and 1,204 | |

The verifier checks each number against the formula, using the level, Magic and enemy Magic
Defense read during the cast. Magus was not in the party, so the comparison with him comes
from the shared formula and power bytes. Her physical Attack drops from 236 to 142. She
still carries Crono's equipment.

### Older saves

A p2 save still loads with the copied stats. At her next level the game recomputes
everything except HP, MP and Speed, so Power falls from 86 to 27 and Magic rises from 28 to
62. She keeps Crono's HP and Speed. To give a save her full stats at its current level:

```console
python -B tools/pc07_level_up.py convert OLD.srm NEW.srm
```

It writes a new file and leaves the old one alone. Nothing in the game assigns these stats
yet. That belongs to recruitment.

## How it works

g1 changes 405 bytes of p2.

| Site | Change |
| --- | --- |
| `$C1F626` | After each level step, character 7 goes to her own routine. Everyone else continues into the retail code |
| `$C1F9B1` | The retail bytes return, so her XP takes the normal path |
| `$C25A2E` | Battle messages print "Schala" for character 7. The retail pointer for that ID is null |
| `$4B5000` | 366 bytes of [new code](../asm/pc07_growth_v1.asm) |
| `$4B5800` | Her 23-byte growth row: HP and MP brackets, then seven stat rates |

The retail HP and MP tables stop at seven rows, and the eighth stat row is all zeros. They
are unchanged. Only the growth numbers are installed. The loadout, basic action and other
open fields of the July design are not.

Base stats come from the baselines in her own record, as they do for the original seven.
Power, Speed and Magic Tabs raise a baseline, so they survive a level-up.

## What the tests check

**Without a ROM.** A small [65816 interpreter](../tools/mini65816.py) runs the assembled
routine for every level from 2 to 99 and compares it with the design. It also checks that
the routine writes only HP, MP, the seven stats and retail scratch, that every other
character stays with the retail code, and that the write contract rejects any other change.

**With the private ROMs.** The [parity audit](../tools/audit_pc07_growth_parity_v1.py) runs
the retail routine and the new one side by side, giving hers each original character's
row. All 2,058 level steps left identical records.

**In the emulator.** The [observer](../tools/pc07_level_up.lua) adds level and message records
to the [Dream Tech battle route](../tools/pc07_dream_cast.lua). It only presses buttons and
reads memory. The [verifier](../tools/pc07_level_up.py) then checks the saved files.

1. Each pass of the level loop, for fighters and reserves, matches a model of the retail
   rules: XP, threshold, HP, MP, seven stats and what is left over.
2. The right banners appear in the right order, with the right names.
3. After the battle all eight records match the model. The original Tech block, roster and
   vehicle name are untouched.
4. The in-game save holds the new level with Attack, Defense and maximum HP recalculated.
   The seven original records in it change only by XP.
5. The status page after a fresh load recomputes the same values.

Two retail habits apply to Schala as well. Equipment-adjusted stats catch up with a new
level only when a menu opens, and the save screen counts. A reserve can gain only one level
per battle, and XP beyond it does not count toward the next.

## Reproduce and inspect

The [machine-readable report](../references/pc07_level_up_v1.json) lists inputs, sources and
outputs by SHA-256. It contains no game files.

```console
python -B -m unittest discover -s tests -p test_pc07_growth_v1.py
python -B -m unittest discover -s tests -p test_pc07_level_up.py
```

The build needs private p2 with its receipt, and Asar 1.91. On Linux, compile
[Asar 1.91](https://github.com/RPGHacker/asar/releases/tag/v1.91) from source. That build
reproduced all six earlier Dream and Prism modules byte for byte, but its own hash depends
on the compiler, so update the pin in the [contract](../tools/pc07_growth_contract_v1.py).

```console
python -B tools/build_pc07_growth_v1.py NAME
python -B tools/audit_pc07_growth_parity_v1.py --retail CLEAN --growth G1
python -B tools/pc07_level_up.py replay --ram zeros --growth G1 --p2 P2 --battery SRM --app MESEN --out OUT
python -B tools/pc07_level_up.py replay --ram ones --growth G1 --p2 P2 --battery SRM --app MESEN --out OUT
python -B tools/pc07_level_up.py verify --out OUT --report summary.json
```

g1 has SHA-256 `8e7b75f9847d360ec28c840807a3089fd4da2bd2e5e8c75f60fb53160691994d`. `SRM` is
the same 1,401 TP battery as the cast tests. The tool prepares every start from it by
changing only the listed XP, TP and Schala stats, then binds the sidecar again.

## Limits

- Prepared levels, stats and XP, with one encounter and one party order. No natural
  playthrough to a level, no award worth several levels, and no knocked-out Schala.
- The Windows launch path of the replay has not been run.

Still open, all inherited from p2:

- Schala earns no XP in reserve. The scan at `$C1F9EB` stops before character 7.
- Healing events skip her. Commands `$F8–$FA` run the loops at `$C28D05` and `$C28D45`, which
  stop at `$2830`, where her record starts. This comes from reading the code and has not been
  tried in the game.
- The equipment page still calls her Wings.
- She stands still while Crono and Marle celebrate a win.
- The save card lists only Crono and Marle.
