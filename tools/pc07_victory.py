"""Project Epoch. Win a battle and pick Schala on the exchange screen, and check the victory pose she plays.

`replay` runs four controller-driven Mesen sessions for one power-on RAM pattern.
`verify` rechecks both patterns from the saved files without starting an emulator.
See docs/pc07_victory_v1.md.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path

import pc07_dream_cast as cast
from pc07_dream_cast import MASTERED, RAM
import pc07_level_up as levels
from pc07_mastery import digest, envelope, need, write_json
import pc07_party_heal as heal
from pc07_patch_victory_v1 import PATCH
import pc07_session as session

OBSERVER = Path(__file__).with_suffix(".lua")
LUA_SHA = "d9561002aadc44e20713eae8f19f86b3c8075ea2e750bad952d5b969c02abe9c"
ROMS = {"v1": "4dd69e7f9e94b085c12261b75cbadd9feeb9fcbbde3706126ec7099cfdf937a7", "h1": heal.ROMS["h1"]}
PREPARED = "b54bc4db8ee40facaa31a9aa6147e1bf1344f9e882fc60ed053f9f7547312fdf"  # Schala at 53 with her own stats
EXCHANGE = "2740-2742:y 2810-2812:down 2840-2842:down 2880-2882:a 2960!picked 3040-3042:b 3080-3082:b 3160!end"
CASES = {"win": ("v1", ""), "control": ("h1", ""), "picked": ("v1", EXCHANGE), "picked_control": ("h1", EXCHANGE)}
SCRIPTS = {"observe.lua": LUA_SHA, "route.lua": cast.LUA_SHA}
FRAMES, DURATIONS = (bytes.fromhex(edit[3]) for edit in (PATCH.edits[0], PATCH.edits[-1]))
SCHALA, BANK, PICKED = 2, 0x42, 0x0B


def scripts(name):
    return {n: sha for n, sha in SCRIPTS.items() if n == "observe.lua" or not CASES[name][1]}


def replay(roms, seed_file, app, out, ram, jobs):
    for name, path in roms.items():
        need(path.name == "diagnostic.sfc" and digest(path.read_bytes()) == ROMS[name], f"expected the {name} build")
    need(not any((d/".git").exists() for d in (out, *out.parents)), "place sessions outside Git")
    seed, root = seed_file.read_bytes(), out/ram
    need(digest(seed) == MASTERED, "expected the battery saved by pc07_mastery at 1,401 TP")
    old = envelope(seed)
    image = levels.bind(old, seed, levels.caster(old.character_record, 53))
    need(digest(image) == PREPARED, "prepared battery")
    root.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        cast.share_linux_mesen(app, root)
    sources = {"observe.lua": OBSERVER.read_bytes(), "route.lua": cast.OBSERVER.read_bytes()}
    need({n: digest(raw) for n, raw in sources.items()} == SCRIPTS, "unreviewed observer")

    def run(name):
        rom, keys = CASES[name]
        env = dict(EPOCH_KEYS=keys) if keys else dict(EPOCH_ROUTE=str(root/name/"route.lua"), EPOCH_CASTS="87", EPOCH_AFTER="")
        session.play(roms[rom], app, root/name, image, ram, {n: sources[n] for n in scripts(name)}, env, list(CASES[name]))

    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(run, CASES))
    need(all(digest(p.read_bytes()) == ROMS[n] for n, p in roms.items()) and seed_file.read_bytes() == seed, "immutable inputs")


def table(raw):
    return list(csv.DictReader(raw.decode("ascii").splitlines(), delimiter="\t"))


def poses(files):
    """Each seat's (video frame, step, picture) triples between the engine's start and end of the scene."""
    rows = table(files["poses.tsv"])
    need([r["event"] for r in (rows[0], rows[-1])] == ["start", "end"] and all(r["event"] == "pose" for r in rows[1:-1]),
         "one victory scene")
    return {seat: [(int(r["frame"]), int(r["step"]), int(r["picture"])) for r in rows[1:-1] if r["seat"] == str(seat)]
            for seat in range(3)}, int(rows[-1]["frame"]), {r["facing"] for r in rows[1:-1] if r["seat"] == str(SCHALA)}


def planned(start):
    """What the engine makes of eight frames and eight durations: a step lasts twice half its duration, rounded down."""
    out, at = [], start
    for step, (picture, duration) in enumerate(zip(FRAMES, DURATIONS)):
        if not duration >> 1:
            break
        out.append((at, step, picture))
        at += 2*(duration >> 1)
    return out


def check_win(files, control):
    seen, end, facing = poses(files)
    before, end_before, facing_before = poses(control)
    need(seen[0] == before[0] and seen[1] == before[1] and end == end_before, "Crono's and Marle's poses")
    [turned] = facing
    need(facing == facing_before and before[SCHALA] == [(before[SCHALA][0][0], 0, int(turned))], "her idle frame on h1")
    need(seen[SCHALA] == planned(before[SCHALA][0][0]), "her victory")
    need(all(files[n] == control[n] for n in ("post.bin", "home.bin", "observed.srm")), "battle results differ")
    need(all(files[f"v_{t:03d}.png"].startswith(b"\x89PNG") for t in range(2, 172, 2)), "pictures")
    return dict(facing=int(turned), scene_frames=end, poses=[list(p) for p in seen[SCHALA]])


def picks(files):
    """The exchange screen's sprites: hers by its bank, then everyone else's rows."""
    rows = [{k: int(v) for k, v in r.items()} for r in table(files["poses.tsv"])]
    hers = [(r["poll"], r["step"], r["picture"]) for r in rows if r["bank"] == BANK and r["animation"] == PICKED]
    return hers, [r for r in rows if r["bank"] != BANK]


def check_picked(files, control):
    (hers, others), (before, others_before) = picks(files), picks(control)
    need(others == others_before, "the other characters on the exchange screen")
    need(before and len({p for _, _, p in before}) == 1, "she stands still on h1")
    loop, lengths = list(FRAMES[4:7]), list(DURATIONS[4:7])
    need(len(hers) >= 7 and [p for _, _, p in hers] == [loop[i % 3] for i in range(len(hers))]
         and [s for _, s, _ in hers] == [i % 3 for i in range(len(hers))], "her pose repeats")
    gaps = [b[0]-a[0] for a, b in zip(hers, hers[1:])]
    need(gaps == [lengths[i % 3] for i in range(len(gaps))], "how long each frame lasts")
    need(all(files[f"{n}.bin"] == control[f"{n}.bin"] for n in ("picked", "end")) and files["picked.bin"] == files["end.bin"],
         "records, party or vehicle name")
    need(files["observed.srm"] == files["boot.srm"] and files["picked.png"].startswith(b"\x89PNG"), "battery or picture")
    return dict(frames=loop, durations=lengths, repeats=len(hers)//3)


def verify(out):
    need(digest(OBSERVER.read_bytes()) == LUA_SHA, "observer changed")
    cases, emulators = {}, []
    for ram in RAM:
        files, runs = {}, {}
        for name, (rom, _) in CASES.items():
            files[name], runs[name], emulator = session.recheck(out/ram/name, list(CASES[name]), ram, ROMS[rom], PREPARED,
                                                                scripts(name))
            emulators.append(emulator)
        runs["win"].update(check_win(files["win"], files["control"]))
        runs["picked"].update(check_picked(files["picked"], files["picked_control"]))
        for name, (rom, _) in CASES.items():
            cases.setdefault(name, dict(rom=rom, runs={}))["runs"][ram] = runs[name]
    need(all(e == emulators[0] for e in emulators), "one Mesen build per report")
    tools = ("pc07_victory.lua", "pc07_victory.py", "pc07_session.py", "pc07_patch_victory_v1.py", "pc07_party_heal.py",
             "pc07_level_up.py", "pc07_dream_cast.lua", "pc07_dream_cast.py", "pc07_mastery.py", "schala_progression.py",
             "epoch_mesen_runtime.py", "schala_sidecar_v2.py", "schala_sidecar.py")
    return dict(
        schema="pc07_victory_v1", evidence_level="verified-runtime", reproduce="docs/pc07_victory_v1.md",
        scope="One won battle and one pick on the exchange screen, each beside the build without the pose, from fresh "
              "emulator processes and repeated with power-on RAM filled with $00 and with $FF.",
        limits="One facing in battle. The tables for all four facings hold the same eight bytes. No shop visited.",
        roms=ROMS, battery_sha256=MASTERED, prepared_sha256=PREPARED, animation=dict(frames=list(FRAMES), durations=list(DURATIONS)),
        mesen_version="2.1.1", emulator_sha256=emulators[0],
        source_sha256={n: digest(OBSERVER.with_name(n).read_bytes()) for n in tools}, cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("replay")
    for option in ("victory", "heal", "battery", "app"):
        run.add_argument("--"+option, type=Path, required=True)
    run.add_argument("--ram", choices=RAM, required=True)
    run.add_argument("--jobs", type=int, default=2)
    check = commands.add_parser("verify")
    check.add_argument("--report", type=Path, help="new summary JSON, never overwritten")
    for sub in (run, check):
        sub.add_argument("--out", type=Path, required=True, help="private session root")
    args = parser.parse_args()
    out = args.out.resolve()
    if args.action == "replay":
        roms = {"v1": args.victory.resolve(), "h1": args.heal.resolve()}
        replay(roms, args.battery.resolve(), args.app.resolve(), out, args.ram, args.jobs)
        return
    report = verify(out)
    if args.report:
        write_json(args.report, report)
    print(f"Verified {len(CASES)} cases on {len(RAM)} power-on RAM patterns.")


if __name__ == "__main__":
    main()
