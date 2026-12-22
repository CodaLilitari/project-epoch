# Schala casts her last four Dream Techs

**Evidence level** `verified-runtime` on the private p2 SNES diagnostic in Mesen 2.1.1.
This is a test checkpoint. No ROM was edited and the public download is unchanged.

Schala loaded the save where she [learned Dreamfall](pc07_dream_mastery_v1.md), walked
to Truce Canyon and cast Silk Veil, Dream Mist, Reverie and Dreamfall in real battles.
Every cast hit the right targets, cost the right MP, released the battle queue and left
the party free to walk away.

| Case | Starts from | Casts | Schala's MP | Result |
| --- | --- | --- | --- | --- |
| `dreamfall` | 1,401 TP save | Dreamfall | 93 → 73 | 1,264 damage to both enemies, then an in-game save at Gaspar |
| `reload` | The save above | Dream Mist | 73 → 63 | 833 damage to both enemies |
| `reverie` | 1,401 TP save | Reverie | 93 → 78 | One enemy erased, the other still at 54 HP |
| `silk_veil` | 1,401 TP save | Silk Veil on Crono | 93 → 85 | Barrier set, and it wore off by itself 2,075 input polls after the cast |
| `chain` | 1,401 TP save | Silk Veil on herself, Reverie on the second enemy, Dreamfall on the last | 93 → 85 → 70 → 50 | All three in one battle |
| `mp19` | Prepared, 19 MP | Dreamfall, then Dream Mist | 19 → 19 → 9 | Dreamfall is greyed out and declined. The same turn still casts Dream Mist |
| `mp20` | Prepared, 20 MP | Dreamfall | 20 → 0 | 1,264 damage to both enemies |

Each case ran twice, once with power-on RAM filled with `$00` and once with `$FF`. The two
runs agreed on every target, MP value, damage number and battle event. Damage is the
pending amount at `$7EB328 + 4 × slot` when `$C1EC7F` applies it. Each Imp Ace has 54 HP,
so the HP change alone would hide it.

Reverie had only been seen failing against an immune Lavos arm. This is its first
confirmed effect on an ordinary enemy.

## What the test checks

The [Lua observer](../tools/pc07_dream_cast.lua) presses buttons and records state. It never
writes game memory or loads an emulator state. The [verifier](../tools/pc07_dream_cast.py)
judges the recorded files and can be rerun without an emulator.

1. The loaded records match the battery at publication and again before movement.
2. The menu row has the right spell, cost and affordability mark.
3. The cast passes through 13 battle steps, once each and in order, from menu row to
   released queue. MP is charged once. Allies keep their MP and HP. The target list,
   damage list, animation package and casting poses belong to that spell.
4. Victory awards 2 TP that mastery discards. No spell is learned twice, and the barrier
   does not outlive the battle.
5. All eight character records change only by MP and expected XP. Attack and maximum HP
   also move for the three active members until a menu recalculates them, Crono and Marle
   included. The original Tech block, roster and vehicle name stay byte-identical.
6. Crono walks and Schala follows him after the battle.
7. The saved file holds 73 MP and 1,401 TP. Its record equals the live one.

`mp19` and `mp20` change only Schala's current MP and the sidecar checksum in a disposable
copy of the save.

## Why Mesen's warnings and timing vary

The mastery report left [two questions open](pc07_dream_mastery_v1.md#open-observations).
Both come from Mesen filling RAM with new random bytes at each power-on.

- **The 29 shared warnings are the retail game's.** The untouched US ROM logged the same 29
  addresses while booting in five of five runs.
- **Their order depends on one byte.** `$FD:E03D` increments `$051D` without ever
  initializing it, then uses the lowest bit to pick which half of the graphics uploads
  goes first.
- **`$7E0575` is a retail read too.** The loop at `$D1:F2E6` checks eight flags from
  `$0521` in steps of 12. The last is still unset in Truce Canyon.
- **`$00051B`, `$00051C` and `$00051E`** appeared in three of eight random power-ons and in
  none of the four runs with fixed RAM.
- p2 changes no byte in `$FD:DC00–EBFF` or `$D1:F000–F5FF`, where this code lives.

Replaying the 500 TP earning route twelve times isolated the late commit. Eight random
power-ons committed at poll 10541 seven times and at 10540 once. Two runs with zeroed RAM
both gave 10540, and two with `$FF` both gave 10541. The only game byte that changed in
the saved slot was `$05E3`, the play clock's frame count. It is a copy of `$7E0400`.

Use `--snes.ramPowerOnState=AllZeros` or `AllOnes` when two traces need to match exactly.
Compare traces, not screenshots. Sprites and fades can differ between identical runs.

## Reproduce and inspect

The [machine-readable report](../references/pc07_dream_casts_v1.json) lists every input,
source and output by SHA-256. It contains no game files. The offline checks need no ROM.

```console
python -B -m unittest discover -s tests -p test_pc07_dream_cast.py
```

A replay needs the private p2 `diagnostic.sfc`, the `1400/earn/observed.srm` battery from
[`pc07_mastery.py`](../tools/pc07_mastery.py) and Mesen 2.1.1. Choose an output folder
outside Git.

```console
python -B tools/pc07_dream_cast.py replay --ram zeros --rom ROM --battery SRM --app MESEN --out OUT
python -B tools/pc07_dream_cast.py replay --ram ones --rom ROM --battery SRM --app MESEN --out OUT
python -B tools/pc07_dream_cast.py verify --out OUT --report summary.json
```

These sessions used the official Linux x64 build. First, two of the mastery sessions were
replayed on it, and their event traces, records and batteries matched the Windows
originals byte for byte. On Windows the launcher uses the existing
[runtime stager](../tools/epoch_mesen_runtime.py). That path has not been run yet.

`--only` runs selected cases. Run `dreamfall` before `reload`. If the computer is busy, Mesen
can stop a script that takes longer than a second. Rerun that case into a fresh folder
with fewer `--jobs`.

## Limits

- One encounter, one party order and one facing. No enemy attack landed during these
  sessions, so the protection Silk Veil gives was not measured.
- Reverie still draws Black Hole's circle around Schala. She can erase an enemy that is
  standing well outside it.
- Schala is missing from the save card, which lists only Crono and Marle.
- p2 withholds XP from Schala whenever an award would reach her next level, so she cannot
  level up. Her [authored growth data](schala_progression_foundation_v0.md) is not installed.

The next useful test is a level-up. It needs her own growth row in expanded storage, a
fight that crosses a level, and the same save and reload checks.
