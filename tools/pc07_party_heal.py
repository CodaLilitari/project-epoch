"""Project Epoch. Heal the whole party at the End of Time and check who is restored.

`replay` runs three controller-driven Mesen sessions for one power-on RAM pattern.
`verify` rechecks both patterns from the saved files without starting an emulator.
`audit` runs the healing loops of both builds in a small interpreter on random records.
See docs/pc07_party_heal_v1.md.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import random
import re
import subprocess
from typing import NamedTuple

from mini65816 import Cpu
import pc07_dream_cast as cast
from pc07_dream_cast import LINUX_MESEN, MASTERED, PAYLOADS, RAM
import pc07_level_up as levels
from pc07_mastery import digest, envelope, need, number, write_json

OBSERVER = Path(__file__).with_suffix(".lua")
LUA_SHA = "2da47ec42991a6e73f5a5f29b5d740d0b715d546f9509f67a975fb8d2614a669"
ROMS = {"h1": "0acf40514f9170629611c05d8f3322be28e0b79ecf3964fb8f7bc10daf389fcd", "g1": levels.ROMS["g1"]}
PREPARED = "bddcd467186eae508d49c1998f775e004b31a50d999ed14747c8f1a0fe4d5875"  # everyone at 1 HP and 0 MP, Schala at 53 with her own stats
LIGHT = "2740!before 2741-2800:up 2810-2812:a 2890-2892:a 2940!after"
# X, the Item tab, down to the Shelter, choose it, confirm on the party, then close the menu.
SHELTER = "2740!before 2741-2743:x 2790-2792:right 2830-2832:a " + " ".join(
    f"{at}-{at+2}:down" for at in range(2870, 3024, 14)) + " 3050-3052:a 3100-3102:a 3150-3152:a 3200!healed 3210-3212:b 3270-3272:b 3330-3332:b 3420!after"
SHELTER_ID, SHELTER_SLOT = 0xC8, 11
GOLD, SILVER = 0xA1, 0xA0  # earrings that raise maximum HP by a half and a quarter


class Case(NamedTuple):
    rom: str
    keys: str
    healed: tuple  # the characters who must come back to full


EVERYONE = tuple(range(8))
CASES = {
    "light": Case("h1", LIGHT, EVERYONE),
    "control": Case("g1", LIGHT, EVERYONE[:7]),
    "shelter": Case("h1", SHELTER, (0, 1, 7)),
}


def weaken(seed):
    """The 1,401 TP battery with Schala's own stats and every character at 1 HP and 0 MP."""
    old, image = envelope(seed), bytearray(seed)
    for at in range(0x200, 0x430, 80):
        image[at+3:at+5], image[at+7:at+9] = b"\1\0", b"\0\0"
    record = bytearray(levels.caster(old.character_record, 53))
    record[3:5], record[7:9] = b"\1\0", b"\0\0"
    return levels.bind(old, bytes(image), bytes(record))


def restored(record):
    """The retail rule: base maximum HP plus the earring's share, at most 999, and maximum MP."""
    r, most = bytearray(record), number(record, 5)
    share = {GOLD: most >> 1, SILVER: most >> 2}.get(record[0x2A], 0)
    r[3:5] = min(999, most+share).to_bytes(2, "little")
    r[7] = r[9]
    return bytes(r)


