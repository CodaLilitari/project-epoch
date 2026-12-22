"""Project Epoch. Level Schala up in real battles on the private growth build and check every number.

`replay` runs ten controller-driven Mesen sessions for one power-on RAM pattern.
`verify` rechecks both patterns from the saved files without starting an emulator.
`convert` writes a copy of a p2 battery in which Schala has her authored caster stats.
See docs/pc07_level_up_v1.md.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import subprocess
from typing import NamedTuple

from inspect_ct_srm import inspect_slot, slot_checksum
import pc07_dream_cast as cast
from pc07_dream_cast import LINUX_MESEN, MASTERED, PAYLOADS, RAM, STALE, STEPS, numbers
import pc07_mastery as mastery
from pc07_mastery import codec, digest, envelope, mask, need, number, snapshot, write_json
import schala_progression as progression

OBSERVER = Path(__file__).with_suffix(".lua")
LUA_SHA = "18ee221821eaa5a3649864862e2fdf07d5859652c9bb7f6f66b290beec590b64"
ROMS = {"g1": "8e7b75f9847d360ec28c840807a3089fd4da2bd2e5e8c75f60fb53160691994d", "p2": mastery.ROM}
# HP, MP and stat growth, then the shared XP curve. The same 368 bytes in retail, p2 and g1.
TABLES_AT, TABLES_SHA = 0x0C258A, "eb0dadc5f667e359a439a7f381a71c3b2db86c2e7482eb0bda788add4f95dbc1"
DESIGN = progression.descriptor_from_content(progression.load_content())
ROW = bytes((*DESIGN.hp_growth, *DESIGN.mp_growth, *DESIGN.stat_growth))
LIVE = (0x0B, 0x0C, 0x0D, 0x0F, 0x10, 0x0E, 0x11)  # in growth order: Power Stamina Speed Hit Evade Magic MDef
POWER = {0x85: 25, 0x87: 38}  # Dream Mist and Dreamfall, the same power bytes as Magus's Techs
PARTY, RESERVE = (0, 1, 7), (2, 3, 4, 5, 6)
AWARD, SHARE = 22, 16  # XP for each fighter and each reserve
SCHALA = "44524706"  # her name at $47:5244, six letters
STATUS_KEYS = "2740:x 2810:a 2880:down 2940:down 3000!status"


class Case(NamedTuple):
    rom: str
    start: object      # her level with caster stats, "donor" for the stats p2 gave her, or a case that saved
    left: tuple = ()   # (character, XP still needed) pairs
    casts: str = "87"
    after: str = ""    # "save" in the game, or "status" to open her page instead of fighting
    tp: int = 1401


THREE = ((0, 10), (1, 22), (7, 5))
CASES = {
    "short": Case("g1", 53, ((7, 23),)),
    "exact": Case("g1", 53, ((7, 22),), after="save"),
    "party": Case("g1", 53, THREE),
    "control": Case("p2", 53, THREE),
    "bracket": Case("g1", 30, ((7, 22),)),
    "cap": Case("g1", 98, ((7, 22),)),
    "learn": Case("g1", 53, ((7, 22),), casts="85", tp=1399),
    "old_save": Case("g1", "donor", ((7, 22),)),
    "status": Case("g1", "exact", after="status"),
    "again": Case("g1", "exact"),
}
PREPARED = {
    "short": "57f3605235bab70530965932d79f2b2d1af48640793f9b13ae766fe38c611c78",
    "exact": "bb9f10e77309ee7833b76e807952941b5d13b132a89512a9c286901f165757a5",
    "party": "fb7916bf208c457c5c90ceb9244e5cb90afc3fb287a972bc37b5276b45832f3f",
    "control": "fb7916bf208c457c5c90ceb9244e5cb90afc3fb287a972bc37b5276b45832f3f",
    "bracket": "e949bfb8750dc4255ee4c5de27a654f84ee67efb9a0b09f4996b39ab3a1ec714",
    "cap": "5942eb6b4f8662ebc6c1ce3d9f593990493541b97716bec1994ce499bbef39d5",
    "learn": "f672f37f1a9cc56491b067bf8bb71ec58b42ff268d3190d7cc4990faf216280b",
    "old_save": "415815f36573f4afab41e51fa10d6de55f6e3a292f1bb6bab56917776f1c2cb8",
}


def put(record, offset, value, size=2):
    record[offset:offset+size] = value.to_bytes(size, "little")


# The retail rules, with Schala's row.

class Tables:
    def __init__(self, raw):
        need(digest(raw) == TABLES_SHA, "retail growth tables")
        self.raw, self.xp = raw, [number(raw, 168+2*i) for i in range(100)]

    def row(self, pc):
        raw = self.raw
        return ROW if pc == 7 else raw[8*pc:8*pc+8]+raw[56+8*pc:64+8*pc]+raw[112+7*pc:119+7*pc]


def grow(record, row):
    """The level-up formula, once the level byte has been raised."""
    r, level = bytearray(record), record[18]
    for field, pairs, most in ((5, row[:8], 999), (9, row[8:16], 99)):
        gain = next((g for last, g in zip(pairs[::2], pairs[1::2]) if level <= last), 0)
        put(r, field, min(most, number(r, field)+gain))
    for i, (rate, live) in enumerate(zip(row[16:], LIVE)):
        if i != 2:  # Speed never grows
            r[live] = min(99, r[0x2F+i]+rate*(level-1)//100)
    r[0x0D] = min(50, r[0x0D])
    return bytes(r)


def win(record, award, tables, reserve=False):
    """A character's share of a victory: the final record and each pass of the game's level loop."""
    r, row, passes = bytearray(record), tables.row(record[0]), []
    put(r, 19, min(9999999, number(r, 19, 3)+award), 3)
    while not passes or award and not reserve:  # a reserve gets a single pass
        level, left = r[18], number(r, 43)
        crossed = level < 99 and award >= left
        if crossed:
            award -= left
            r[18] = level+1
            put(r, 43, 0 if level == 98 else tables.xp[level+1])
        else:
            put(r, 43, 0 if level == 99 else left-award)
            award = 0
        before = bytes(r)
        if crossed:
            r = bytearray(grow(before, row))
        passes.append((int(crossed), award, before, bytes(r)))
    return bytes(r), passes


def dress(record, worn):
    """What opening a menu recomputes, given a record with the same equipment."""
    r = bytearray(record)
    # Attack is (5 * weapon + 12 * Power) / 9. Rounding can hide one point of the weapon's value.
    weapon = max((w for w in range(256) if min(255, (5*w+12*worn[0x36])//9) == worn[0x3D]), default=None)
    need(weapon is not None and all(worn[i] >= worn[i-0x2B] for i in range(0x36, 0x3D)) and worn[0x3E] >= worn[0x37],
         "her equipment values are out of date, so save the game once from the menu first")
    for i in range(0x36, 0x3D):
        r[i] = min(99, r[i-0x2B]+worn[i]-worn[i-0x2B])
    r[0x3D] = min(255, (5*weapon+12*r[0x36])//9)
    r[0x3E] = min(255, r[0x37]+worn[0x3E]-worn[0x37])
    r[0x3F:0x41] = r[5:7]
    return bytes(r)


# Prepared saves.

def caster(record, level):
    """The same record with her authored baselines and the stats they give at `level`."""
    design = progression.project_level(level, DESIGN)
    r = bytearray(record)
    r[18] = level
    for field, value in ((3, "hp"), (5, "hp"), (7, "mp"), (9, "mp")):
        put(r, field, design[value])
    for i, (name, live) in enumerate(zip(progression.STAT_NAMES, LIVE)):
        r[live] = design["stats"][name]
        r[0x2F+i] = DESIGN.base_stats[i] if i != 2 else 0  # the Speed baseline only counts Tabs
    return dress(r, record)


def needing(record, left):
    r = bytearray(record)
    put(r, 19, number(r, 19, 3)+number(r, 43)-left, 3)
    put(r, 43, left)
    return bytes(r)


def bind(old, image, record):
    """Install her changed record and bind the sidecar to the slot as it now stands."""
    raw, slot, count = bytearray(image), image[:0xA00], 8 if record[2] & 16 else 7
    put(raw, 0x1FF0, slot_checksum(slot))
    value = replace(old, character_record=record, tech_progress=count, learned_mask=mask(count),
                    vanilla_slot_checksum=number(raw, 0x1FF0), binding_digest=codec.slot_binding_digest(slot, 1))
    result = codec.install_sidecar_v2(bytes(raw), 1, codec.encode_sidecar_v2(value, slot))
    need(inspect_slot(result, 1)["valid"] and envelope(result) == value, "prepared battery")
    return result


def prepare(seed, case, tables):
    old = envelope(seed)
    record, image = old.character_record, bytearray(seed)
    if case.start != "donor":
        record = bytearray(caster(record, case.start))
        put(record, 19, sum(tables.xp[1:case.start]), 3)
        put(record, 43, tables.xp[case.start])
    if case.tp != 1401:
        record = bytearray(record)
        record[2] &= ~16
        put(record, 22, case.tp, 3)
        put(record, 45, 1400-case.tp)
    for pc, left in case.left:
        if pc == 7:
            record = needing(record, left)
        else:
            at = 0x200+80*pc
            image[at:at+80] = needing(image[at:at+80], left)
    return bind(old, bytes(image), bytes(record))


def convert(source, target):
    image = source.read_bytes()
    old = envelope(image)
    with target.open("xb") as f:
        f.write(bind(old, image, caster(old.character_record, old.character_record[18])))


# Sessions.

def session(rom, app, folder, case, image, ram):
    need(digest(OBSERVER.read_bytes()) == LUA_SHA and digest(cast.OBSERVER.read_bytes()) == cast.LUA_SHA, "unreviewed observer")
    folder.mkdir(parents=True)
    exe, emulator = cast.stage(app, folder)
    battery = exe.parent/"Saves"/(rom.stem+".srm")
    battery.write_bytes(image)
    (folder/"observe.lua").write_bytes(OBSERVER.read_bytes())
    env = dict(cast.private_env(folder), EPOCH_OUT=str(folder))
    if case.after == "status":
        env["EPOCH_KEYS"] = STATUS_KEYS
    else:
        (folder/"route.lua").write_bytes(cast.OBSERVER.read_bytes())
        env.update(EPOCH_ROUTE=str(folder/"route.lua"), EPOCH_CASTS=case.casts, EPOCH_AFTER=case.after)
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
    print(ram, folder.name, rc, flush=True)
    need(rc == 64 and "failure.txt" not in files, f"{folder.name} stopped early")


def replay(roms, seed_file, app, out, ram, jobs, only):
    for name, path in roms.items():
        need(path.name == "diagnostic.sfc" and digest(path.read_bytes()) == ROMS[name], f"expected the {name} build")
    need(not any((d/".git").exists() for d in (out, *out.parents)), "place sessions outside Git")
    seed = seed_file.read_bytes()
    need(digest(seed) == MASTERED, "expected the battery saved by pc07_mastery at 1,401 TP")
    raw = roms["g1"].read_bytes()[TABLES_AT:TABLES_AT+368]
    tables, root = Tables(raw), out/ram
    root.mkdir(parents=True, exist_ok=True)
    (out/"growth_tables.bin").write_bytes(raw)
    if os.name != "nt":
        cast.share_linux_mesen(app, root)

    def run(name):
        case = CASES[name]
        if case.start in CASES:
            image = (root/case.start/"observed.srm").read_bytes()
        else:
            image = prepare(seed, case, tables)
            need(digest(image) == PREPARED[name], f"{name} prepared battery")
        session(roms[case.rom], app, root/name, case, image, ram)

    with ThreadPoolExecutor(jobs) as pool:
        for chained in (False, True):  # status and again start from the save that exact makes
            list(pool.map(run, [n for n in only or CASES if (CASES[n].start in CASES) == chained]))
    need(all(digest(p.read_bytes()) == ROMS[n] for n, p in roms.items()) and seed_file.read_bytes() == seed, "immutable inputs")


# Checks.

def expect(name, boot, tables):
    """The seven stored records plus hers after this case, and the passes, banners and names on the way."""
    case = CASES[name]
    live = [boot[0x200+80*i:0x250+80*i] for i in range(7)]+[envelope(boot).character_record]
    cost = mastery.COSTS[int(case.casts, 16)-128]
    hers = bytearray(live[7])
    put(hers, 7, number(hers, 7)-cost)
    final, passes, banners = list(live), [], []
    for seat, pc in enumerate(PARTY):
        record = bytes(hers) if pc == 7 else live[pc]
        if case.rom == "p2" and pc == 7 and number(record, 43) <= AWARD:
            final[7] = record  # p2 withholds XP that would raise her level
            continue
        final[pc], steps = win(record, AWARD, tables)
        passes += [(seat, *step) for step in steps]
        address = SCHALA if pc == 7 else (0x7E2C23+6*pc).to_bytes(3, "little").hex()
        banners += [(seat, f"4:{pc:02x}", address)]*sum(step[0] for step in steps)
    if case.tp != 1401:
        hers = bytearray(final[7])
        hers[2] |= 16
        put(hers, 22, case.tp+2, 3)
        put(hers, 45, 0)
        final[7] = bytes(hers)
        banners.append((2, "5:0787", SCHALA))
    for pc in RESERVE:
        final[pc], steps = win(live[pc], SHARE, tables, reserve=True)
        passes += [(3, *step) for step in steps]
    return live, final, passes, banners


def check_levels(rows, passes, banners):
    """Each pass as the game made it. Active fighters keep battle values past +$35, so those must just not move."""
    seen = [r for r in rows if r["event"] in ("step", "grown")]
    need(len(seen) == 2*len(passes), "level passes")
    for i, (seat, crossed, xp, before, after) in enumerate(passes):
        step, grown = seen[2*i], seen[2*i+1]
        for row, event, record in ((step, "step", before), (grown, "grown", after)):
            actual = bytes.fromhex(row["record"])
            keep = 80 if seat == 3 else 0x36
            need((row["event"], int(row["seat"]), int(row["crossed"]), int(row["xp"])) == (event, seat, crossed, xp),
                 f"pass {i} of the level loop")
            need(actual[:keep] == record[:keep], f"record at pass {i}")
        need(bytes.fromhex(step["record"])[0x36:] == bytes.fromhex(grown["record"])[0x36:], "equipment stats moved")
    lines = [r for r in rows if r["event"] in ("message", "name")]
    shown = [(int(m["seat"]), m["detail"], n["detail"]) for m, n in zip(lines, lines[1:])
             if m["detail"][:2] in ("4:", "5:") and n["event"] == "name"]
    need(len(shown) == len(banners) and all(s[0] == b[0] and s[1].startswith(b[1]) and s[2].startswith(b[2])
                                            for s, b in zip(shown, banners)), "banners or names")


def check_damage(rows, landed, spell):
    """Damage from the retail magic formula: her level and Magic against the enemy's Magic Defense."""
    level, magic, *defense = numbers(next(r for r in rows if r["event"] == "damage")["detail"])
    full = POWER[spell]*12*(level+magic)//15
    for slot, amount in landed:
        low = full*(256-defense[slot-3]*5//2)//256
        need(low <= amount <= low+magic*3//10+1, f"damage to enemy {slot}")
    return dict(level=level, magic=magic, enemy_magic_defense=defense[landed[0][0]-3], damage=[d for _, d in landed])


def check_battle(name, files, boot, saved, tables):
    case = CASES[name]
    live, final, passes, banners = expect(name, boot, tables)
    rows = list(csv.DictReader(files["events.tsv"].decode("ascii").splitlines(), delimiter="\t"))
    levels = list(csv.DictReader(files["levels.tsv"].decode("ascii").splitlines(), delimiter="\t"))
    order = ["published", "ready", "battle", *STEPS, "won", "reward"]+["learned"]*(case.tp != 1401)+["post"]
    order += "point save commit saved home".split() if case.after == "save" else ["step", "step", "home"]
    need([r["event"] for r in rows if r["event"] != "pose"] == order, "missing, repeated or unexpected event")
    need(all((r["party"], r["vehicle"]) == ("000107", boot[0x5DA:0x5E0].hex()) for r in rows), "party or vehicle name")
    battle = rows[2]
    state = dict(mp=number(live[7], 7), foes=dict(cast.FOES), temp=[0, 0, 0], worn=numbers(battle["worn"]))
    [want] = cast.outcomes(case.casts, state["mp"])
    spell = cast.check_cast([r for r in rows if r["cast"] == "1" and r["event"] in {*STEPS, "pose"}], want, state)
    learned = "ff"*16+("87" if case.tp != 1401 else "ff")+"ff"*7
    need([(r["award"], r["learned"]) for r in rows if r["event"] == "reward"] == [("2", learned)], "TP or unlock")
    check_levels(levels, passes, banners)
    hit = check_damage(levels, list(zip(spell["targets"], spell["damage"])), spell["id"])
    for seat, line, _ in banners:
        need(files[f"banner_{seat}_{line[0]}.png"].startswith(b"\x89PNG"), "banner picture")
    ready, post = files["ready.bin"], files["post.bin"]
    need(files["published.bin"] == ready == snapshot(boot) and post[640:] == ready[640:], "loaded or fixed data")
    for i, record in enumerate(final):
        actual = bytearray(post[80*i:80*i+80])
        for o in STALE if i in PARTY else ():  # retail leaves these until a menu opens
            actual[o] = record[o]
        need(actual == record, f"character {i} after the battle")
    if case.after == "save":
        need(files["save.bin"] == files["home.bin"] == snapshot(saved), "saved records")
        need(envelope(saved).character_record == dress(final[7], live[7]), "her saved record")
        mastery.preserve(boot, saved)
    else:
        need(saved == boot and files["home.bin"] == post, "field records or battery")
    def view(r):
        return dict(level=r[18], hp=number(r, 5), mp=r[9], xp_left=number(r, 43),
                    stats=dict(zip(progression.STAT_NAMES, (r[o] for o in LIVE))))
    return dict(schala_before=view(live[7]), schala_after=view(final[7]), spell=spell["tech"], **hit,
                banners=[dict(seat=s, message=int(line[0]), character=int(line[2:4], 16)) for s, line, _ in banners])


def check_status(files, boot, saved):
    record, page = envelope(boot).character_record, files["status.bin"]
    need(saved == boot and page[560:640] == record, "live record on the status page")
    need(page[640:720] == record and page[780:791] == record[0x36:0x41], "status page values")
    need(files["status.png"].startswith(b"\x89PNG"), "status picture")
    return dict(level=record[18], hp=number(record, 0x3F), attack=record[0x3D], defense=record[0x3E],
                magic=record[0x39], xp_left=number(record, 43))


def check_run(folder, name, ram, boot_sha, tables):
    case = CASES[name]
    receipt = json.loads((folder/"run.json").read_bytes())
    files = {n: (folder/n).read_bytes() for n in receipt["outputs"]}
    boot, saved = files["boot.srm"], files["observed.srm"]
    need(receipt == dict(case=json.loads(json.dumps(case)), ram=ram, exit=64, rom=ROMS[case.rom],
                         emulator=receipt["emulator"], input_sha256=boot_sha, saved_sha256=digest(saved),
                         outputs={n: digest(raw) for n, raw in files.items()}), f"{name} receipt")
    need(receipt["emulator"] in (PAYLOADS, {"Mesen": LINUX_MESEN}), "Mesen build")
    need(digest(boot) == boot_sha and digest(files["observe.lua"]) == LUA_SHA, f"{name} inputs")
    need("failure.txt" not in files and not files["stderr.log"], f"{name} emulator errors")
    need(files["power.bin"] == bytes([RAM[ram][1]])*256, f"{name} power-on RAM")
    log = [line for line in files["stdout.log"].decode("ascii").split("\n") if line.strip()]
    need(all(re.fullmatch(r"\[CPU\] Uninitialized memory read: \$[0-9A-F]{6}\r?", line) for line in log),
         f"{name} unexpected Mesen output")
    if case.after == "status":
        detail = check_status(files, boot, saved)
    else:
        need(digest(files["route.lua"]) == cast.LUA_SHA, f"{name} route")
        detail = check_battle(name, files, boot, saved, tables)
    return dict(detail, input_sha256=boot_sha, output_sha256=digest(saved), trace_sha256=digest(files["levels.tsv"]),
                receipt_sha256=digest((folder/"run.json").read_bytes()), uninitialized_reads=len(log)), receipt["emulator"]


def verify(out):
    need(digest(OBSERVER.read_bytes()) == LUA_SHA, "observer changed")
    tables, cases, emulators = Tables((out/"growth_tables.bin").read_bytes()), {}, []
    for ram in RAM:
        inputs = dict(PREPARED)
        for name, case in CASES.items():
            detail, emulator = check_run(out/ram/name, name, ram, inputs[case.start if case.start in CASES else name], tables)
            if case.after == "save":
                inputs[name] = detail["output_sha256"]
            emulators.append(emulator)
            entry = cases.setdefault(name, dict(rom=case.rom, start=str(case.start), casts=case.casts, after=case.after,
                                                xp_needed={str(pc): left for pc, left in case.left}, runs={}))
            entry["runs"][ram] = detail
        party, control = ((out/ram/n/"post.bin").read_bytes() for n in ("party", "control"))
        need(party[:560] == control[:560] and party[640:] == control[640:], "the original seven differ between builds")
    need(all(e == emulators[0] for e in emulators), "one Mesen build per report")
    tools = ("pc07_level_up.lua", "pc07_level_up.py", "pc07_dream_cast.lua", "pc07_dream_cast.py", "pc07_mastery.py",
             "schala_progression.py", "epoch_mesen_runtime.py", "inspect_ct_srm.py", "schala_sidecar_v2.py", "schala_sidecar.py")
    return dict(
        schema="pc07_level_up_v1", evidence_level="verified-runtime", reproduce="docs/pc07_level_up_v1.md",
        scope="Ten controller-driven cases on private diagnostics, each from a fresh emulator process and "
              "repeated with power-on RAM filled with $00 and with $FF.",
        limits="Prepared levels, stats and XP. One encounter and one party order. No multi-level award, reserve "
               "XP for Schala, inn, equipment change or release compatibility tested.",
        roms=ROMS, battery_sha256=MASTERED, prepared_sha256=PREPARED, growth_row_sha256=digest(ROW),
        mesen_version="2.1.1", emulator_sha256=emulators[0],
        source_sha256={n: digest(OBSERVER.with_name(n).read_bytes()) for n in tools}, cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("replay")
    for option in ("growth", "p2", "battery", "app"):
        run.add_argument("--"+option, type=Path, required=True)
    run.add_argument("--ram", choices=RAM, required=True)
    run.add_argument("--jobs", type=int, default=2)
    run.add_argument("--only", nargs="+", choices=CASES, help="run some of the cases, exact before status and again")
    check = commands.add_parser("verify")
    check.add_argument("--report", type=Path, help="new summary JSON, never overwritten")
    for sub in (run, check):
        sub.add_argument("--out", type=Path, required=True, help="private session root")
    change = commands.add_parser("convert")
    change.add_argument("source", type=Path)
    change.add_argument("target", type=Path, help="a new file, never overwritten")
    args = parser.parse_args()
    if args.action == "convert":
        convert(args.source, args.target)
        return
    out = args.out.resolve()
    if args.action == "replay":
        roms = {"g1": args.growth.resolve(), "p2": args.p2.resolve()}
        replay(roms, args.battery.resolve(), args.app.resolve(), out, args.ram, args.jobs, args.only)
        return
    report = verify(out)
    if args.report:
        write_json(args.report, report)
    print(f"Verified {len(CASES)} cases on {len(RAM)} power-on RAM patterns.")


if __name__ == "__main__":
    main()
