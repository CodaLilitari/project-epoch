"""Offline checks for the level-up report, the model behind it, and what its verifier rejects."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import pc07_growth_contract_v1 as contract
import pc07_level_up as c

# case: her level, HP, MP, Magic and XP still needed, before and after the battle
EXPECTED = {
    "short": ((53, 780, 95, 64, 23), (53, 780, 95, 64, 1)),
    "exact": ((53, 780, 95, 64, 22), (54, 795, 96, 65, 16270)),
    "party": ((53, 780, 95, 64, 5), (54, 795, 96, 65, 16253)),
    "control": ((53, 780, 95, 64, 5), (53, 780, 95, 64, 5)),
    "bracket": ((30, 435, 72, 40, 22), (31, 450, 73, 41, 5690)),
    "cap": ((98, 999, 99, 99, 22), (99, 999, 99, 99, 0)),
    "learn": ((53, 780, 95, 64, 22), (54, 795, 96, 65, 16270)),
    "old_save": ((53, 969, 93, 28, 22), (54, 984, 94, 62, 16270)),
    "again": ((54, 795, 96, 65, 16270), (54, 795, 96, 65, 16248)),
}
BANNERS = {"party": [(0, 4, 0), (1, 4, 1), (2, 4, 7)], "control": [(0, 4, 0), (1, 4, 1)],
           "learn": [(2, 4, 7), (2, 5, 7)], "short": [], "again": []}


def made_up_tables():
    """Round numbers in the shape of the retail tables, which stay private."""
    t = c.Tables.__new__(c.Tables)
    t.raw = bytes([20, 10, 40, 12, 60, 14, 99, 16]*7 + [30, 2, 99, 1, 0, 0, 0, 0]*7 + [100, 50, 0, 40, 30, 20, 10]*8)
    t.xp = [0]+[10*level for level in range(1, 99)]+[0]
    return t


def record(pc=0, level=10, left=30):
    r = bytearray(80)
    r[0], r[18] = pc, level
    c.put(r, 5, 200)
    c.put(r, 9, 40)
    r[0x2F:0x36] = bytes((5, 8, 0, 8, 8, 5, 2))
    r[0x0D] = 12
    c.put(r, 43, left)
    return bytes(r)


def traced(passes, banners):
    rows = []
    for seat, crossed, xp, before, after in passes:
        base = dict(seat=str(seat), crossed=str(crossed), xp=str(xp), detail="")
        rows += [dict(base, event="step", record=before.hex()), dict(base, event="grown", record=after.hex())]
    for seat, line, name in banners:
        base = dict(seat=str(seat), crossed="", xp="", record="")
        rows += [dict(base, event="message", detail=line+"0000"), dict(base, event="name", detail=name+"05")]
    return rows


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((ROOT/"references/pc07_level_up_v1.json").read_bytes())

    def test_evidence_identity(self):
        r = self.report
        casts = json.loads((ROOT/"references/pc07_dream_casts_v1.json").read_bytes())
        self.assertEqual((r["roms"]["p2"], r["battery_sha256"]), (casts["p2_sha256"], casts["battery_sha256"]))
        self.assertEqual((r["roms"], r["prepared_sha256"]), (c.ROMS, c.PREPARED))
        self.assertEqual(r["growth_row_sha256"], contract.ROW_SHA)
        self.assertEqual(r["source_sha256"]["pc07_level_up.lua"], c.LUA_SHA)
        for name, pin in r["source_sha256"].items():
            self.assertEqual(c.digest((ROOT/"tools"/name).read_bytes()), pin, name)

    def test_reported_outcomes(self):
        cases = self.report["cases"]
        self.assertEqual(set(cases), {*EXPECTED, "status"})
        for name, expected in EXPECTED.items():
            for ram in c.RAM:
                run = cases[name]["runs"][ram]
                seen = [(v["level"], v["hp"], v["mp"], v["stats"]["magic"], v["xp_left"])
                        for v in (run["schala_before"], run["schala_after"])]
                self.assertEqual(tuple(seen), expected, name)
                self.assertEqual([(b["seat"], b["message"], b["character"]) for b in run["banners"]],
                                 BANNERS.get(name, [(2, 4, 7)]), name)
        for ram in c.RAM:
            saved = cases["exact"]["runs"][ram]["output_sha256"]
            self.assertEqual({cases[n]["runs"][ram]["input_sha256"] for n in ("status", "again")}, {saved})
            for name in set(cases)-{"exact"}:
                run = cases[name]["runs"][ram]
                self.assertEqual(run["input_sha256"], run["output_sha256"], name)

    def test_damage_follows_level_and_magic(self):
        cases = self.report["cases"]
        for name in EXPECTED:
            run = cases[name]["runs"]["zeros"]
            full = c.POWER[{"Dream Mist": 0x85, "Dreamfall": 0x87}[run["spell"]]]*12*(run["level"]+run["magic"])//15
            low = full*(256-run["enemy_magic_defense"]*5//2)//256
            self.assertTrue(all(low <= d <= low+run["magic"]*3//10+1 for d in run["damage"]), name)


class ModelTests(unittest.TestCase):
    def test_original_row_is_the_design(self):
        self.assertEqual(c.ROW, contract.growth_row())
        r = record(7)
        for level in range(2, 100):
            r = bytearray(r)
            r[18] = level
            if level == 2:
                c.put(r, 5, 65)
                c.put(r, 9, 14)
                r[0x2F:0x36] = bytes((2, 5, 0, 7, 9, 10, 10))
                r[0x0D] = 10
            r = c.grow(r, c.ROW)
            want = c.progression.project_level(level, c.DESIGN)
            self.assertEqual((c.number(r, 5), r[9]), (want["hp"], want["mp"]))
            self.assertEqual([r[o] for o in c.LIVE], [want["stats"][n] for n in c.progression.STAT_NAMES])

    def test_level_loop(self):
        t = made_up_tables()
        for left, award, level, remaining, crossings in ((31, 30, 10, 1, 0), (30, 30, 11, 110, 1), (5, 30, 11, 85, 1),
                                                         (5, 5+110+120+7, 13, 123, 3)):
            final, passes = c.win(record(left=left), award, t)
            self.assertEqual((final[18], c.number(final, 43), sum(p[0] for p in passes)), (level, remaining, crossings))
        final, passes = c.win(record(left=5), 300, t, reserve=True)
        self.assertEqual((final[18], len(passes)), (11, 1))  # one pass, whatever is left over
        final, _ = c.win(record(level=98, left=5), 300, t)
        self.assertEqual((final[18], c.number(final, 43)), (99, 0))
        final, passes = c.win(record(level=99, left=0), 300, t)
        self.assertEqual((final[18], [p[0] for p in passes], c.number(final, 19, 3)), (99, [0], 300))

    def test_caster_record_and_menu_values(self):
        r = bytearray(record(7, 53, 1759))
        r[0x0B:0x12] = bytes((86, 93, 16, 28, 23, 27, 85))
        r[0x36:0x3F] = bytes((86, 93, 16, 28, 23, 27, 95, 236, 211))
        r[22:25] = (1401).to_bytes(3, "little")
        new = c.caster(bytes(r), 53)
        self.assertEqual(list(new[0x0B:0x12]), [15, 38, 10, 64, 22, 32, 88])
        self.assertEqual(list(new[0x36:0x3F]), [15, 38, 10, 64, 22, 32, 98, 142, 156])
        self.assertEqual((c.number(new, 0x3F), new[0x31]), (780, 0))
        kept = set(range(80))-{3, 4, 5, 6, 7, 9, *range(0x0B, 0x12), *range(0x2F, 0x41)}
        self.assertTrue(all(new[i] == r[i] for i in kept))

    def test_rebinding_and_conversion(self):
        slot = bytearray(0xA00)
        for pc in range(7):
            slot[0x200+80*pc] = pc
        image = bytearray(0x2000)
        image[:0xA00] = slot
        c.put(image, 0x1FF0, c.slot_checksum(bytes(slot)))
        c.put(image, 0x1FF8, 0xE41B)
        r = bytearray(record(7, 53, 1759))
        r[2] = 0x90
        r[0x3D] = 122  # a weapon of 220 at Power 0
        r[0x36:0x3D] = r[0x0B:0x12]
        value = c.codec.prepare_sidecar_v2(
            character_record=bytes(r), name=b"\xff"*6, tech_progress=8, learned_mask=255, combo_state=bytes(16),
            quest_state=b"\x0f\x03"+bytes(6), flags=1, sequence=0, serialized_vanilla_slot=bytes(slot), slot_number=1)
        image = c.codec.install_sidecar_v2(bytes(image), 1, c.codec.encode_sidecar_v2(value, bytes(slot)))
        edited = bytearray(image)
        edited[0x213] = 9
        bound = c.bind(c.envelope(image), bytes(edited), bytes(r))
        self.assertEqual(c.envelope(bound).character_record, bytes(r))
        self.assertTrue(all(a == b or i in (0x213, 0x1FF0, 0x1FF1) or 0x1E00 <= i < 0x1EA0
                            for i, (a, b) in enumerate(zip(image, bound))))
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder)/"old.srm", Path(folder)/"new.srm"
            source.write_bytes(image)
            c.convert(source, target)
            self.assertEqual(source.read_bytes(), image)
            self.assertEqual(target.read_bytes()[:0x1E00], image[:0x1E00])
            self.assertEqual(c.envelope(target.read_bytes()).character_record[0x0E], 64)
            with self.assertRaises(FileExistsError):
                c.convert(source, target)
        r[0x3D] = 0  # out of date: no weapon gives this at Power 20
        r[0x0B] = r[0x36] = 20
        with self.assertRaisesRegex(ValueError, "out of date"):
            c.caster(bytes(r), 53)


class RejectionTests(unittest.TestCase):
    def setUp(self):
        t = made_up_tables()
        self.passes = [(0, *p) for p in c.win(record(left=5), 22, t)[1]]
        self.passes += [(2, *p) for p in c.win(record(7, left=22), 22, t)[1]]
        self.passes += [(3, *p) for p in c.win(record(2), 16, t, reserve=True)[1]]
        self.banners = [(0, "4:00", "232c7e"), (2, "4:07", c.SCHALA)]
        self.rows = traced(self.passes, self.banners)
        c.check_levels(self.rows, self.passes, self.banners)

    def test_wrong_levels(self):
        def flip(text, offset):
            raw = bytearray.fromhex(text)
            raw[offset] ^= 1
            return raw.hex()

        for index, changes in ((0, {"seat": "1"}), (0, {"crossed": "0"}), (1, {"xp": "1"}), (4, {"event": "grown"}),
                               *((i, {"record": flip(self.rows[i]["record"], o)}) for i, o in
                                 ((0, 0x12), (1, 0x05), (1, 0x0E), (5, 0x0B), (5, 0x2B), (4, 0x31), (5, 0x3D), (6, 0x40), (7, 0x4F)))):
            rows = [dict(r) for r in self.rows]
            rows[index].update(changes)
            with self.assertRaises(ValueError, msg=(index, changes)):
                c.check_levels(rows, self.passes, self.banners)
        with self.assertRaisesRegex(ValueError, "level passes"):
            c.check_levels(self.rows[2:], self.passes, self.banners)

    def test_wrong_banners(self):
        for index, changes in ((-1, {"detail": "0000004d"}), (-1, {"detail": "4d2c7e05"}), (-2, {"detail": "4:000000"}),
                               (-2, {"seat": "1"}), (-3, {"event": "message"})):
            rows = [dict(r) for r in self.rows]
            rows[index].update(changes)
            with self.assertRaisesRegex(ValueError, "banners or names", msg=(index, changes)):
                c.check_levels(rows, self.passes, self.banners)
        with self.assertRaisesRegex(ValueError, "banners or names"):
            c.check_levels(self.rows+self.rows[-2:], self.passes, self.banners)

    def test_wrong_damage(self):
        rows = [dict(event="damage", detail="53/64/50/0/0/0/50/0/0/0")]
        self.assertEqual(c.check_damage(rows, [(3, 1822), (7, 1826)], 0x87)["enemy_magic_defense"], 50)
        for amount in (1264, 1818, 1840, 2600):
            with self.assertRaisesRegex(ValueError, "damage to enemy 7"):
                c.check_damage(rows, [(3, 1822), (7, amount)], 0x87)


if __name__ == "__main__":
    unittest.main()