def session(rom, app, folder, name, image, ram):
    case = CASES[name]
    need(digest(OBSERVER.read_bytes()) == LUA_SHA, "unreviewed observer")
    folder.mkdir(parents=True)
    exe, emulator = cast.stage(app, folder)
    battery = exe.parent/"Saves"/(rom.stem+".srm")
    battery.write_bytes(image)
    (folder/"observe.lua").write_bytes(OBSERVER.read_bytes())
    env = dict(cast.private_env(folder), EPOCH_OUT=str(folder), EPOCH_KEYS=case.keys)
    cmd = [str(exe), "--testRunner", "--timeout=170", "--doNotSaveSettings",
           "--debug.scriptWindow.allowIoOsAccess=true", "--snes.port1.type=SnesController",
           "--snes.ramPowerOnState="+RAM[ram][0], str(folder/"observe.lua"), str(rom)]
    with (folder/"stdout.log").open("xb") as so, (folder/"stderr.log").open("xb") as se:
        rc = subprocess.run(cmd, cwd=exe.parent, env=env, stdout=so, stderr=se, timeout=190,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
    if os.name != "nt":
        cast.drop_unpacked(exe.parent)
    files = {f.name: digest(f.read_bytes()) for f in folder.iterdir() if f.is_file()}
    write_json(folder/"run.json", dict(case=json.loads(json.dumps(case)), ram=ram, exit=rc, rom=ROMS[case.rom],
                                       emulator=emulator, outputs=files, input_sha256=digest(image),
                                       saved_sha256=digest(battery.read_bytes())))
    print(ram, name, rc, flush=True)
    need(rc == 64 and "failure.txt" not in files, f"{name} stopped early")


def replay(roms, seed_file, app, out, ram, jobs):
    for name, path in roms.items():
        need(path.name == "diagnostic.sfc" and digest(path.read_bytes()) == ROMS[name], f"expected the {name} build")
    need(not any((d/".git").exists() for d in (out, *out.parents)), "place sessions outside Git")
    seed = seed_file.read_bytes()
    need(digest(seed) == MASTERED, "expected the battery saved by pc07_mastery at 1,401 TP")
    image, root = weaken(seed), out/ram
    need(digest(image) == PREPARED, "prepared battery")
    root.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        cast.share_linux_mesen(app, root)
    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(lambda n: session(roms[CASES[n].rom], app, root/n, n, image, ram), CASES))
    need(all(digest(p.read_bytes()) == ROMS[n] for n, p in roms.items()) and seed_file.read_bytes() == seed, "immutable inputs")


def check(name, files):
    case, boot = CASES[name], files["boot.srm"]
    before, after = files["before.bin"], files["after.bin"]
    stored = [boot[0x200+80*i:0x250+80*i] for i in range(7)]+[envelope(boot).character_record]
    need(before[:640] == b"".join(stored) and before[640:720] == boot[0x430:0x480], "loaded records")
    final = [restored(r) if i in case.healed else r for i, r in enumerate(stored)]
    need(after[:640] == b"".join(final), "restored records")
    need(after[640:735] == before[640:735], "original Tech block, roster or vehicle name")
    rows = list(csv.DictReader(files["events.tsv"].decode("ascii").splitlines(), delimiter="\t"))
    events = [(r["event"], r["result"]) for r in rows]
    bag, left = bytearray(before[735:]), after[735:]
    if name == "shelter":
        need(events == [("before", ""), ("healed", ""), ("after", "")], "a Shelter does not use the event loops")
        need(bag[SHELTER_SLOT] == SHELTER_ID, "the Shelter's place in the bag")
        bag[256+SHELTER_SLOT] -= 1
    else:
        need(events == [("before", ""), ("hp", ""), ("hp done", "0"), ("mp", ""), ("mp done", "0"), ("after", "")],
             "one pass of each loop, both returning zero")
    need(bag == left, "items")
    need(all(files[f"{n}.png"].startswith(b"\x89PNG") for n in ("before", "after")), "pictures")
    return dict(restored=list(case.healed), schala_hp=number(final[7], 3), schala_mp=final[7][7],
                hp=[number(r, 3) for r in final], mp=[number(r, 7) for r in final])


def verify(out):
    need(digest(OBSERVER.read_bytes()) == LUA_SHA, "observer changed")
    cases, emulators = {}, []
    for ram in RAM:
        for name, case in CASES.items():
            folder = out/ram/name
            receipt = json.loads((folder/"run.json").read_bytes())
            files = {n: (folder/n).read_bytes() for n in receipt["outputs"]}
            boot, saved = files["boot.srm"], files["observed.srm"]
            need(receipt == dict(case=json.loads(json.dumps(case)), ram=ram, exit=64, rom=ROMS[case.rom],
                                 emulator=receipt["emulator"], input_sha256=PREPARED, saved_sha256=digest(saved),
                                 outputs={n: digest(raw) for n, raw in files.items()}), f"{name} receipt")
            need(receipt["emulator"] in (PAYLOADS, {"Mesen": LINUX_MESEN}), "Mesen build")
            need(digest(boot) == PREPARED and saved == boot and digest(files["observe.lua"]) == LUA_SHA, f"{name} inputs")
            need("failure.txt" not in files and not files["stderr.log"], f"{name} emulator errors")
            need(files["power.bin"] == bytes([RAM[ram][1]])*256, f"{name} power-on RAM")
            log = [line for line in files["stdout.log"].decode("ascii").split("\n") if line.strip()]
            need(all(re.fullmatch(r"\[CPU\] Uninitialized memory read: \$[0-9A-F]{6}\r?", line) for line in log),
                 f"{name} unexpected Mesen output")
            entry = cases.setdefault(name, dict(rom=case.rom, runs={}))
            entry["runs"][ram] = dict(check(name, files), trace_sha256=digest(files["events.tsv"]),
                                      receipt_sha256=digest((folder/"run.json").read_bytes()), uninitialized_reads=len(log))
            emulators.append(receipt["emulator"])
    need(all(e == emulators[0] for e in emulators), "one Mesen build per report")
    tools = ("pc07_party_heal.lua", "pc07_party_heal.py", "mini65816.py", "pc07_level_up.py", "pc07_dream_cast.py", "pc07_mastery.py",
             "schala_progression.py", "epoch_mesen_runtime.py", "schala_sidecar_v2.py", "schala_sidecar.py")
    return dict(
        schema="pc07_party_heal_v1", evidence_level="verified-runtime", reproduce="docs/pc07_party_heal_v1.md",
        scope="The End of Time's healing light and a Shelter, each from a fresh emulator process and repeated with "
              "power-on RAM filled with $00 and with $FF.",
        limits="One of the game's 37 healing commands. They all run the two loops tested here. Schala in the third "
               "party position. No inn visited.",
        roms=ROMS, battery_sha256=MASTERED, prepared_sha256=PREPARED, mesen_version="2.1.1",
        emulator_sha256=emulators[0], source_sha256={n: digest(OBSERVER.with_name(n).read_bytes()) for n in tools},
        cases=cases)


