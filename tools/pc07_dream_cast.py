"""Project Epoch p2. Cast Schala's Dream Techs from fresh loads and check each outcome.

`replay` runs seven controller-driven Mesen sessions for one power-on RAM pattern.
`verify` rechecks both patterns from the saved files without starting an emulator.
See docs/pc07_dream_casts_v1.md.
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
import shutil
import subprocess
from typing import NamedTuple

from epoch_mesen_runtime import PAYLOADS, stage_runtime
import pc07_mastery as mastery
from pc07_mastery import COSTS, ROM, codec, digest, envelope, need, number, snapshot, write_json

OBSERVER = Path(__file__).with_suffix(".lua")
LUA_SHA = "5d1e88819db68ff8864985e364159edc014c4ed0a2f662b078c27aedc2bd0dca"
# The 1,401 TP battery that pc07_mastery's Dreamfall route saved in the game.
MASTERED = "babe2f1e0131d3aee4cd578ea896cca84c0be3ba51ad70ab6342f7aae73d70a3"
# The same battery with only Schala's current MP (and the sidecar checksum) changed.
PREPARED = {19: "1b1d450618fcc5ad57af08af473e311ed6c8f4c53be67d1218e4ad8e70732f2e",
            20: "087122c23fc548165186b9d8fc11e7737fc241eec05807f96a25e351cbe82240"}
# `Mesen` from the official Mesen_2.1.1_Linux_x64.zip.
LINUX_MESEN = "ae43f1438282aaaff90a009aa8ada648bc5d631b070656285d7de9cbff513b41"
RAM = {"zeros": ("AllZeros", 0), "ones": ("AllOnes", 255)}

# command: (name, animation package, what it does)
SPELLS = {0x84: ("Silk Veil", 0x36, "veil"), 0x85: ("Dream Mist", 0x32, "blast"),
          0x86: ("Reverie", 0x37, "erase"), 0x87: ("Dreamfall", 0x38, "blast")}
FOES = {3: 54, 7: 54}  # two Imp Aces: battler slot -> HP
AIM = {(0x84, ""): 2, (0x84, "right"): 0, (0x86, ""): 3, (0x86, "right"): 7}
TARGETING = ((8, 0), (8, 0), (8, 0), (0x12, 3), (0, 0), (8, 0), (7, 0), (8, 0))
DESCRIPTORS = b"".join(bytes([128+i, *mode, 255, 255, 255, cost])
                       for i, (mode, cost) in enumerate(zip(TARGETING, COSTS)))
STEPS = "row confirm queued resolved aimed staged paid animate complete apply landed final returned".split()
BARRIER = 64
IDLE = "0000000000ff00"
STALE = (61, 63, 64)  # Attack and max HP. Retail refreshes these for every active PC when a menu opens.


class Case(NamedTuple):
    start: object      # "mastered", another case's saved battery, or a prepared MP value
    casts: str         # commands, each with an optional press before confirming the target
    after: str = ""    # "save" at Gaspar, or "expire" to outwait the barrier


CASES = {
    "dreamfall": Case("mastered", "87", "save"),
    "silk_veil": Case("mastered", "84:right", "expire"),
    "reverie": Case("mastered", "86"),
    "chain": Case("mastered", "84,86:right,87"),
    "mp19": Case(19, "87,85"),
    "mp20": Case(20, "87"),
    "reload": Case("dreamfall", "85"),
}


def with_mp(image, mp):
    old = envelope(image)
    record = bytearray(old.character_record)
    record[7:9] = mp.to_bytes(2, "little")
    raw = codec.encode_sidecar_v2(replace(old, character_record=bytes(record)), image[:0xa00])
    result = codec.install_sidecar_v2(image, 1, raw)
    need(digest(result) == PREPARED[mp], "prepared battery")
    return result


def share_linux_mesen(app, root):
    """Keep one verified copy of the official binary for every session below `root`."""
    shared = root/"Mesen"
    if not shared.exists():
        root.mkdir(parents=True, exist_ok=True)
        shared.write_bytes((app/"Mesen" if app.is_dir() else app).read_bytes())
        shared.chmod(0o555)
    need(digest(shared.read_bytes()) == LINUX_MESEN, "expected the official Mesen 2.1.1 Linux x64 binary")


def stage(app, folder):
    """A fresh portable Mesen 2.1.1 with its own settings and saves."""
    if os.name == "nt":
        return stage_runtime(app, folder/"app"), PAYLOADS
    exe = folder/"app/Mesen"
    (folder/"app/Saves").mkdir(parents=True)
    os.link(folder.parent/"Mesen", exe)
    (folder/"app/settings.json").write_bytes(b"{}\n")
    return exe, {"Mesen": LINUX_MESEN}


def drop_unpacked(app):
    """The Linux build unpacks its libraries and a code map into every session (about 35 MB)."""
    for path in app.iterdir():
        if path.is_file() and path.name != "settings.json":
            path.unlink()
    shutil.rmtree(app/"Debugger", ignore_errors=True)


def private_env(folder):
    keep = ("SystemRoot", "WINDIR", "SystemDrive", "COMSPEC", "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    places = {"HOME": "profile", "USERPROFILE": "profile", "APPDATA": "profile/AppData/Roaming",
              "LOCALAPPDATA": "profile/AppData/Local", "TEMP": "temp", "TMP": "temp", "TMPDIR": "temp"}
    for key, sub in places.items():
        (folder/sub).mkdir(parents=True, exist_ok=True)
        env[key] = str(folder/sub)
    if os.name != "nt":
        env.update(PATH="/usr/bin:/bin", SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")
    return env


def session(rom, app, folder, case, image, ram):
    lua = OBSERVER.read_bytes()
    need(digest(lua) == LUA_SHA, "unreviewed observer")
    folder.mkdir(parents=True)
    exe, emulator = stage(app, folder)
    battery = exe.parent/"Saves"/(rom.stem+".srm")
    battery.write_bytes(image)
    (folder/"observe.lua").write_bytes(lua)
    env = private_env(folder)
    env.update(EPOCH_OUT=str(folder), EPOCH_CASTS=case.casts, EPOCH_AFTER=case.after)
    cmd = [str(exe), "--testRunner", "--timeout=170", "--doNotSaveSettings",
           "--debug.scriptWindow.allowIoOsAccess=true", "--snes.port1.type=SnesController",
           "--snes.ramPowerOnState="+RAM[ram][0], str(folder/"observe.lua"), str(rom)]
    with (folder/"stdout.log").open("xb") as so, (folder/"stderr.log").open("xb") as se:
        rc = subprocess.run(cmd, cwd=exe.parent, env=env, stdout=so, stderr=se, timeout=190,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
    if os.name != "nt":
        drop_unpacked(exe.parent)
    files = {f.name: digest(f.read_bytes()) for f in folder.iterdir() if f.is_file()}
    write_json(folder/"run.json", dict(
        case=list(case), ram=ram, exit=rc, rom=ROM, observer=LUA_SHA, emulator=emulator, outputs=files,
        input_sha256=digest(image), saved_sha256=digest(battery.read_bytes())))
    print(ram, folder.name, rc, flush=True)
    need(rc == 64 and not (folder/"failure.txt").exists(), f"{folder.name} stopped early")
    return battery.read_bytes()


def replay(rom, battery, app, out, ram, jobs, only):
    need(rom.name == "diagnostic.sfc" and digest(rom.read_bytes()) == ROM, "expected p2 diagnostic")
    need(not any((d/".git").exists() for d in (out, *out.parents)), "place sessions outside Git")
    seed = battery.read_bytes()
    need(digest(seed) == MASTERED, "expected the battery saved by pc07_mastery at 1,401 TP")
    images = {"mastered": seed, **{mp: with_mp(seed, mp) for mp in PREPARED}}
    root = out/ram
    if os.name != "nt":
        share_linux_mesen(app, root)

    def run(name):
        start = CASES[name].start
        image = images[start] if start in images else (root/start/"observed.srm").read_bytes()
        session(rom, app, root/name, CASES[name], image, ram)

    with ThreadPoolExecutor(jobs) as pool:
        for chained in (False, True):  # reload needs the battery that dreamfall saves
            list(pool.map(run, [n for n in only or CASES if (CASES[n].start not in images) == chained]))
    need(digest(rom.read_bytes()) == ROM and battery.read_bytes() == seed, "immutable sources")


def numbers(cell):
    return [int(v) for v in cell.split("/")]


def outcomes(casts, mp):
    """What each cast should do, from the spell table and the two-enemy encounter."""
    living, out = dict(FOES), []
    for spell, steer in re.findall(r"([0-9a-f]{2}):?([a-z]*)", casts):
        spell = int(spell, 16)
        kind, cost = SPELLS[spell][2], COSTS[spell-128]
        if cost > mp:
            out.append(dict(spell=spell, kind=kind, cost=cost, declined=True))
            continue
        targets = sorted(living) if kind == "blast" else [AIM[spell, steer]]
        need(kind == "veil" or all(t in living for t in targets), "case aims at a defeated enemy")
        out.append(dict(spell=spell, kind=kind, cost=cost, declined=False, targets=targets))
        mp -= cost
        if kind != "veil":
            living = {t: hp for t, hp in living.items() if t not in targets}
    return out


def check_cast(rows, want, state):
    """One spell, from its menu row to the released queue. `state` carries MP, enemy HP and barriers."""
    spell, cost = want["spell"], want["cost"]
    name, package, kind = SPELLS[spell]
    at = {r["event"]: r for r in rows}
    before = state["mp"]
    row = bytes.fromhex(at["row"]["row"])
    need((row[0], row[6]) == (spell, cost), f"{name} menu row")
    need(bool(row[2] & 128) == want["declined"], f"{name} affordability mark")
    detail = dict(tech=name, id=spell, mp_before=before, row_poll=int(at["row"]["poll"]))
    if want["declined"]:
        need(all(numbers(r["mp"])[2] == before for r in rows), f"{name} charged while declined")
        need(all(at["declined"][k] == at["row"][k] for k in ("queue", "foes", "temp", "hp")),
             f"{name} acted while declined")
        return dict(detail, declined=True, mp_after=before)
    targets = want["targets"]
    allies = numbers(at["row"]["mp"])[:2]
    for i, event in enumerate(STEPS):
        r = at[event]
        mp = before - (cost if i >= STEPS.index("paid") else 0)
        need(numbers(r["mp"]) == [*allies, mp], f"{name} MP at {event}")
        need(numbers(r["worn"]) == state["worn"], f"{name} changed worn status at {event}")
        if 2 <= i < STEPS.index("final"):
            need(r["queue"][-4:] == f"ff{spell:02x}", f"{name} queue at {event}")
        if i >= STEPS.index("resolved"):
            need((r["action"], r["casters"]) == (f"02{spell:02x}", "07ffff"), f"{name} caster at {event}")
    need(at["final"]["queue"] == at["returned"]["queue"] == IDLE, f"{name} queue left behind")
    need(bytes.fromhex(at["aimed"]["targets"]) == bytes([len(targets), *targets]).ljust(12, b"\xff"),
         f"{name} targets")
    need((at["animate"]["anim"], at["animate"]["package"]) == (f"0202{spell:02x}", f"{package:02x}"),
         f"{name} animation")
    poses = [r["note"] for r in rows if r["event"] == "pose"]
    need(poses[0] == "31" and "32" in poses and poses[-1] == "03", f"{name} casting poses")
    pending = dict(enumerate(numbers(at["apply"]["pending"])))
    hit = [slot for slot, amount in pending.items() if amount]
    need(hit == (targets if kind == "blast" else []), f"{name} damage list")
    foes = dict(zip(range(3, 11), numbers(at["aimed"]["foes"])))
    need({t: foes[t] for t in FOES} == state["foes"], f"{name} enemy HP before")
    after = {t: 0 if kind == "erase" and t in targets else max(0, hp-pending[t])
             for t, hp in state["foes"].items()}
    foes = dict(zip(range(3, 11), numbers(at["landed"]["foes"])))
    need({t: foes[t] for t in FOES} == after, f"{name} enemy HP after")
    temp = [v | BARRIER if kind == "veil" and i in targets else v for i, v in enumerate(state["temp"])]
    need(numbers(at["landed"]["temp"]) == temp, f"{name} temporary status")
    need(at["landed"]["hp"] == at["queued"]["hp"], f"{name} changed ally HP")
    state.update(mp=before-cost, foes=after, temp=temp)
    detail.update(declined=False, mp_after=before-cost, targets=targets, returned_poll=int(at["returned"]["poll"]))
    if kind == "blast":
        detail["damage"] = [pending[t] for t in targets]
    return detail


def check_records(before, after, spent, refreshed):
    """Only MP and expected XP move, plus Attack and max HP until a menu refreshes them."""
    for i in range(8):
        old, new = bytearray(before[80*i:80*i+80]), after[80*i:80*i+80]
        active = i in (0, 1, 7)
        xp = 22 if active else 16
        old[19:22] = (number(old, 19, 3)+xp).to_bytes(3, "little")
        old[43:45] = (number(old, 43)-xp).to_bytes(2, "little")
        if i == 7:
            old[7:9] = (number(old, 7)-spent).to_bytes(2, "little")
        for o in STALE if active and not refreshed else ():
            old[o] = new[o]
        need(old == new, f"character record {i}")
    need(before[640:] == after[640:], "original Tech block, roster or vehicle name")


def check_events(rows, case, boot):
    record = envelope(boot).character_record
    wants = outcomes(case.casts, number(record, 7))
    expected = ["published", "ready", "battle"]
    for want in wants:
        expected += ["row", "declined"] if want["declined"] else STEPS
    expected += ["expired"] if case.after == "expire" else []
    expected += ["won", "reward", "post"]
    expected += "point save commit saved home".split() if case.after == "save" else ["step", "step", "home"]
    need([r["event"] for r in rows if r["event"] != "pose"] == expected, "missing, repeated or unexpected event")
    polls = [int(r["poll"]) for r in rows]
    need(polls == sorted(polls), "poll order")
    vehicle = boot[0x5da:0x5e0].hex()
    for r in rows:
        need((r["party"], r["vehicle"]) == ("000107", vehicle), f"{r['event']} party or vehicle")
        need((r["liveTP"], r["left"]) == ("1401", "0"), f"{r['event']} TP")
    battle = next(r for r in rows if r["event"] == "battle")
    need(battle["note"] == DESCRIPTORS.hex(), "eight Dream Tech rows")
    state = dict(mp=number(record, 7), foes=dict(FOES), temp=[0, 0, 0], worn=numbers(battle["worn"]))
    need(numbers(battle["mp"])[2] == state["mp"], "battle MP")
    casts = [check_cast([r for r in rows if r["cast"] == str(i) and r["event"] in {*STEPS, "pose", "declined"}],
                        want, state) for i, want in enumerate(wants, 1)]
    at = {r["event"]: r for r in rows}
    detail = dict(casts=casts, won_poll=int(at["won"]["poll"]), end_poll=polls[-1])
    if case.after == "expire":
        need(numbers(at["expired"]["temp"]) == [0, 0, 0], "barrier still set")
        detail["barrier_polls"] = int(at["expired"]["poll"])-casts[-1]["returned_poll"]
    need(numbers(at["won"]["mp"])[2] == state["mp"], "MP at victory")
    need(numbers(at["won"]["temp"]) == [0, 0, 0], "temporary status after victory")
    need((at["reward"]["award"], at["reward"]["learned"]) == ("2", "ff"*24), "reward or repeated unlock")
    if case.after != "save":
        a, b = (numbers(r["note"]) for r in rows if r["event"] == "step")
        need(all(y-x >= 32 for x, y in zip(a, b)), "field control or follower")
    return detail, state, at


def check_run(folder, name, ram, boot_sha):
    case = CASES[name]
    receipt = json.loads((folder/"run.json").read_bytes())
    files = {n: (folder/n).read_bytes() for n in receipt["outputs"]}
    boot, saved = files["boot.srm"], files["observed.srm"]
    need(receipt == dict(case=list(case), ram=ram, exit=64, rom=ROM, observer=LUA_SHA,
                         emulator=receipt["emulator"], input_sha256=boot_sha, saved_sha256=digest(saved),
                         outputs={n: digest(raw) for n, raw in files.items()}), f"{name} receipt")
    need(receipt["emulator"] in (PAYLOADS, {"Mesen": LINUX_MESEN}), "Mesen build")
    need(digest(boot) == boot_sha and digest(files["observe.lua"]) == LUA_SHA, f"{name} inputs")
    need("failure.txt" not in files and not files["stderr.log"], f"{name} emulator errors")
    need(files["power.bin"] == bytes([RAM[ram][1]])*256, f"{name} power-on RAM")
    log = files["stdout.log"].decode("ascii").split("\n")
    reads = [re.fullmatch(r"\[CPU\] Uninitialized memory read: (\$[0-9A-F]{6})\r?", line) for line in log if line.strip()]
    need(all(reads), f"{name} unexpected Mesen output")
    rows = list(csv.DictReader(files["events.tsv"].decode("ascii").splitlines(), delimiter="\t"))
    detail, state, at = check_events(rows, case, boot)
    ready = files["ready.bin"]
    need(files["published.bin"] == ready == snapshot(boot), f"{name} loaded records")
    spent = number(envelope(boot).character_record, 7)-state["mp"]
    check_records(ready, files["post.bin"], spent, refreshed=False)
    if case.after == "save":
        check_records(ready, files["save.bin"], spent, refreshed=True)
        need(files["save.bin"] == files["home.bin"] == snapshot(saved), "saved records")
        mastery.preserve(boot, saved)
        mastery.progress(saved, 8, 1401, 0)
        need(saved[0x5e3] == int(at["save"]["clock"], 16), "play clock frame")
    else:
        need(files["home.bin"] == files["post.bin"] and saved == boot, f"{name} field records or battery")
    detail.update(input_sha256=boot_sha, output_sha256=digest(saved), trace_sha256=digest(files["events.tsv"]),
                  receipt_sha256=digest((folder/"run.json").read_bytes()),
                  screenshots=sum(n.endswith(".png") for n in files),
                  uninitialized_reads=sorted(m[1] for m in reads))
    return detail, receipt["emulator"]


def verify(out):
    need(digest(OBSERVER.read_bytes()) == LUA_SHA, "observer changed")
    cases, emulators, reads = {}, [], set()
    for ram in RAM:
        inputs = {"mastered": MASTERED, **PREPARED}
        for name, case in CASES.items():
            detail, emulator = check_run(out/ram/name, name, ram, inputs[case.start])
            inputs[name] = detail["output_sha256"]
            reads |= set(detail["uninitialized_reads"])
            detail["uninitialized_reads"] = len(detail["uninitialized_reads"])
            emulators.append(emulator)
            entry = cases.setdefault(name, dict(start=str(case.start), casts=case.casts, after=case.after, runs={}))
            entry["runs"][ram] = detail
    need(all(e == emulators[0] for e in emulators), "one Mesen build per report")
    tools = ("pc07_dream_cast.lua", "pc07_dream_cast.py", "pc07_mastery.py", "epoch_mesen_runtime.py",
             "inspect_ct_srm.py", "schala_sidecar_v2.py", "schala_sidecar.py")
    return dict(
        schema="pc07_dream_casts_v1", evidence_level="verified-runtime", reproduce="docs/pc07_dream_casts_v1.md",
        scope="Seven controller-driven cases on the private p2 diagnostic, each from a fresh emulator process "
              "and repeated with power-on RAM filled with $00 and with $FF.",
        limits="One encounter, one party order and one facing. Prepared MP in mp19 and mp20. No resistant enemy, "
               "multi-round fight, vehicle travel or release compatibility tested.",
        p2_sha256=ROM, battery_sha256=MASTERED, prepared_sha256={str(k): v for k, v in PREPARED.items()},
        mesen_version="2.1.1", emulator_sha256=emulators[0], uninitialized_read_addresses=sorted(reads),
        source_sha256={n: digest(OBSERVER.with_name(n).read_bytes()) for n in tools}, cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("replay")
    for option in ("rom", "battery", "app"):
        run.add_argument("--"+option, type=Path, required=True)
    run.add_argument("--ram", choices=RAM, required=True)
    run.add_argument("--jobs", type=int, default=2)
    run.add_argument("--only", nargs="+", choices=CASES, help="run some of the cases, dreamfall before reload")
    check = commands.add_parser("verify")
    check.add_argument("--report", type=Path, help="new summary JSON, never overwritten")
    for sub in (run, check):
        sub.add_argument("--out", type=Path, required=True, help="private session root")
    args = parser.parse_args()
    out = args.out.resolve()
    if args.action == "replay":
        replay(args.rom.resolve(), args.battery.resolve(), args.app.resolve(), out,
               args.ram, args.jobs, args.only)
        return
    report = verify(out)
    if args.report:
        write_json(args.report, report)
    print(f"Verified {len(CASES)} cases on {len(RAM)} power-on RAM patterns.")


if __name__ == "__main__":
    main()
