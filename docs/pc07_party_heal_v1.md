# Healing events restore Schala

**Evidence level** `verified-runtime` on the private h1 SNES diagnostic in Mesen 2.1.1.
This is a test checkpoint. The public download is unchanged.

Inns, healing lights and some story scenes restored everyone except Schala. h1 adds her.

| Case | Build | After healing |
| --- | --- | --- |
| `light` | h1 | All eight characters at full HP and MP. Schala has 780 HP and 95 MP |
| `control` | g1 | The original seven are full. Schala stays at 1 HP and 0 MP |
| `shelter` | h1 | Crono, Marle and Schala are full, and one Shelter is used |

Every case starts with all eight characters at 1 HP and 0 MP, standing by Gaspar at the End of
Time. The first two touch the healing light there. Each ran twice, with power-on RAM filled
with `$00` and with `$FF`, and the results agreed.

Shelters needed no fix. They work from the party list, which already includes her.

## How it works

Event commands `$F8`, `$F9` and `$FA` heal through two loops, at `$C28D05` for HP and `$C28D45`
for MP. The game uses them 37 times in 29 scenes. Both loops walk the seven original records and
stop at `$2830`, where Schala's record starts.

h1 changes 73 bytes of [g1](pc07_level_up_v1.md).

| Site | Change |
| --- | --- |
| `$C28D18`, `$C28D5F` | The last four bytes of each loop jump to the new code |
| `$4B5900` | 59 bytes of [new code](../asm/pc07_party_heal_v1.asm) |

When `$2830` holds character 7, the new code restores that record as well. HP goes through the
game's own routine, so the Gold and Silver Earrings count. Otherwise it changes nothing and
returns the same result as before.

## What the tests check

- **Offline.** The assembled routine runs in the [65816 interpreter](../tools/mini65816.py) for
  every possible first byte of the record. Only 7 leads to a write. The verifier rejects
  sessions with a changed record, item, Tech block, roster or event order.
- **With both private builds.** `audit` runs the real loops on 400 random parties, with and
  without the earrings. The builds agree on the original seven every time.
- **In the emulator.** The [observer](../tools/pc07_party_heal.lua) presses buttons and reads
  memory. The [verifier](../tools/pc07_party_heal.py) checks that each loop runs once and
  returns zero, that all eight records change only in current HP and MP, and that items,
  roster and the original Tech block stay the same.

## Reproduce and inspect

The [machine-readable report](../references/pc07_party_heal_v1.json) lists inputs, sources and
outputs by SHA-256. It contains no game files.

```console
python -B -m unittest discover -s tests -p "test_pc07_pa*.py"
```

The rest needs private g1 with its receipt, the Asar build described in the
[level-up notes](pc07_level_up_v1.md#reproduce-and-inspect), and the 1,401 TP battery.

```console
python -B tools/build_pc07_patch_v1.py party_heal NAME
python -B tools/pc07_party_heal.py audit --heal H1 --growth G1
python -B tools/pc07_party_heal.py replay --ram zeros --heal H1 --growth G1 --battery SRM --app MESEN --out OUT
python -B tools/pc07_party_heal.py replay --ram ones --heal H1 --growth G1 --battery SRM --app MESEN --out OUT
python -B tools/pc07_party_heal.py verify --out OUT --report summary.json
```

h1 has SHA-256 `0acf40514f9170629611c05d8f3322be28e0b79ecf3964fb8f7bc10daf389fcd`.

The [patch builder](../tools/build_pc07_patch_v1.py) is shared by small patches from here on.
Each one is a short [definition](../tools/pc07_patch_party_heal_v1.py) of its parent, new space
and exact replacements. The [contract](../tools/pc07_patch_contract_v1.py) pins and audits it.

## Limits

- One of the 37 commands was triggered in the game, and no inn was visited.
- Schala stood in the third party position. The code does not depend on it.
- The Item page's left panel calls her Wings and leaves out her small sprite, like the
  equipment page. [m1 fixes this](pc07_menus_v1.md).
