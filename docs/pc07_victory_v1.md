# Schala's victory pose

**Evidence level** `verified-runtime` on the private v1 SNES diagnostic in Mesen 2.1.1.
This is a test checkpoint. The public download is unchanged.

When a battle is won, Schala turns once through the four facings, brings her hands together and
closes her eyes. She holds that while the rewards scroll. Until now she stood still. Andrei chose
the pose on December 22 from three trials recorded in real battles.

| Case | Build | Result |
| --- | --- | --- |
| `win` | v1 | She plays all seven steps on schedule beside Crono and Marle |
| `control` | h1 | The same battle. She stays in her idle frame, and everything else is identical |
| `picked` | v1 | On the party exchange screen she repeats the gesture while she is picked |
| `picked_control` | h1 | She stands still. The other characters' sprites behave the same |

Each ran twice, with power-on RAM filled with `$00` and with `$FF`, and the results agreed.

## How it works

The victory scene at `$C1356D` plays animation `$0A` for every fighter still standing. It reads
eight frame numbers for the direction they face and eight durations. Hers only held an idle
frame. v1 writes the same steps for all four directions, so she always ends facing the screen.

| Step | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pose | Front | Right | Back | Left | Front | Hands together | Eyes closed |
| Frame | 1 | 3 | 0 | 2 | 1 | 30 | 35 |
| Duration | 8 | 8 | 8 | 8 | 8 | 14 | held |

Only frame 35 is new. It is her front casting frame with the eyes closed, drawn by Red (Claude)
in her installed palette. v1 changes 337 bytes of [h1](pc07_party_heal_v1.md): the four
direction tables, the durations, one assembly record at `$421578` and eight tiles at `$4231C0`.

Lucca, Robo, Ayla and Magus also turn before their pose. Crono, Marle and Frog put their
weapons away first.

The exchange screen and shops play entry `$0B`, the second half of the same bytes. The exchange
screen repeats it for the picked character. Shops use it for anyone who can equip the selected
item.

## The alternate

A curtsy is kept ready as `victory_curtsy`. It takes the same turn, then lifts her robe at both
sides and bows her head. It has two new frames, changes the same tables, and won a real battle as
a trial. The tests above cover only the chosen pose.

```console
python -B tools/build_pc07_patch_v1.py victory_curtsy NAME
```

Its build has SHA-256 `7773341430b876d2e1dd6ecc0babebf8d269413c349a2a36edb11a141bbc2731`. Both
start from h1, so later patches need rebuilding if the pose changes.

## What the tests check

- **Offline.** Made-up figures survive the packing into 16×16 sprite pieces. Both victories
  change the same tables. The verifier rejects a wrong frame, a wrong duration, a change to
  Crono or Marle, or different battle results.
- **In the emulator.** The [observer](../tools/pc07_victory.lua) records each fighter's steps and
  each menu sprite. The [verifier](../tools/pc07_victory.py) compares them with the table and
  with h1. The battle's results, saved data and party stay identical.
- **By eye and by pixel.** In both captures all 388 pixels of the held pose match the drawing.

## Reproduce and inspect

The [machine-readable report](../references/pc07_victory_v1.json) lists inputs, sources and
outputs by SHA-256. It contains no game files.

```console
python -B -m unittest discover -s tests -p "test_pc07_victory.py"
```

The rest needs private h1 with its receipt, the two drawings and the 1,401 TP battery. The
drawings are built on her retail sprite's pixels, so they stay out of Git.

```console
python -B tools/build_pc07_patch_v1.py victory NAME
python -B tools/pc07_victory.py replay --ram zeros --victory V1 --heal H1 --battery SRM --app MESEN --out OUT
python -B tools/pc07_victory.py replay --ram ones --victory V1 --heal H1 --battery SRM --app MESEN --out OUT
python -B tools/pc07_victory.py verify --out OUT --report summary.json
```

v1 has SHA-256 `4dd69e7f9e94b085c12261b75cbadd9feeb9fcbbde3706126ec7099cfdf937a7`.

## Limits

- She faced up when the battle ended. The other three directions hold the same bytes and were
  not each played.
- No shop was visited, and nobody was knocked out at the end of the battle.
