"""Offline checks of the menu tests: the keys, the page comparison and the case rules, all on made-up pages."""
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import pc07_menus as c

PARTY = bytes((0, 1, 7, 2, 0x80, 4, 3, 6, 5))
SEAT = [(2, 15, *c.SPRITE)]


def blank():
    page = {name: bytearray(size) for name, size in c.PARTS.items()}
    page["party"][0x580:0x589] = PARTY
    page["party"][0x430] = 7
    page["sprites"][1:512:4] = b"\xE0"*128  # below the screen
    return page


def draw(page, slot=8, row=6, frame=1, at=(2, 15)):
    """Show Schala from one of the nine slots: the slot, four sprites, a row of colours, tiles and the picture."""
    tile = 0x100 if slot == 8 else 0xE8
    page["slots"][64*slot], page["slots"][64*slot+3] = 7, frame
    page["slots"][64*slot+0x19], page["slots"][64*slot+0x1A] = tile & 0xFF, tile >> 8 | row << 1
    for i in range(4):
        page["sprites"][256+16*slot+4*i+1], page["sprites"][256+16*slot+4*i+3] = 100, tile >> 8 | row << 1
    page["colours"][32*row:32*row+32] = b"\x07"*32
    page["tiles"][32*tile-0x1000:32*tile-0x1000+32] = bytes([frame])*32
    for x in range(at[0], at[0]+3):
        page["picture"][4*(32*at[1]+x)] = 9
    return page


def files(pages, passes=None):
    names, passes = list(pages), passes or range(100, 100+50*len(pages), 50)
    out = {f"{n}.bin": b"".join(bytes(p[part]) for part in c.PARTS) for n, p in pages.items()}
    rows = "".join(f"{n}\t{3000+i}\t{count}\n" for i, (n, count) in enumerate(zip(names, passes)))
    return out | {f"{n}.png": b"\x89PNG" for n in names} | {"passes.tsv": b"name\tpoll\tpasses\n"+rows.encode()}


class KeyTests(unittest.TestCase):
    def test_words_become_frames(self):
        self.assertEqual(c.press("x48 !menu right40+50 down5 !end", 100),
                         "100-102:x 148!menu 149-188:right 239-241:down 244!end")
        with self.assertRaises(AttributeError):
            c.press("x")

    def test_random_buttons_repeat_and_never_pause(self):
        words = c.wander(3, "x50").split()
        self.assertEqual(words, c.wander(3, "x50").split())
        self.assertNotEqual(words, c.wander(4, "x50").split())
        self.assertFalse([w for w in words if w.startswith("start")])
        self.assertEqual((words[0], words[-1]), ("x50", "!alive"))
        self.assertTrue(set("xylr") <= {w[0] for w in words})


class PageTests(unittest.TestCase):
    def compare(self, new, old=None, places=()):
        c.compare(new, old or blank(), places)

    def test_accepts_only_her_name_and_sprite(self):
        self.compare(blank())
        self.compare(draw(blank()), places=SEAT)
        named = draw(blank())
        named["text"][0x40:0x4C:2] = c.SCHALA
        named["picture"][4*(32*15+9)] = 1
        self.compare(named, places=[*SEAT, (9, 15, *c.NAME)])

    def test_rejects_every_other_change(self):
        changes = {"records": ("party", 0x210), "slots": ("slots", 0x0C0), "text": ("text", 0x40), "sprites": ("sprites", 41),
                   "tiles": ("tiles", 0), "picture": ("picture", 0)}
        for label, (part, at) in changes.items():
            page = draw(blank())
            page[part][at] ^= 1
            with self.subTest(label), self.assertRaisesRegex(ValueError, label):
                self.compare(page, places=SEAT)

    def test_rejects_colours_someone_else_uses(self):
        page, old = draw(blank()), blank()
        for p in (page, old):
            p["sprites"][5], p["sprites"][7] = 50, 6 << 1  # another visible sprite in the same row
        with self.assertRaisesRegex(ValueError, "colours"):
            self.compare(page, old, SEAT)

    def test_notices_when_she_is_missing(self):
        page = draw(blank())
        page["sprites"][256+128+1:256+128+16:4] = b"\xE0"*4
        with self.assertRaisesRegex(ValueError, "missing"):
            self.compare(page, places=SEAT)
        with self.assertRaisesRegex(ValueError, "picture"):
            self.compare(blank(), places=SEAT)

    def test_finds_her_in_either_slot(self):
        spare, own = c.hers(draw(blank(), slot=7)), c.hers(draw(blank()))
        self.assertEqual(spare, own)
        self.assertEqual((own[0], len(own[1]), len(own[2])), (1, 30, 512))
        self.assertIsNone(c.hers(blank()))
        with self.assertRaisesRegex(ValueError, "one Schala"):
            c.hers(draw(draw(blank()), slot=7))


