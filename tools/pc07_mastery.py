"""Project Epoch p2. Replay four earn/save/load routes in isolated Mesen sessions."""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from epoch_mesen_runtime import PAYLOADS, SETTINGS_SHA256, stage_runtime
from inspect_ct_srm import inspect_slot
import schala_sidecar_v2 as codec

ROM = "9ae413f65c657aec1c1b0a18f72dc9849c873cbed712f904d5d25d9907b7f8ab"
SEED = "123d8577bb5b55189bf033e6d7fba81f888a45480e5aeb615b320405be6f0b3e"
OBSERVER = Path(__file__).with_suffix(".lua")
LUA_SHA = "3d93fbbcba715319b04723e2c8cf8fba6961470e1a4934e65db2fa410bde6d6c"
STARTS = {
    250: "613f4321fe3051a916e2dc7f47e288aa0243d40d637d5d80f2f4989c488a3cd7",
    500: "0e3c11adac5f0435d881a3fe630a99b707f5c0943d4abaa87810a3dea3fbec47",
    900: "629a5215511185ffbfa160b51ff75eb3de1bfd042a4e2963495e09382afabdad",
    1400: "13c7259cb5ffee2a292d5fae120faa7929dd7a798d6d48d7b9095c77a688fb53",
}
COSTS = (8, 8, 8, 8, 8, 10, 15, 20)
# threshold -> (new count, spell, points still required after a two-point win)
CASES = {250: (5, "Silk Veil", 249), 500: (6, "Dream Mist", 399),
         900: (7, "Reverie", 499), 1400: (8, "Dreamfall", 0)}
PAD = (
    "2701-2796:left 2797-3020:a/30 4300-4347:left+b 4348-4415:up+left+b "
    "4416-4440:left+b 4441-4485:left+b 4490-4534:up+b 4590-4592:a 4700-4702:a "
    "6060-6170:left+b 6230-6245:left+b 6246-6317:up+b 6318-6437:left+b "
    "6500-8080:a/18 8121-8200:right+b 8201-8293:down+b 8294-8335:right+b "
    "8420-8475:right+b 8476-8483:up 8484-8492:right 8493-8630:a/20 "
    "10100-10144:down+b 10145-10243:right+b 10244-10292:down+right+b "
    "10300-10305:right+b 10306-10340:down+b 10341-10374:left+b"
)


def need(test, label):
    if not test:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def number(b, offset, size=2):
    return int.from_bytes(b[offset:offset+size], "little")


def mask(count):
    return 256 - (1 << (8-count))


def envelope(image):
    result = codec.load_sidecar_v2_from_sram(image, 1)
    need(result.version == 2 and result.status == "valid" and result.value.sequence == 0,
         "expected a bound p2 slot-one record with sequence zero")
    return result.value


def prepare(seed, threshold):
    need(digest(seed) == SEED, "unexpected seed")
    old_count = CASES[threshold][0] - 1
    old = envelope(seed)
    rec = bytearray(old.character_record)
    rec[22:25] = (threshold-1).to_bytes(3, "little")
    new = replace(old, character_record=bytes(rec), tech_progress=old_count,
                  learned_mask=mask(old_count))
    raw = codec.encode_sidecar_v2(new, seed[:0xa00])
    image = codec.install_sidecar_v2(seed, 1, raw)
    need(digest(image) == STARTS[threshold], "fixture digest")
    need(envelope(image) == new, "prepared record")
    need(all(x == y or i in (0x1e0a,0x1e0b,0x1e26,0x1e27,0x1e66,0x1e67)
             for i,(x,y) in enumerate(zip(seed,image))), "unexpected fixture change")
    return image