def heal(rom, records):
    """Both party loops, entered as the event dispatcher enters them. `rom` maps $C0-$FF and $40-$7D."""
    cpu = Cpu(lambda a: rom[a & 0x3FFFFF if a >= 0xC00000 else a], wide="", d=0x400)
    cpu.ram[0x2600:0x2880] = b"".join(records)
    for entry in (0xC28D05, 0xC28D45):
        cpu.status(0x30)
        cpu.push(0x8C4C, 2)  # the dispatcher's return address, minus one
        cpu.pc = entry
        cpu.run(0xC28C4D)
        need((cpu.a, cpu.s, cpu.d, cpu.dbr) == (0, 0x6D8, 0x400, 0x7E), "result, stack or bank registers")
    need(all(0x2600 <= at < 0x2880 or 0x6C0 <= at < 0x6D9 for at in cpu.written), "stray write")
    return [bytes(cpu.ram[0x2600+80*i:0x2650+80*i]) for i in range(8)]


def audit(roms, rounds=400):
    images = {name: path.read_bytes() for name, path in roms.items()}
    need(all(digest(raw) == ROMS[name] for name, raw in images.items()), "expected builds")
    rng = random.Random(7)
    for i in range(rounds):
        records = [bytearray(rng.randbytes(80)) for _ in range(8)]
        for pc, r in enumerate(records):
            r[0] = pc if pc < 7 or i % 4 else rng.choice((0, 3, 6, 8, 0x80, 0xFF))  # sometimes not her record
            r[5:7] = rng.randint(1, 999).to_bytes(2, "little")
            r[0x2A] = rng.choice((GOLD, SILVER, 0x9F, r[0x2A]))
        records = [bytes(r) for r in records]
        full = [restored(r) for r in records]
        hers = full[7] if records[7][0] == 7 else records[7]
        need(heal(images["g1"], records) == full[:7]+[records[7]], "the retail loops")
        need(heal(images["h1"], records) == full[:7]+[hers], "the patched loops")
    print(f"{rounds} random parties healed the same way by both builds, except for her record.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("replay")
    for option in ("heal", "growth", "battery", "app"):
        run.add_argument("--"+option, type=Path, required=True)
    run.add_argument("--ram", choices=RAM, required=True)
    run.add_argument("--jobs", type=int, default=3)
    compare = commands.add_parser("audit")
    for option in ("heal", "growth"):
        compare.add_argument("--"+option, type=Path, required=True)
    check_parser = commands.add_parser("verify")
    check_parser.add_argument("--report", type=Path, help="new summary JSON, never overwritten")
    for sub in (run, check_parser):
        sub.add_argument("--out", type=Path, required=True, help="private session root")
    args = parser.parse_args()
    if args.action == "audit":
        audit({"h1": args.heal, "g1": args.growth})
        return
    out = args.out.resolve()
    if args.action == "replay":
        roms = {"h1": args.heal.resolve(), "g1": args.growth.resolve()}
        replay(roms, args.battery.resolve(), args.app.resolve(), out, args.ram, args.jobs)
        return
    report = verify(out)
    if args.report:
        write_json(args.report, report)
    print(f"Verified {len(CASES)} cases on {len(RAM)} power-on RAM patterns.")


if __name__ == "__main__":
    main()
