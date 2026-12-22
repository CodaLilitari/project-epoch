"""Project Epoch. Visit the menu pages and a shop with Schala in the party, beside the build before the fix.

`replay` runs controller-driven Mesen sessions for one power-on RAM pattern.
`verify` rechecks both patterns from the saved files without starting an emulator.
`audit` runs two routines of the new code in a small interpreter on every party that can form.
See docs/pc07_menus_v1.md.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import combinations
import os
from pathlib import Path
import random
import re

from mini65816 import Cpu
import pc07_dream_cast as cast
from pc07_dream_cast import MASTERED, RAM
import pc07_level_up as levels
from pc07_mastery import digest, envelope, need, number, write_json
import pc07_session as session
import pc07_victory as victory

OBSERVER = Path(__file__).with_suffix(".lua")
LUA_SHA = "b3caf1d595d34074eaf1ec9ab7ecd623cf87254d243675a79a6877cffe62de48"
ROMS = {"m1": "7daed9ff22e9d88e3f416f22798e8943b5a1efc7ff3e2d7ab176bb223af4fb66", "v1": victory.ROMS["v1"],
        "retail": "06d1c2b06b716052c5596aaa0c2e5632a027fee1a9a28439e509f813c30829a9"}
PREPARED = {"ready": victory.PREPARED,
            "hurt": "152c748adcf9f890a55384004ec05864d2851912fc631c78585c541d4c117124",
            "shop": "20f5f2ba46357ba7cc077fe39e07986b67985a8ae59e0455dacc1324c97ad80f",
            "without": "6b6c617026cdab720c751e21a5b2e33f65964666c6d6a3ea43f92cccd0e11743",
            "world": "318af98b0a35ab99356ba7a729521acbfeeed10945f8523962dac15a756323da",
            "retail": "1a52827e788bb840cbc39b722ee6aa07351ae9eba5e7e5b6328b0e7deddb1c89"}
SCHALA = bytes.fromhex("b2bcc1bac5ba")  # her name in the menu's letters
PICK, SHOP = 0x4B5B3B, 0x4B5A1E  # which colours she borrows, and the shop's party list

# The keys. "x48" holds X for three frames, and the next word starts 48 frames after it did. "right40+50" holds it
# for 40 and waits 50 more. "!menu" records the page as "menu".
STRIP = "!row0 down25 down25 down35 !row1 down35 !row2 down35 !row3 down35 !row4 "
TOUR = ("x48 !menu right25 a70 a50 a60 !items b45 b45 b50 right25 a60 " + STRIP + "down35 !row5 a55 !ayla b50 up25 "
        "up25 up25 up25 up25 up25 up35 !top down25 down25 a55 !dreams b50 !strip up25 a55 !marle down20 down20 down30 "
        "a55 !cure b50 b50 b50 !icons right25 a70 !config b50 right25 right25 a90 !cards b90 left25 left25 left25 "
        "left25 left25 a60 down30 down35 !status a55 !equip b45 b45 b90 y110 !full down25 down40 !hover b90 right40+50 "
        "!field")
EXCHANGE = ("x48 right15 right15 right15 right25 a70 !boxes down40 !marle down40 !schala a50 !picked b50 !cancelled "
            "a50 up40 !two a45 !refused b45 !icons b90 right40+50 !field x70 !again")
SWAP = "x48 right15 right15 right15 right25 a70 !boxes a50 down40 a45 !swapped b45 right25 a90 a70 a90 !saved b90 b90 !field"
HEAL = ("x48 !menu right25 a70 a50 a60 down25 down30 !aim a20 !used a70 !twice b50 b50 b60 right25 a60 down40 a60 "
        "!marle down20 down20 down30 a55 down20 down20 !target a30 !cured b60 b60 b60 b90 b90 !field")
RESERVE = ("y70 !full down30 down40 a40 !hers b40 !cancelled a30 right30 a40 !swapped b60 b60 b90 !back x60 right25 "
           "right25 a60 " + STRIP + "down35 !row5 up25 up25 up25 up25 up25 up25 up35 !top b60 left25 a70 a50 a60 !items "
           "b45 b45 b50 b90 !field")
COMBOS = ("x48 right25 right25 a60 !strip right40 !dual a60 !aura down40 !sword b50 !back right40 !triple a60 !delta b50 "
          "left40 down25 down25 down35 !lucca a60 !flame b50 b50 b90 !field x70 !again")
VISIT = "up28+30 a60 a90 !shop a60 !list a60 !one a60 !bought b60 b60 b90 !street x70 !after"
WORLD = ("l1+240 !map x80 !menu right25 a70 a50 a60 !items b45 b45 b50 right25 a60 !strip b50 b120 !back right40+50 "
         "down60+30 !walked x90 !again b120 !end")
WITHOUT = ("x48 !menu right25 a70 a50 a60 !items b45 b45 b50 right25 a60 " + STRIP + "up25 up25 up25 up25 up25 up35 !top "
           "a55 !crono b50 b50 b90 !field " + VISIT)
BUTTONS = 9*["a"]+4*["b"]+6*["up"]+8*["down"]+5*["left"]+6*["right"]+["x", "y", "l", "r", "select"]
PAUSES = 8, 12, 16, 24, 32, 60


def wander(seed, start):
    """A minute of random buttons, then close every page and open the menu again. START is left out: it pauses."""
    out, spent, count = [start], 0, 0
    while spent < 3600:
        seed = (seed*1103515245+12345) & 0x7fffffff
        button, pause = BUTTONS[(seed >> 8) % len(BUTTONS)], PAUSES[(seed >> 20) % len(PAUSES)]
        out.append(f"{button}{pause}")
        spent, count = spent+pause, count+1
        if count % 30 == 0:
            out.append(f"!stop{count//30}")
    return " ".join([*out, "b60", *8*["b50"], "!closed x70 !alive"])


PAIRS = {"tour": ("ready", TOUR), "exchange": ("ready", EXCHANGE), "swap": ("ready", SWAP), "heal": ("hurt", HEAL),
         "reserve": ("ready", RESERVE), "world": ("world", WORLD), "shop": ("shop", VISIT), "without": ("without", WITHOUT)}
CASES = {name+suffix: (rom, *case) for name, case in PAIRS.items() for suffix, rom in (("", "m1"), ("_v1", "v1"))}
CASES |= {"combos": ("m1", "ready", COMBOS), "combos_v1": ("v1", "ready", COMBOS),
          # Lucca is one row higher without Schala, so SELECT, which does nothing here, stands in for one press
          "combos_retail": ("retail", "retail", COMBOS.replace("down25 down25", "select25 down25"))}
CASES["again"] = ("m1", "saved", "x48 !menu right25 a70 a50 a60 !items")
CASES |= {f"random{i}": ("m1", "ready", wander(i, "x50")) for i in range(1, 7)}
CASES |= {f"random{i}": ("m1", "shop", wander(i, "up28+30 a60 a90")) for i in range(7, 9)}

# Where a page may look different from v1, in blocks of eight pixels: x, y, width, height.
NAME, SPRITE, CASTER = (6, 1), (3, 4), (3, 5)
PLACES = {
    "tour": {"items": [(17, 21, *NAME), (27, 21, *SPRITE)], "row0": [(2, 15, *SPRITE)], "row1": [(2, 9, *SPRITE)],
             "row2": [(2, 3, *SPRITE)], "top": [(2, 15, *SPRITE)], "dreams": [(2, 3, *SPRITE)], "strip": [(2, 15, *SPRITE)],
             "cure": [(17, 16, *NAME), (27, 15, *SPRITE), (2, 2, *CASTER)], "icons": [(2, 15, *SPRITE)],
             "equip": [(3, 3, *NAME)]},
    "exchange": dict.fromkeys(("boxes", "marle"), [(9, 15, *NAME), (20, 15, *SPRITE)]),
    "swap": {"boxes": [(9, 15, *NAME), (20, 15, *SPRITE)]},
    "heal": dict.fromkeys(("aim", "used", "twice"), [(17, 21, *NAME), (27, 21, *SPRITE)])
    | dict.fromkeys(("target", "cured"), [(17, 16, *NAME), (26, 15, 4, 5), (2, 2, *CASTER)]),
    "reserve": {"row3": [(2, 15, *SPRITE)], "row4": [(2, 9, *SPRITE)], "row5": [(2, 3, *SPRITE)]},
    "world": {"items": [(17, 21, *NAME), (27, 21, *SPRITE)], "strip": [(2, 15, *SPRITE)]},
    "without": {},
}
PARTS = dict(slots=0x240, party=0x900, text=0x1000, colours=0x100, sprites=544, tiles=0x1400, picture=3584)


def press(text, at=2741):
    out = []
    for word in text.split():
        if word[0] == "!":
            out.append(f"{at}{word}")
            at += 1
            continue
        key, held, then = re.fullmatch(r"([a-z]+?)(?:(\d+)\+)?(\d+)", word).groups()
        held, step = (int(held), int(held)+int(then)) if held else (3, int(then))
        out.append(f"{at}-{at+held-1}:{key}")
        at += step
    return " ".join(out)


def batteries(seed):
    """Slot one with Schala at 53 and her own stats, and variants of it."""
    need(digest(seed) == MASTERED, "expected the battery saved by pc07_mastery at 1,401 TP")
    need(seed[0x5F3:0x5F7]+seed[0x580:0x589] == bytes.fromhex("d0011816 000107028004030605"), "saved place and party")
    old = envelope(seed)
    ready = levels.caster(old.character_record, 53)
    hurt, shop = bytearray(ready), bytearray(seed)
    hurt[3:5] = (40).to_bytes(2, "little")
    shop[0x5F3:0x5F7] = bytes.fromhex("be00381b")  # outside an item shop
    without, world, retail = bytearray(shop), bytearray(seed), bytearray(seed)
    without[0x587] = 0x80  # no Magus. The loader only takes the full party, so it leaves her out
    world[0x5F3:0x5F7] = bytes.fromhex("f0012020")  # on the world map in 1000 A.D.
    retail[0x580:0x589] = bytes.fromhex("000102038004800605")  # the original seven, for the original game
    made = {"ready": levels.bind(old, seed, ready), "hurt": levels.bind(old, seed, bytes(hurt)),
            "shop": levels.bind(old, bytes(shop), ready), "without": levels.bind(old, bytes(without), ready),
            "world": levels.bind(old, bytes(world), ready),
            "retail": levels.bind(old, bytes(retail), ready)}
    need({n: digest(raw) for n, raw in made.items()} == PREPARED, "prepared batteries")
    return made


def replay(roms, seed_file, app, out, ram, jobs, names):
    for name, path in roms.items():
        need(digest(path.read_bytes()) == ROMS[name], f"expected the {name} game")
    need(not any((d/".git").exists() for d in (out, *out.parents)), "place sessions outside Git")
    seed, root, source = seed_file.read_bytes(), out/ram, OBSERVER.read_bytes()
    need(digest(source) == LUA_SHA, "unreviewed observer")
    images = batteries(seed)
    root.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        cast.share_linux_mesen(app, root)

    def run(name):
        rom, battery, keys = CASES[name]
        session.play(roms[rom], app, root/name, images[battery], ram, {"observe.lua": source},
                     dict(EPOCH_KEYS=press(keys)), list(CASES[name]))

    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(run, [n for n in names if n != "again"]))
    if "again" in names:
        images["saved"] = (root/"swap"/"observed.srm").read_bytes()
        run("again")
    need(all(digest(p.read_bytes()) == ROMS[n] for n, p in roms.items()) and seed_file.read_bytes() == seed, "immutable inputs")


def page(raw):
    need(len(raw) == sum(PARTS.values()), "page size")
    out, at = {}, 0
    for name, size in PARTS.items():
        out[name], at = raw[at:at+size], at+size
    return out


def pages(files):
    """The recorded pages in order, and how often the menu's loop had run at each."""
    rows = list(csv.DictReader(files["passes.tsv"].decode("ascii").splitlines(), delimiter="\t"))
    need(all(files[r["name"]+".png"].startswith(b"\x89PNG") for r in rows), "pictures")
    return {r["name"]: page(files[r["name"]+".bin"]) for r in rows}, {r["name"]: int(r["passes"]) for r in rows}


