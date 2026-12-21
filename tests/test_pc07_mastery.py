"""Offline checks for the public p2 report and the rejection paths in the verifier."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pc07_mastery as m


class MasteryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((ROOT/"references/pc07_dream_mastery_v1.json").read_bytes())

    def test_evidence_identity(self):
        r = self.report
        self.assertEqual((r["p2_sha256"], r["seed_sha256"]), (m.ROM, m.SEED))
        self.assertEqual(r["earn_pad_sha256"], m.digest(m.PAD.encode()))
        self.assertEqual(r["source_sha256"]["pc07_mastery.lua"], m.LUA_SHA)
        self.assertEqual(r["payload_sha256"], m.PAYLOADS)
        self.assertEqual(r["settings_sha256"], m.SETTINGS_SHA256)
        for name, pin in r["source_sha256"].items():
            self.assertEqual(m.digest((ROOT/"tools"/name).read_bytes()), pin, name)

    def test_unlock_and_battery_chain(self):
        cases = self.report["cases"]
        self.assertEqual([c["threshold"] for c in cases], [250, 500, 900, 1400])
        for i, c in enumerate(cases):
            t = c["threshold"]
            earn, menu = c["earn"], c["reload_menu"]
            self.assertEqual(c["tech"], ["Silk Veil", "Dream Mist", "Reverie", "Dreamfall"][i])
            self.assertEqual((c["before_tp"], earn["award_tp"], earn["post_tp"], c["saved_tp"]),
                             (t-1, 2, t+1, t+1))
            self.assertEqual(c["remaining_tp"], [249, 399, 499, 0][i])
            self.assertEqual(c["learned"], i+5)
            self.assertEqual(c["mask"], [248, 252, 254, 255][i])
            self.assertEqual(c["mastered"], i == 3)
            self.assertEqual(earn["queued_ids"], [132+i])
            self.assertLess(earn["reward_poll"], earn["message_poll"])
            self.assertLess(earn["message_poll"], earn["commit_poll"])
            self.assertEqual(earn["input_sha256"], m.STARTS[t])
            self.assertNotEqual(earn["input_sha256"], earn["output_sha256"])
            self.assertEqual(earn["output_sha256"], menu["input_sha256"])
            self.assertEqual(menu["output_sha256"], menu["input_sha256"])
            self.assertEqual(menu["mp"], [8, 8, 8, 8, 8, 10, 15, 20][:5+i])
            self.assertEqual("repeat_win" in c, i == 3)
        again = cases[-1]["repeat_win"]
        self.assertEqual(again["input_sha256"], cases[-1]["earn"]["output_sha256"])
        self.assertEqual(again["input_sha256"], again["output_sha256"])
        self.assertEqual((again["queued_ids"], again["award_tp"], again["post_tp"]), ([], 2, 1401))

    def test_warnings_accounted_for(self):
        r = self.report
        sessions = [c[k] for c in r["cases"] for k in ("earn", "reload_menu", "repeat_win") if k in c]
        self.assertEqual(len(sessions), 9)
        self.assertEqual(r["common_uninitialized_reads"], 29)
        for s in sessions:
            self.assertEqual(s["uninitialized_reads"], 29+len(s["extra_reads_over_common"]))
            for key, value in s.items():
                if key.endswith("_sha256"):
                    self.assertRegex(value, r"^[a-f0-9]{64}$")

    def test_rejects_leaked_queue_and_repeat_unlock(self):
        row = dict(queue="ff"*16 + "87" + "ff"*7, alerts="000008", cursor="17")
        m.reward_check(row, 8, False)
        with self.assertRaisesRegex(ValueError, "queue"):
            m.reward_check(row, 8, True)
        with self.assertRaisesRegex(ValueError, "queue"):
            m.reward_check(dict(row, queue="01"+row["queue"][2:]), 8, False)
        with self.assertRaisesRegex(ValueError, "alert"):
            m.reward_check(dict(row, alerts="000000"), 8, False)

    def test_rejects_wrong_cost_id_and_wrap(self):
        menu = [dict(size=5, rows="8081828384ffffffff", chosen=v, mp=8)
                for v in [0, 128, 129, 130, 131, 132, 128]]
        self.assertEqual(m.menu_checks(menu, 5), [8]*5)
        for index, change in ((5, {"mp": 9}), (3, {"chosen": 129}), (6, {"chosen": 132}),
                              (0, {"rows": "808182838485ffffff"})):
            broken = menu.copy()
            broken[index] = dict(menu[index], **change)
            with self.assertRaisesRegex(ValueError, "menu"):
                m.menu_checks(broken, 5)

    def test_rejects_stock_or_vehicle_corruption(self):
        old, new = bytearray(8192), bytearray(8192)
        for i in range(7):
            start = 0x200 + i*80
            old[start] = new[start] = i
            old[start+43] = new[start+19] = 22 if i < 2 else 16
        m.preserve(old, new)
        for pos in (0x201, 0x430, 0x47f, 0x580, 0x588, 0x5da, 0x5df, 0xa00, 0x1ea0, 0x1ff2):
            damaged = new.copy()
            damaged[pos] ^= 1
            with self.assertRaises(ValueError, msg=hex(pos)):
                m.preserve(old, damaged)


if __name__ == "__main__":
    unittest.main()