class CaseTests(unittest.TestCase):
    def hung(self, *names, after):
        """v1 recordings whose loop stops at `after`."""
        at = names.index(after)
        return files({n: blank() for n in names}, [100+10*min(i, at) for i in range(len(names))])

    def test_a_hang_is_a_loop_that_never_runs_again(self):
        names = ("a", "b", "c", "d", "e", "f")
        self.assertEqual(c.stopped(self.hung(*names, after="c"), "c"), dict(at="c", black=True))
        with self.assertRaisesRegex(ValueError, "hang"):
            c.stopped(files({n: blank() for n in names}), "c")
        with self.assertRaisesRegex(ValueError, "hang"):
            c.stopped(self.hung(*names, after="d"), "c")

    def exchange(self):
        names = ("boxes", "marle", "schala", "picked", "cancelled", "two", "refused", "icons", "field", "again")
        pages = {n: draw(blank(), at=(20, 15)) for n in names}
        for n in ("boxes", "marle"):
            pages[n]["text"][0x40:0x4C:2] = c.SCHALA
            pages[n]["picture"][4*(32*15+9)] = 1
        return pages, self.hung(*names, after="schala")

    def test_exchange(self):
        pages, control = self.exchange()
        self.assertEqual(c.check_exchange(files(pages), control)["v1_hangs"]["at"], "schala")
        pages["refused"]["party"][0x580:0x582] = b"\1\0"
        with self.assertRaisesRegex(ValueError, "refused swap"):
            c.check_exchange(files(pages), control)
        pages, control = self.exchange()
        with self.assertRaisesRegex(ValueError, "keeps running"):
            c.check_exchange(files(pages, [100]*len(pages)), control)

    def shop(self):
        names = ("shop", "list", "one", "bought", "street", "after")
        pages = {n: blank() for n in names}
        for i, page in enumerate(pages.values()):
            paid = i >= 3
            page["party"][0x100], page["party"][0x853:0x856] = 17+paid, (77056-10*paid).to_bytes(3, "little")
            for slot in range(7):
                page["slots"][64*slot], page["sprites"][256+16*slot+1] = slot, 150
        return pages, self.hung(*names, after="shop")

    def test_shop(self):
        pages, control = self.shop()
        self.assertEqual(c.check_shop(files(pages), control)["v1_hangs"], dict(at="shop", black=True))
        for part, at, message in (("party", 0x853, "10 G"), ("sprites", 256+1, "other seven"), ("party", 0x582, "party")):
            pages, control = self.shop()
            pages["bought"][part][at] = 0xE0
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                c.check_shop(files(pages), control)

    def test_random_buttons_must_end_in_a_menu(self):
        pages = {n: blank() for n in ("stop1", "closed", "alive")}
        for page in pages.values():
            page["party"][0x442] = 53
        good = files(pages, (100, 200, 240)) | {"observed.srm": b""}
        with mock.patch.object(c, "envelope", return_value=True):
            self.assertEqual(c.check_random(good, "random1")["pages"], 3)
            for bad in (files(pages, (100, 200, 201)), files(pages | {"alive": blank()}, (100, 200, 240))):
                with self.assertRaises(ValueError):
                    c.check_random(bad | {"observed.srm": b""}, "random1")


class ReportTests(unittest.TestCase):
    def test_published_report_covers_every_case(self):
        report = json.loads((ROOT/"references/pc07_menus_v1.json").read_text("utf-8"))
        self.assertEqual((report["roms"], report["prepared_sha256"]), (c.ROMS, c.PREPARED))
        self.assertEqual({n: (v["rom"], v["battery"], set(v["runs"])) for n, v in report["cases"].items()},
                         {n: (rom, battery, set(c.RAM)) for n, (rom, battery, _) in c.CASES.items()})


if __name__ == "__main__":
    unittest.main()