def order(p):
    return p["party"][0x580:0x589]


def record(p, who):
    return p["party"][0x200+80*who:0x250+80*who]


def shown(p, slot):
    return any(p["sprites"][256+16*slot+4*i+1] < 0xE0 for i in range(4))


def hers(p):
    """Her small sprite as (frame, colours, tiles), from the one slot that shows her, or None."""
    out = []
    for slot in range(9):
        s = p["slots"][64*slot:64*slot+64]
        if s[0] == 7 and shown(p, slot):
            row, at = s[0x1A] >> 1 & 7, 32*((s[0x1A] & 1) << 8 | s[0x19])-0x1000
            out.append((s[3], p["colours"][32*row+2:32*row+32], p["tiles"][at:at+256]+p["tiles"][at+512:at+768]))
    need(len(out) < 2, "one Schala on a page")
    return out[0] if out else None


def differ(a, b, size=1):
    return {i//size for i in range(0, len(a), size) if a[i:i+size] != b[i:i+size]}


def compare(new, old, places):
    """One page beside v1's: only her name, her sprite with its two slots, and an unused row of colours may differ."""
    need(new["party"] == old["party"], "records, bag or party")
    need(new["slots"][:0x1C0] == old["slots"][:0x1C0], "the other seven sprite slots")
    text = sorted(differ(new["text"], old["text"]))
    need(not text or text[-1]-text[0] < 12 and new["text"][text[0]:text[0]+12:2] == SCHALA, "text")
    spare = range(92, 100)  # sprites of the caster's slot and of hers
    need(differ(new["sprites"][:512], old["sprites"][:512], 4) <= {*spare} and new["sprites"][512:] == old["sprites"][512:],
         "sprites")
    rows = differ(new["colours"], old["colours"], 32)
    used = {new["sprites"][4*i+3] >> 1 & 7 for i in range(128) if i not in spare and new["sprites"][4*i+1] < 0xE0}
    need(len(rows) < 2 and not rows & used, "colours")
    need(differ(new["tiles"], old["tiles"], 32) <= {t+i for t in (0x68, 0x78, 0x80, 0x90) for i in range(8)}, "tiles")
    changed = {(i % 32, i//32) for i in differ(new["picture"], old["picture"], 4)}
    boxes = [{(x+i, y+j) for i in range(w) for j in range(h)} for x, y, w, h in places]
    need(changed <= set().union(*boxes) and all(changed & box for box in boxes), "picture")
    need(hers(new) is not None or not any(w*h >= 12 for *_, w, h in places), "she is missing")


def together(name, files, control, count=None):
    """The pages both builds reached, and how many of them look exactly the same."""
    (new, _), (old, _) = pages(files), pages(control)
    need(list(new) == list(old), f"{name} pages")
    for n in list(new)[:count]:
        try:
            compare(new[n], old[n], PLACES[name].get(n, ()))
        except ValueError as problem:
            raise ValueError(f"{name} {n}: {problem}") from None
    names = list(new)[:count]
    return dict(pages=len(names), identical=sum(n not in PLACES[name] for n in names))


def stopped(control, first):
    """v1 hangs here for good: the menu's loop never runs again and the picture stays the same."""
    old, passes = pages(control)
    names = list(old)[list(old).index(first):]
    need(len(names) > 3 and len({passes[n] for n in names}) == 1 and len({old[n]["picture"] for n in names}) == 1,
         "v1 should hang")
    return dict(at=first, black=not any(old[first]["picture"]))


def check_exchange(files, control):
    new, passes = pages(files)
    need(len({p["party"] for p in new.values()}) == 1, "a refused swap changes nothing")
    counts = [passes[n] for n in new if n != "field"]
    need(all(a < b for a, b in zip(counts, counts[1:])), "the menu keeps running")
    return dict(together("exchange", files, control, 2), v1_hangs=stopped(control, "schala"))


def check_swap(files, control):
    (new, _), (old, _) = pages(files), pages(control)
    need(order(new["swapped"]) == order(new["boxes"]) == order(old["boxes"]), "the swap is refused")
    need(order(old["swapped"])[:3] == b"\1\0\7", "v1 swaps Crono and Marle")
    saved, boot = files["observed.srm"], files["boot.srm"]
    need(saved != boot and envelope(saved).character_record == record(new["field"], 7)
         and saved[0x580:0x589] == order(new["field"]), "the party is saved")
    need(control["observed.srm"] == boot, "v1 saves nothing")
    return dict(together("swap", files, control, 1), bytes_saved=len(differ(saved, boot)), v1_bytes_saved=0)


def check_heal(files, control):
    new, _ = pages(files)
    hp = {n: number(record(p, 7), 3) for n, p in new.items()}
    marle = [record(new[n], 1)[7] for n in ("target", "field")]
    tonics = [new[n]["party"][0x100] for n in ("aim", "field")]
    need([hp[n] for n in ("menu", "aim", "twice", "target", "field")] == [40, 40, 90, 90, 780], "her HP")
    need(marle[0]-marle[1] == 2 and tonics[0]-tonics[1] == 1, "Marle's MP or the Tonic")
    return dict(together("heal", files, control), hp=[40, 90, 780])


def check_reserve(files, control):
    new, _ = pages(files)
    need([order(new[n])[2] for n in ("full", "cancelled", "swapped", "field")] == [7, 7, 3, 3] and
         order(new["field"])[6] == 7, "Robo takes her place")
    return together("reserve", files, control)


def purchase(new, passes):
    paid = [int.from_bytes(new[n]["party"][0x853:0x856], "little") for n in ("list", "bought")]
    tonics = [new[n]["party"][0x100] for n in ("list", "bought")]
    need(paid[0]-paid[1] == 10 and tonics[1]-tonics[0] == 1, "a Tonic for 10 G")
    need(passes["after"] > passes["street"], "the menu opens after the shop")


def check_shop(files, control):
    new, passes = pages(files)
    purchase(new, passes)
    for n in ("shop", "list", "one", "bought"):
        slots = {new[n]["slots"][64*s] for s in range(9) if shown(new[n], s)}
        need(slots == set(range(7)), "the shop shows the other seven")
    need(len({order(p) for p in new.values()}) == 1 and order(new["after"])[2] == 7, "she stays in the party")
    hang = stopped(control, "shop")
    need(hang["black"], "v1 shows a black screen")
    return dict(pages=len(new), v1_hangs=hang)


def check_without(files, control):
    new, passes = pages(files)
    purchase(new, passes)
    need(all(order(p)[2] == 0x87 and not any(record(p, 7)) for p in new.values()), "the loader leaves her out")
    return together("without", files, control)


def check_combos(files, control, retail):
    """Dual and Triple lists open again, and look like the original game's."""
    (new, passes), (original, _) = pages(files), pages(retail)
    lists = ("aura", "sword", "delta", "flame")
    need(all(new[n]["picture"] == original[n]["picture"] for n in lists), "a list looks different from the original")
    need(passes["again"] > passes["field"] and len({p["party"] for p in new.values()}) == 1, "the menu opens again")
    return dict(pages=len(new), same_as_retail=len(lists), v1_hangs=stopped(control, "aura"))


def check_again(files, swap):
    before, (new, _) = pages(swap)[0]["field"], pages(files)
    need(all(p["party"][:0x480] == before["party"][:0x480] and order(p) == order(before) for p in new.values()),
         "the saved party comes back")
    return dict(pages=len(new))


def check_random(files, name):
    new, passes = pages(files)
    last = new["alive"]
    need(passes["alive"]-passes["closed"] > 30, "the menu opens after a minute of random buttons")
    need(order(last)[:2] == b"\0\1" and sorted(order(last)) == [*range(8), 0x80], "the party")
    need((record(last, 7)[0], record(last, 7)[18]) == (7, 53) and envelope(files["observed.srm"]), "her record or the save")
    return dict(pages=len(new), presses=len([w for w in CASES[name][2].split() if w[0] != "!"]))


CHECKS = {"exchange": check_exchange, "swap": check_swap, "heal": check_heal, "reserve": check_reserve, "shop": check_shop,
          "without": check_without}


def check(files):
    """All the cases of one power-on pattern."""
    results = {n: CHECKS.get(n, lambda f, c, n=n: together(n, f, c))(files[n], files[n+"_v1"]) for n in PAIRS}
    results["combos"] = check_combos(files["combos"], files["combos_v1"], files["combos_retail"])
    results["again"] = check_again(files["again"], files["swap"])
    results |= {n: check_random(files[n], n) for n in files if n.startswith("random")}
    # v1 already draws her correctly on the full exchange page, where she has a slot. She must look like that everywhere.
    reference = pages(files["tour_v1"])[0]
    look = {h[0]: h[1:] for h in (hers(reference[n]) for n in ("full", "hover"))}
    need(len(look) == 2, "two frames of the reference")
    for name, result in results.items():
        drawn = [h for h in map(hers, pages(files[name])[0].values()) if h]
        need(all(look.setdefault(h[0], h[1:]) == h[1:] for h in drawn), f"{name}: her colours or tiles")
        result["she_is_drawn"] = len(drawn)
    return results


def verify(out):
    need(digest(OBSERVER.read_bytes()) == LUA_SHA, "observer changed")
    cases, emulators = {}, []
    for ram in RAM:
        files, runs = {}, {}
        for name, (rom, battery, _) in CASES.items():
            image = PREPARED[battery] if battery in PREPARED else digest(files["swap"]["observed.srm"])
            files[name], runs[name], emulator = session.recheck(out/ram/name, list(CASES[name]), ram, ROMS[rom], image,
                                                                {"observe.lua": LUA_SHA})
            emulators.append(emulator)
        for name, result in check(files).items():
            runs[name].update(result)
        for name, (rom, battery, _) in CASES.items():
            cases.setdefault(name, dict(rom=rom, battery=battery, runs={}))["runs"][ram] = runs[name]
    need(all(e == emulators[0] for e in emulators), "one Mesen build per report")
    tools = ("pc07_menus.lua", "pc07_menus.py", "mini65816.py", "pc07_session.py", "pc07_patch_menus_v1.py", "pc07_victory.py",
             "pc07_level_up.py", "pc07_dream_cast.py", "pc07_mastery.py", "schala_progression.py", "epoch_mesen_runtime.py",
             "schala_sidecar_v2.py", "schala_sidecar.py")
    return dict(
        schema="pc07_menus_v1", evidence_level="verified-runtime", reproduce="docs/pc07_menus_v1.md",
        scope="Every page of the main menu, the full exchange page and one item shop, each beside the build before the "
              "fix, then eight minutes of random buttons. Fresh emulator processes, repeated with power-on RAM filled "
              "with $00 and with $FF.",
        limits="The full party of eight, which is all that saves and loads so far. One shop. START was left out of the "
               "random buttons because it pauses the game.",
        roms=ROMS, battery_sha256=MASTERED, prepared_sha256=PREPARED, mesen_version="2.1.1", emulator_sha256=emulators[0],
        source_sha256={n: digest(OBSERVER.with_name(n).read_bytes()) for n in tools}, cases=cases)


def audit(rom):
    """Which colours she borrows and what a shop's list becomes, for every set of members and every place in the list."""
    image = rom.read_bytes()
    need(digest(image) == ROMS["m1"], "expected the m1 build")
    rng, parties = random.Random(8), 0

    def call(entry, names, active):
        cpu = Cpu(lambda a: image[a & 0x3FFFFF if a >= 0xC00000 else a], wide="ax", d=0)
        cpu.ram[0xD5F:0xD72] = bytes(names).ljust(9, b"\xff")+bytes(range(10))
        cpu.ram[0x73], cpu.ram[0x75], cpu.ram[0x85] = active, len(names), len(names)
        start = cpu.s
        cpu.push(0x4BFFEF, 3 if entry == SHOP else 2)
        cpu.pc = entry
        cpu.run(0x4BFFF0)
        need(cpu.s == start and all(at < 0x90 or 0xD5F <= at < 0xD72 or start-16 < at <= start for at in cpu.written),
             "stray write")
        return cpu

    for size in range(8):
        for others in combinations(range(7), size):
            for _ in range(6):
                names = rng.sample(others, size)
                at = rng.randrange(size+1)
                names.insert(at, 7)
                active, parties = rng.randint(1, min(3, size+1)), parties+1
                owner = call(PICK, names, active).a
                near = names[max(0, at-2):at+3] if size == 7 else names
                need(owner < 7 and owner not in near, "she would take a neighbour's colours")
                cpu, left = call(SHOP, names, active), [n for n in names if n != 7]
                need(cpu.ram[0xD5F:0xD68] == bytes(left).ljust(9, b"\xff") and
                     cpu.ram[0xD68:0xD68+size] == bytes(i for i in range(size+1) if i != at), "the shop's list")
                need((cpu.ram[0x73], cpu.ram[0x75], cpu.ram[0x85]) == (active-(at < active), size, size), "the shop's counts")
                need((cpu.x, cpu.flag["m"], cpu.flag["x"]) == (0, True, True), "registers")
                same = call(SHOP, left, 1) if left else None
                need(not left or same.ram[0xD5F:0xD68] == bytes(left).ljust(9, b"\xff"), "a party without her")
    print(f"{parties} parties: she never borrows a neighbour's colours, and a shop lists the others in order.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("replay")
    for option in ("menus", "victory", "retail", "battery", "app"):
        run.add_argument("--"+option, type=Path, required=True)
    run.add_argument("--ram", choices=RAM, required=True)
    run.add_argument("--jobs", type=int, default=2)
    run.add_argument("--only", nargs="+", metavar="CASE", choices=CASES, default=list(CASES),
                     help="some of the cases (swap comes before again)")
    recheck = commands.add_parser("verify")
    recheck.add_argument("--report", type=Path, help="new summary JSON, never overwritten")
    for sub in (run, recheck):
        sub.add_argument("--out", type=Path, required=True, help="private session root")
    commands.add_parser("audit").add_argument("--menus", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "audit":
        audit(args.menus)
        return
    out = args.out.resolve()
    if args.action == "replay":
        roms = {"m1": args.menus.resolve(), "v1": args.victory.resolve(), "retail": args.retail.resolve()}
        replay(roms, args.battery.resolve(), args.app.resolve(), out, args.ram, args.jobs, args.only)
        return
    report = verify(out)
    if args.report:
        write_json(args.report, report)
    print(f"Verified {len(CASES)} cases on {len(RAM)} power-on RAM patterns.")


if __name__ == "__main__":
    main()
