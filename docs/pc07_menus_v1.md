# Schala on every menu page

**Evidence level** `verified-runtime` on the private m1 SNES diagnostic in Mesen 2.1.1.
This is a test checkpoint. The public download is unchanged.

The menus were built for seven characters. This step began as a wrong name in two panels and
turned up places where the private builds crashed or lost a save. m1 fixes them, and Schala now
has her name and her small sprite on every page.

| Where | Before, on v1 | Now, on m1 |
| --- | --- | --- |
| Any Dual or Triple Tech list | The game crashed, whoever was selected | The lists open and match the original game's |
| The menu's Exchange page | The game froze when the cursor reached Schala | She can be selected, picked and cancelled |
| Shops | "Come on in!" and then a black screen | The shop opens, without her for now |
| Swapping Crono and Marle in the menu | The swap worked, and the next save silently wrote nothing | The menu refuses with its "no" sound |
| Item, equipment and target panels | "Wings", the player's name for the Epoch | "Schala" |
| Item, Tech and Exchange pages | No small sprite, or the caster's in her row | Her sprite in her own colours |

The Tech list crash came with the Dream Tech menu code, so p2, g1, h1 and v1 all have it. The
October 20 public download is older and does not. Its Exchange page and shops still use the
original slots and list for seven, and were not tested with Schala in the party.

## What was tested

| Case | What it does | Result |
| --- | --- | --- |
| `tour` | The status, equipment, item, Tech, settings and save pages, every row of the Tech page, Schala's and Ayla's lists, a Cure target page and the full exchange page | 22 pages. Twelve look exactly as on v1. The other ten differ only in her name and sprite |
| `exchange` | Selects Schala, picks her, cancels, picks again and tries to swap | The menu keeps running. v1 hangs |
| `swap` | Tries to swap Crono and Marle, then saves | Refused, and 45 bytes are saved. On v1 no byte is |
| `again` | Loads that save | The same party, records and items |
| `heal` | Schala at 40 HP takes a Tonic, then Marle's Cure 2 | 40, 90 and 780 HP, with the numbers over her sprite |
| `reserve` | Cancels a pick, puts Robo in her place, then scrolls the Tech page | Only her sprite differs from v1 |
| `combos` | Opens Dual and Triple lists for Crono and Lucca | Four lists are pixel-identical to the original game's. v1 crashes on the first |
| `world` | Uses the menu on the world map | The map is unchanged afterwards |
| `shop` | Buys a Tonic | It costs 10 G and the menu opens afterwards. v1 stays black |
| `without` | The same pages and a shop, with a save that loads without her | All 16 pages are identical to v1 |
| `random1` to `random8` | 144 random buttons each, six in the menu and two in the shop | Every page closes and the menu opens again |

Each ran twice, with power-on RAM filled with `$00` and with `$FF`, and the results agreed. With
the v1 and original-game controls that makes 56 sessions. Another 48 random sessions with other
seeds ended the same way and are not in the report.

The random buttons earned their place. They found the Dual Tech crash, and they found that the
first draft of this patch crashed when a pick was cancelled.

## How it works

m1 changes 818 bytes of [v1](pc07_victory_v1.md): 764 bytes of
[code](../asm/pc07_menus_v1.asm) at `$4B5A00`, thirteen small edits and the checksum. It uses no
new RAM.

**Her sprite.** The menus keep one sprite slot of `$40` bytes per character at `$1800`. Slot 7 is a
spare that shows whoever is casting, and character 7 landed on it with nothing loaded. She now
uses a ninth slot at `$1A00`. The original game animates that slot but never fills it. Her tiles
go to VRAM `$5000`, which every menu page leaves blank.

**Her colours.** All eight sprite palettes are taken, so she borrows one. The first choice is a
character who has not joined. With all eight, it is the one at the far end of the list, who is
never on screen with her because a page shows three neighbours at a time. The colours go back
before that character is drawn.

**Her name.** Name slot 7 holds the Epoch's name, which the player chooses. Her panels now copy the
fixed name at `$4A14A0`. The panels print five letters and a blank, so the sixth takes the
blank's place. The Epoch's name is never touched.

**Exchange.** The save code accepts only Crono first, Marle second and Schala third or in reserve.
The full exchange page already kept to that. The menu's own Exchange page now does too.

**Shops.** The shop's list has room for seven names and an end mark. With an eighth name there was
no end mark, and the shop never finished reading. Schala is taken off that list, which exists
only while the shop is open.

**Tech costs.** The Dual and Triple pages ask for a cost with a 16-bit accumulator. The routine
that added Schala's costs expected 8 bits. The processor then misread its instructions and
returned to a wrong address.

## What the tests check

- **Beside v1.** The [observer](../tools/pc07_menus.lua) records each page: the sprite slots, the
  records, bag and party, the page text, sprite colours, sprites and tiles, and one number for
  every 8 by 8 block of the picture. The [verifier](../tools/pc07_menus.py) allows a difference
  only in her name, her sprite with its two slots, and a row of colours nobody else is using.
- **Her looks.** v1 already drew her correctly on the full exchange page. Her tiles and colours on
  every other page must equal those.
- **Every party.** `audit` runs the borrowing and the shop list in a small interpreter for 768
  parties of one to eight. She never borrows from a neighbour, and the shop keeps everyone else
  in order. Smaller parties cannot be saved yet, so no emulator session covers them.
- **Offline.** The [unit tests](../tests/test_pc07_menus.py) feed the verifier made-up pages with
  one wrong record, slot, letter, sprite, tile, colour or picture block at a time.

## Reproduce and inspect

The [machine-readable report](../references/pc07_menus_v1.json) lists inputs, sources and
outputs by SHA-256. It contains no game files.

```console
python -B -m unittest discover -s tests -p "test_pc07_menus.py"
```

The rest needs private v1 with its receipt, the clean US ROM and the 1,401 TP battery.

```console
python -B tools/build_pc07_patch_v1.py menus NAME
python -B tools/pc07_menus.py replay --ram zeros --menus M1 --victory V1 --retail ROM --battery SRM --app MESEN --out OUT
python -B tools/pc07_menus.py replay --ram ones --menus M1 --victory V1 --retail ROM --battery SRM --app MESEN --out OUT
python -B tools/pc07_menus.py verify --out OUT --report summary.json
python -B tools/pc07_menus.py audit --menus M1
```

`--only` runs some of the cases. m1 has SHA-256
`7daed9ff22e9d88e3f416f22798e8943b5a1efc7ff3e2d7ab176bb223af4fb66`.

## Limits

- **Schala is not in the shop's row of characters.** The row has seven columns and seven palettes,
  and no shop sells anything she can wear. It needs to scroll once she has her own equipment.
- **The party order is as strict as before.** All eight have joined, Crono is first, Marle is
  second. The menu now says no instead of losing the save.
- The save card still lists only Crono and Marle.
- At low HP the others kneel on these pages (animation `$12`). She has no such pose yet and
  stands.
- A page that shows her can take one frame longer to open.
- One shop was visited. START was left out of the random buttons because it pauses the game.