def write_json(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


def session(rom, app, folder, mode, count, image):
    lua = OBSERVER.read_bytes()
    need(digest(lua) == LUA_SHA, "unreviewed observer")
    need(rom.name == "diagnostic.sfc" and digest(rom.read_bytes()) == ROM, "p2 image")
    folder.mkdir(exist_ok=False)
    exe = stage_runtime(app, folder/"app")
    battery = exe.parent/"Saves"/(rom.stem+".srm")
    with battery.open("xb") as f:
        f.write(image)
    observer = folder/"observe.lua"
    observer.write_bytes(lua)
    env = {k:os.environ[k] for k in ("SystemRoot","WINDIR","SystemDrive","COMSPEC",
           "PROCESSOR_ARCHITECTURE","NUMBER_OF_PROCESSORS") if k in os.environ}
    for k,sub in (("USERPROFILE","profile"),("APPDATA","profile/AppData/Roaming"),
                  ("LOCALAPPDATA","profile/AppData/Local"),("TEMP","temp"),("TMP","temp")):
        (folder/sub).mkdir(parents=True, exist_ok=True)
        env[k] = str(folder/sub)
    env.update(EPOCH_OUT=str(folder), EPOCH_COUNT=str(count), EPOCH_MODE=mode, EPOCH_PAD=PAD)
    cmd = [str(exe),"--testRunner","--timeout=165","--doNotSaveSettings",
           "--debug.scriptWindow.allowIoOsAccess=true","--snes.port1.type=SnesController",
           str(observer),str(rom)]
    with (folder/"stdout.log").open("xb") as so, (folder/"stderr.log").open("xb") as se:
        rc = subprocess.run(cmd, cwd=exe.parent, env=env, stdout=so, stderr=se, timeout=185,
                            creationflags=subprocess.CREATE_NO_WINDOW).returncode
    files = {f.name:digest(f.read_bytes()) for f in folder.iterdir() if f.is_file()}
    rec = dict(mode=mode, count=count, exit=rc, rom=ROM, input_sha256=digest(image),
               saved_sha256=digest(battery.read_bytes()), emulator=PAYLOADS, outputs=files,
               pad_sha256=digest(PAD.encode()), observer=digest(observer.read_bytes()))
    write_json(folder/"run.json", rec)
    need(rec["observer"] == LUA_SHA, "observer changed")
    print(folder.parent.name, mode, rc, flush=True)
    need(rc == 64 and not (folder/"failure.txt").exists(), "Mesen stopped early")
    need((folder/"boot.srm").read_bytes() == image, "battery at power-on")
    saved = battery.read_bytes()
    need(saved == (folder/"observed.srm").read_bytes(), "emulator disk vs SRAM")
    if mode != "earn":
        need(saved == image, "unexpected battery write")
    return saved


def replay(rom, seed_file, app, out):
    need(rom.name == "diagnostic.sfc" and digest(rom.read_bytes()) == ROM, "expected p2 diagnostic")
    seed = seed_file.read_bytes()
    need(digest(seed) == SEED, "unexpected seed")
    need(not any((d/".git").exists() for d in (out,*out.parents)), "place sessions outside Git")
    out.mkdir(parents=True, exist_ok=True)
    for threshold in CASES:
        count = CASES[threshold][0]
        case = out/str(threshold)
        case.mkdir()
        before = prepare(seed, threshold)
        saved = session(rom, app, case/"earn", "earn", count, before)
        need(envelope(saved).tech_progress == count, "wrong saved count")
        session(rom, app, case/"menu", "menu", count, saved)
        if count == 8:
            session(rom, app, case/"again", "again", count, saved)
    need(digest(rom.read_bytes()) == ROM and seed_file.read_bytes() == seed, "immutable sources")


def progress(image, count, tp, left):
    need(len(image) == 8192 and inspect_slot(image, 1)["valid"], "slot one checksum/magic")
    v = envelope(image)
    rec = v.character_record
    need((v.tech_progress, v.learned_mask) == (count, mask(count)), "sidecar count/mask")
    need(rec[0] == 7 and rec[2] == (0x90 if count == 8 else 0x80), "PC07 identity/mastery")
    need((number(rec, 22, 3), number(rec, 45)) == (tp, left), "PC07 TP/remaining")
    need(image[0x580:0x583] == bytes((0, 1, 7)), "party")


def preserve(before, after):
    for start, end, label in (
        (0x430, 0x480, "original Tech block"), (0x580, 0x589, "roster"),
        (0x5da, 0x5e0, "Epoch name"), (0xa00, 0x1e00, "other slots"),
        (0x1ea0, 0x1ff0, "other sidecars"), (0x1ff2, 0x2000, "other metadata"),
    ):
        need(before[start:end] == after[start:end], label)
    for i in range(7):
        start = 0x200 + 80*i
        expected = bytearray(before[start:start+80])
        xp = 22 if i < 2 else 16
        expected[19:22] = (number(expected, 19, 3) + xp).to_bytes(3, "little")
        expected[43:45] = (number(expected, 43) - xp).to_bytes(2, "little")
        need(expected[0] == i and after[start:start+80] == expected, f"original PC {i} beyond XP")


def snapshot(image):
    return (image[0x200:0x430] + envelope(image).character_record + image[0x430:0x480]
            + image[0x580:0x589] + image[0x5da:0x5e0])


def menu_checks(rows, count):
    ids = list(range(128, 128+count))
    layout = bytes(ids + [255]*(9-count)).hex()
    need(all(int(r["size"]) == count and r["rows"] == layout for r in rows), "menu layout")
    cursor = [(int(r["chosen"]), int(r["mp"])) for r in rows[1:]]
    expected = list(zip(ids, COSTS))
    need(cursor == expected + expected[:1], "menu selection/cost/wrap")
    return [cost for _, cost in cursor[:-1]]


def reward_check(row, count, repeat):
    queue = bytearray([255]*24)
    if not repeat:
        queue[16] = 127 + count
    need(row["queue"] == queue.hex() and int(row["cursor"]) == (16 if repeat else 17),
         "learning queue")
    need(row["alerts"] == ("000000" if repeat else "000008"), "learning alert")


def check_events(rows, mode, count, threshold, left, vehicle):
    repeat = mode == "again"
    events = ["published", "continue", "ready"]
    events += {
        "earn": "won dispatch reward message caster spell post point save commit returned saved".split(),
        "menu": ["menu"] + ["select"]*count + ["wrap"],
        "again": ["won", "reward", "post", "repeat"],
    }[mode]
    need([r["event"] for r in rows] == events, f"missing, duplicate or unexpected event in {mode}")
    polls = [int(r["poll"]) for r in rows]
    need(polls == sorted(polls) and polls[2] == 2700, "poll order")
    detail = {"end_poll": polls[-1]}
    # This p2 fixture sets bit 7 throughout, and bit 4 at mastery only.
    initial = (threshold-1, 1, 128)
    final = (threshold+1, left, 144 if count == 8 else 128)
    for i, row in enumerate(rows):
        key = row["event"]
        battle = key in {"won", "dispatch", "reward", "message", "caster", "spell", "post", "repeat"}
        location = "7000" if battle else ("da01" if mode == "earn" and i < 3 else "d001")
        need(row["map"] == location and row["party"] == "000107" and row["vehicle"] == vehicle,
             f"{key} location/party/Epoch")
        current = count-1 if mode == "earn" and i < events.index("commit") else count
        need(row["meta"] == bytes((current, mask(current))).hex(), f"{key} sidecar")
        old = mode == "earn" and i < events.index("post")
        need(tuple(int(row[k]) for k in ("liveTP", "left", "flags")) == (initial if old else final),
             f"{key} live progress")
        if battle:
            need(row["battle"] == "000107" and row["award"] == "2", f"{key} battle/award")
            work = initial if not repeat and key in ("won", "dispatch") else final
            need(tuple(int(row[k]) for k in ("workTP", "workLeft", "workFlags")) == work,
                 f"{key} battle progress")
        if key == "dispatch":
            need(row["seat"] == "2", "PC07 seat")
        if key == "reward":
            reward_check(row, count, repeat)
            detail.update(reward_poll=polls[i], award_tp=int(row["award"]), post_tp=int(row["workTP"]),
                          queued_ids=[n for n in bytes.fromhex(row["queue"]) if n != 255])
        if key in ("caster", "spell"):
            need(int(row["spell"]) == 127+count, "notification spell ID")
        if key == "spell":
            detail["message_poll"] = polls[i]
            need(polls[i] <= 7485 < polls[events.index("post")], "notification screenshot timing")
        if key == "commit":
            detail["commit_poll"] = polls[i]
    if mode == "menu":
        detail["mp"] = menu_checks(rows[3:], count)
    return detail


def check_run(case, mode, threshold, expected_boot):
    count, _, left = CASES[threshold]
    d = case/mode
    rec = json.loads((d/"run.json").read_bytes())
    names = {"observe.lua", "boot.srm", "observed.srm", "stdout.log", "stderr.log",
             "events.tsv", "published.bin", "ready.bin"}
    names |= {"earn": {"post.bin", "save.bin", "notification.png"},
              "menu": {"last.png"}, "again": {"post.bin"}}[mode]
    need(not (d/"failure.txt").exists() and set(rec["outputs"]) == names, "run files")
    files = {name: (d/name).read_bytes() for name in names}
    boot, saved = files["boot.srm"], files["observed.srm"]
    need(digest(boot) == expected_boot, "battery chain")
    need(saved == (d/"app/Saves/diagnostic.srm").read_bytes(), "disk vs observed battery")
    need(digest((d/"app/settings.json").read_bytes()) == SETTINGS_SHA256, "settings")
    need(digest(files["observe.lua"]) == LUA_SHA, "staged observer")
    need(rec == dict(mode=mode, count=count, exit=64, rom=ROM, input_sha256=expected_boot,
                     saved_sha256=digest(saved), emulator=PAYLOADS, observer=LUA_SHA,
                     pad_sha256=digest(PAD.encode()),
                     outputs={k: digest(v) for k, v in files.items()}), "receipt mismatch")
    logs = files["stdout.log"].splitlines()
    need(not files["stderr.log"] and all(re.fullmatch(
        rb"\[CPU\] Uninitialized memory read: \$[0-9a-fA-F]{6}", line) for line in logs),
        "unexpected Mesen output")
    if mode == "earn":
        progress(boot, count-1, threshold-1, 1)
        preserve(boot, saved)
        need(files["save.bin"] == snapshot(saved), "live vs saved records")
    else:
        need(boot == saved, "read-only battery")
    progress(saved, count, threshold+1, left)
    need(files["published.bin"] == files["ready.bin"] == snapshot(boot), "loaded records")
    if "post.bin" in files:
        post = files["post.bin"]
        need(len(post) == 735 and post[640:] == snapshot(boot)[640:], "post-battle stock data")
        need(post[560] == 7 and number(post, 582, 3) == threshold+1 and number(post, 605) == left,
             "post-battle record")
    rows = list(csv.DictReader(files["events.tsv"].decode("ascii").splitlines(), delimiter="\t"))
    detail = check_events(rows, mode, count, threshold, left, boot[0x5da:0x5e0].hex())
    detail.update(receipt_sha256=digest((d/"run.json").read_bytes()),
                  trace_sha256=digest(files["events.tsv"]), uninitialized_reads=len(logs),
                  input_sha256=digest(boot), output_sha256=digest(saved))
    for name in names:
        if name.endswith(".png"):
            need(files[name].startswith(b"\x89PNG\r\n\x1a\n"), "screenshot")
            detail["screenshot_sha256"] = digest(files[name])
    return detail, saved, Counter(line.split()[-1].decode("ascii") for line in logs)


def verify(out):
    need(digest(OBSERVER.read_bytes()) == LUA_SHA, "observer changed")
    results = []
    warnings = []
    shared = {}
    for threshold, (count, name, left) in CASES.items():
        case = out/str(threshold)
        for mode in (["earn", "menu", "again"] if count == 8 else ["earn", "menu"]):
            for filename, pin in PAYLOADS.items():
                path = case/mode/"app"/filename
                if filename not in shared:
                    need(digest(path.read_bytes()) == pin, "Mesen payload")
                    shared[filename] = path
                need(path.samefile(shared[filename]), "expected shared Mesen files")
        earn, saved, log = check_run(case, "earn", threshold, STARTS[threshold])
        warnings.append((earn, log))
        menu, _, log = check_run(case, "menu", threshold, digest(saved))
        warnings.append((menu, log))
        v = envelope(saved)
        result = dict(threshold=threshold, tech=name, before_tp=threshold-1,
                      saved_tp=number(v.character_record, 22, 3),
                      remaining_tp=number(v.character_record, 45),
                      learned=v.tech_progress, mask=v.learned_mask,
                      mastered=bool(v.character_record[2] & 16), earn=earn, reload_menu=menu)
        if count == 8:
            result["repeat_win"], _, log = check_run(case, "again", threshold, digest(saved))
            warnings.append((result["repeat_win"], log))
        results.append(result)
    common = warnings[0][1].copy()
    for _, log in warnings:
        common &= log
    for detail, log in warnings:
        detail["extra_reads_over_common"] = sorted((log-common).elements())
    tools = ("pc07_mastery.lua", "pc07_mastery.py", "epoch_mesen_runtime.py",
             "inspect_ct_srm.py", "schala_sidecar_v2.py", "schala_sidecar.py")
    return dict(schema="pc07_dream_mastery_v1", evidence_level="verified-runtime",
                scope="Four separate prepared batteries. Controller input with memory feedback. "
                      "Save, fresh process, menu selection. One unsaved repeat victory at mastery.",
                limits="No continuous grind, casting, vehicle travel or release compatibility tested.",
                reproduce="docs/pc07_dream_mastery_v1.md",
                p2_sha256=ROM, seed_sha256=SEED, mesen_version="2.1.1",
                common_uninitialized_reads=sum(common.values()),
                common_reads_sha256=digest("\n".join(sorted(common.elements())).encode("ascii")),
                payload_sha256=PAYLOADS, settings_sha256=SETTINGS_SHA256,
                source_sha256={n: digest(OBSERVER.with_name(n).read_bytes()) for n in tools},
                earn_pad_sha256=digest(PAD.encode()),
                preserved=["original 80-byte Tech block", "nine roster bytes", "six Epoch name bytes",
                           "seven original character records except expected XP", "other save slots"],
                cases=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("replay", "verify"):
        sub = commands.add_parser(name)
        sub.add_argument("--out", type=Path, required=True, help="private session root")
        sub.add_argument("--report", type=Path, help="new summary JSON, never overwritten")
        if name == "replay":
            for option in ("rom", "seed", "app"):
                sub.add_argument("--"+option, type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if args.action == "replay":
        replay(args.rom.resolve(), args.seed.resolve(), args.app.resolve(), out)
    report = verify(out)
    if args.report:
        write_json(args.report, report)
    print("Verified four unlocks, four fresh menus and one repeat victory.")


if __name__ == "__main__":
    main()
