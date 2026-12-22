# Schala learns Dreamfall

**Evidence level** `verified-runtime` on the private p2 SNES diagnostic in Mesen 2.1.1.
This is a test checkpoint. The public development download is unchanged.

Schala learned each of her final four Dream Techs from a two-TP victory. After
each victory the party returned to the End of Time and saved in slot one.
A fresh emulator process loaded that battery through Continue. The Tech menu
showed the new spell, and pressing Down past it returned the cursor to Starfall.

| New Tech | Threshold | Start and finish | TP to next | Learned | ID | MP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Silk Veil | 250 | 249 → 251 | 249 | 5 | `$84` | 8 |
| Dream Mist | 500 | 499 → 501 | 399 | 6 | `$85` | 10 |
| Reverie | 900 | 899 → 901 | 499 | 7 | `$86` | 15 |
| Dreamfall | 1,400 | 1,399 → 1,401 | 0 | 8 | `$87` | 20 |

Dreamfall set the mastery flag. Schala kept the extra point from the crossing
battle. A separate fresh load of that same save led to another two-TP win.
Her total stayed at 1,401. There was no second unlock, notification or save.

## What the test exercises

The [launcher and verifier](../tools/pc07_mastery.py) prepare four independent
copies of one pinned 99-TP test save. Each copy changes only Schala's cumulative
TP, learned count and mask, and the sidecar checksum. Each starts one point
short. This isolates the crossings, so a full playthrough to 1,400 TP remains
untested.

The [Lua script](../tools/pc07_mastery.lua) reads game state for timing and
drives the controller. It never writes game memory or restores emulator
states. The party is Crono, Marle and Schala. Each crossing checks the following.

1. The victory dispatch reaches party seat 2. The reward queue contains exactly
   one new ID at index 16. The learning message uses that same ID. We also
   visually reviewed all four private battle banners and menu captures.
2. The live record reaches the expected TP, remaining TP and mastery flag.
   The in-game save changes the learned count and mask at the slot-one sidecar
   commit. Both the cartridge checksum and the sidecar binding validate.
3. The saved battery matches the emulator's observed SRAM byte for byte. On a
   fresh boot the loaded character records, original Tech block, roster and
   Epoch name match the saved data at publication and again before movement.
4. The menu cursor visits every learned ID in order from `$80`, with costs
   8, 8, 8, 8, 8, 10, 15 and 20 MP through mastery. Unlearned rows stay empty.
   These checks cover selection. Casting and battle effects need separate tests.

The original 80 bytes at slot offset `$0430–$047F` stay intact, as do all nine
roster bytes, the six bytes of the player's Epoch name (Wings in this fixture)
and the other save slots. The seven original characters' records change only
for expected experience gains and the matching reduction in XP remaining.
The two active original characters gained 22 XP each and the reserves gained
16 each. No ROM edit was made. Vehicle flight, renaming and legacy equipment
were outside these routes.

## Reproduce and inspect

The [machine-readable report](../references/pc07_dream_mastery_v1.json)
identifies the exact inputs, sources, traces, screenshots and output batteries
by SHA-256. It contains no game files. The public checks work without a ROM.
Run them from the repository root with Python 3.11 or later.

```console
python -B -m unittest discover -s tests -p test_pc07_mastery.py
python -B -m unittest discover -s tests -p test_epoch_mesen_runtime.py
```

The emulator run requires the pinned private p2 `diagnostic.sfc`, the original
99-TP battery and a matching portable Windows Mesen setup including
`settings.json`. The public October preview cannot substitute for p2.
Choose a fresh output directory on a hard-link capable volume outside Git.
The [runtime helper](../tools/epoch_mesen_runtime.py) caches five write-protected
payloads once and isolates settings, profiles and saves for each launch.
Set the four PowerShell variables to your own paths before running these commands.

```powershell
python -B tools/pc07_mastery.py replay --rom "$rom" --seed "$seed" --app "$app" --out "$out"
python -B tools/pc07_mastery.py verify --out "$out" --report "$out/summary.json"
```

`replay` runs nine sessions and checks them. `verify` rechecks a retained run
without launching Mesen. Report paths must be new. Keep the session folders,
hard links, SRAM, screenshots and raw traces together in private storage.
Compare the game results across runs. Warning order, timestamps measured in
input polls and file digests can vary.

## Open observations

Both questions below were answered on December 21. See
[why the warnings and timing vary](pc07_dream_casts_v1.md#why-mesens-warnings-and-timing-vary).

All nine sessions exited with the observer's success code 64 and empty stderr.
They shared 29 CPU uninitialized-read notices, matching the address multiset
of the earlier p2 Prism Seed battle. The Dream Mist earning route also logged
`$00051B`, `$00051C` and `$00051E`. Its save committed one input poll later.
The repeat win also logged `$7E0575`. The cause and any relationship to timing
remain unresolved. All observed learning and persistence checks passed.

The next useful test is to cast each newly learned Tech from the reloaded save
and measure targeting, MP use, effects and return to control. Dreamfall is the
first candidate because its eighth row also exercises the mastery boundary.
