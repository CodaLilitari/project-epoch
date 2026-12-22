"""One headless Mesen 2.1.1 session for the PC07 tests: play it, keep a receipt, and recheck the saved files."""
from __future__ import annotations

import json
import os
import re
import subprocess

import pc07_dream_cast as cast
from pc07_dream_cast import LINUX_MESEN, PAYLOADS, RAM
from pc07_mastery import digest, need, write_json


def play(rom, app, folder, image, ram, scripts, env, case):
    """`scripts` maps file names to Lua sources, the observer first. `case` is stored as given."""
    folder.mkdir(parents=True)
    exe, emulator = cast.stage(app, folder)
    battery = exe.parent/"Saves"/(rom.stem+".srm")
    battery.write_bytes(image)
    for name, raw in scripts.items():
        (folder/name).write_bytes(raw)
    cmd = [str(exe), "--testRunner", "--timeout=170", "--doNotSaveSettings",
           "--debug.scriptWindow.allowIoOsAccess=true", "--snes.port1.type=SnesController",
           "--snes.ramPowerOnState="+RAM[ram][0], str(folder/next(iter(scripts))), str(rom)]
    with (folder/"stdout.log").open("xb") as so, (folder/"stderr.log").open("xb") as se:
        rc = subprocess.run(cmd, cwd=exe.parent, env=dict(cast.private_env(folder), EPOCH_OUT=str(folder), **env),
                            stdout=so, stderr=se, timeout=190,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
    if os.name != "nt":
        cast.drop_unpacked(exe.parent)
    files = {f.name: digest(f.read_bytes()) for f in folder.iterdir() if f.is_file()}
    write_json(folder/"run.json", dict(case=case, ram=ram, exit=rc, rom=digest(rom.read_bytes()), emulator=emulator,
                                       outputs=files, input_sha256=digest(image), saved_sha256=digest(battery.read_bytes())))
    print(ram, folder.name, rc, flush=True)
    need(rc == 64 and "failure.txt" not in files, f"{folder.name} stopped early")


def recheck(folder, case, ram, rom, image, scripts):
    """Every saved file against its receipt and the pinned inputs. Returns the files and a summary."""
    name, raw = folder.name, (folder/"run.json").read_bytes()
    receipt = json.loads(raw)
    files = {n: (folder/n).read_bytes() for n in receipt["outputs"]}
    need(receipt == dict(case=case, ram=ram, exit=64, rom=rom, emulator=receipt["emulator"], input_sha256=image,
                         saved_sha256=digest(files["observed.srm"]), outputs={n: digest(f) for n, f in files.items()}),
         f"{name} receipt")
    need(receipt["emulator"] in (PAYLOADS, {"Mesen": LINUX_MESEN}), "Mesen build")
    need(digest(files["boot.srm"]) == image, f"{name} battery")
    need(all(digest(files[n]) == sha for n, sha in scripts.items()), f"{name} scripts")
    need("failure.txt" not in files and not files["stderr.log"], f"{name} emulator errors")
    need(files["power.bin"] == bytes([RAM[ram][1]])*256, f"{name} power-on RAM")
    log = [line for line in files["stdout.log"].decode("ascii").split("\n") if line.strip()]
    need(all(re.fullmatch(r"\[CPU\] Uninitialized memory read: \$[0-9A-F]{6}\r?", line) for line in log),
         f"{name} unexpected Mesen output")
    return files, dict(receipt_sha256=digest(raw), uninitialized_reads=len(log)), receipt["emulator"]
