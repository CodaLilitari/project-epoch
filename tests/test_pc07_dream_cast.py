"""Offline checks for the Dream cast report and the rejection paths in its verifier."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pc07_dream_cast as c

# case: MP before and after each cast (equal when the game declined it), and the targets
EXPECTED = {
    "dreamfall": [("Dreamfall", 93, 73, [3, 7])],
    "silk_veil": [("Silk Veil", 93, 85, [0])],
    "reverie": [("Reverie", 93, 78, [3])],
    "chain": [("Silk Veil", 93, 85, [2]), ("Reverie", 85, 70, [7]), ("Dreamfall", 70, 50, [3])],
    "mp19": [("Dreamfall", 19, 19, None), ("Dream Mist", 19, 9, [3, 7])],
    "mp20": [("Dreamfall", 20, 0, [3, 7])],
    "reload": [("Dream Mist", 73, 63, [3, 7])],
}


def join(values):
    return "/".join(map(str, values))


def recorded(want, mp, foes=None, temp=(0, 0, 0)):
    """The rows a correct cast leaves behind, built from the model rather than from a real trace."""
    spell, cost, kind = want["spell"], want["cost"], want["kind"]
    foes = dict(foes or c.FOES)
    targets = want.get("targets", [])
    menu = bytes([spell, 8, 128 if want["declined"] else 0, 255, 255, 255, cost]).hex()
    base = dict(poll="1", row=menu, queue="8100000000ff00", action="0000", casters="030002", targets="ff"*12,
                anim="000000", package="00", pending=join([0]*11), worn="0/64/0", hp="739/603/608", note="")

    def row(event, **changes):
        hp = [foes.get(slot, 1) for slot in range(3, 11)]
        return dict(base, event=event, mp=join([93, 97, mp]), foes=join(hp), temp=join(temp)) | changes

    if want["declined"]:
        return [row("row"), row("declined")]
    busy = dict(queue=f"01200103 00ff{spell:02x}".replace(" ", ""), casters="07ffff", action=f"02{spell:02x}")
    listed = bytes([len(targets), *targets]).ljust(12, b"\xff").hex()
    rows = [row("row"), row("confirm"), row("queued", **busy | dict(action="0200", casters="030002")),
            row("resolved", **busy), row("aimed", **busy, targets=listed), row("staged", **busy)]
    mp -= cost
    amounts = join(1264 if kind == "blast" and i in targets else 0 for i in range(11))
    rows += [row("paid", **busy),
             row("animate", **busy, anim=f"0202{spell:02x}", package=f"{c.SPELLS[spell][1]:02x}")]
    rows += [row("pose", note=pose) for pose in ("31", "32", "03")]
    rows += [row("complete", **busy), row("apply", **busy, pending=amounts)]
    if kind != "veil":
        foes.update({t: 0 for t in targets})
    temp = [v | (64 if kind == "veil" and i in targets else 0) for i, v in enumerate(temp)]
    rows.append(row("landed", **busy))
    idle = busy | dict(queue=c.IDLE)
    return rows + [row("final", **idle), row("returned", **idle)]


def state(mp):
    return dict(mp=mp, foes=dict(c.FOES), temp=[0, 0, 0], worn=[0, 64, 0])


class DreamCastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((ROOT/"references/pc07_dream_casts_v1.json").read_bytes())

    def test_evidence_identity(self):
        r = self.report
        mastery = json.loads((ROOT/"references/pc07_dream_mastery_v1.json").read_bytes())
        self.assertEqual(c.MASTERED, mastery["cases"][-1]["earn"]["output_sha256"])
        self.assertEqual((r["p2_sha256"], r["battery_sha256"]), (mastery["p2_sha256"], c.MASTERED))
        self.assertEqual(r["prepared_sha256"], {str(k): v for k, v in c.PREPARED.items()})
        self.assertIn(r["emulator_sha256"], ({"Mesen": c.LINUX_MESEN}, c.PAYLOADS))
        self.assertEqual(r["source_sha256"]["pc07_dream_cast.lua"], c.LUA_SHA)
        for name, pin in r["source_sha256"].items():
            self.assertEqual(c.digest((ROOT/"tools"/name).read_bytes()), pin, name)

    def test_reported_outcomes(self):
        cases = self.report["cases"]
        self.assertEqual(set(cases), set(EXPECTED))
        for name, expected in EXPECTED.items():
            self.assertEqual(set(cases[name]["runs"]), set(c.RAM))
            for run in cases[name]["runs"].values():
                self.assertEqual([(x["tech"], x["mp_before"], x["mp_after"], x.get("targets")) for x in run["casts"]],
                                 expected, name)
                for x in run["casts"]:
                    self.assertEqual("damage" in x, not x["declined"] and x["tech"].startswith("Dream"))
                    self.assertTrue(all(amount > 54 for amount in x.get("damage", [])))
        for ram in c.RAM:
            first, reload = cases["dreamfall"]["runs"][ram], cases["reload"]["runs"][ram]
            self.assertEqual(first["output_sha256"], reload["input_sha256"])
            self.assertNotEqual(first["input_sha256"], first["output_sha256"])
            for name in set(cases)-{"dreamfall"}:
                run = cases[name]["runs"][ram]
                self.assertEqual(run["input_sha256"], run["output_sha256"], name)

    def test_model_accepts_every_case(self):
        for name, case in c.CASES.items():
            mp = EXPECTED[name][0][1]
            now = state(mp)
            for want, (tech, before, after, targets) in zip(c.outcomes(case.casts, mp), EXPECTED[name], strict=True):
                rows = recorded(want, now["mp"], now["foes"], now["temp"])
                got = c.check_cast(rows, want, now)
                self.assertEqual((got["tech"], got["mp_before"], got["mp_after"], got.get("targets")),
                                 (tech, before, after, targets))

    def test_rejects_wrong_casts(self):
        blast, veil = c.outcomes("87", 93)[0], c.outcomes("84:right", 93)[0]
        erase = c.outcomes("86", 93)[0]
        for want, event, change, message in (
            (blast, "row", {"row": "870800ffffff13"}, "menu row"),
            (blast, "row", {"row": "870880ffffff14"}, "affordability"),
            (blast, "aimed", {"targets": "0103"+"ff"*10}, "targets"),
            (blast, "paid", {"mp": "93/97/53"}, "MP at paid"),
            (blast, "paid", {"mp": "73/97/73"}, "MP at paid"),
            (blast, "staged", {"mp": "93/97/73"}, "MP at staged"),
            (blast, "queued", {"queue": "0120010300ff86"}, "queue at queued"),
            (blast, "resolved", {"casters": "0700ff"}, "caster"),
            (blast, "animate", {"package": "32"}, "animation"),
            (blast, "apply", {"pending": join([0, 0, 0, 1264]+[0]*7)}, "damage list"),
            (blast, "apply", {"pending": join([5, 0, 0, 1264, 0, 0, 0, 1264, 0, 0, 0])}, "damage list"),
            (blast, "landed", {"foes": join([0, 1, 1, 1, 54, 1, 1, 1])}, "enemy HP after"),
            (blast, "landed", {"hp": "739/603/600"}, "ally HP"),
            (blast, "returned", {"queue": "0120010300ff87"}, "queue left behind"),
            (erase, "landed", {"foes": join([0, 1, 1, 1, 0, 1, 1, 1])}, "enemy HP after"),
            (veil, "landed", {"temp": "0/0/64"}, "temporary status"),
            (veil, "landed", {"worn": "64/64/0"}, "worn status"),
        ):
            rows = recorded(want, 93)
            index = next(i for i, r in enumerate(rows) if r["event"] == event)
            rows[index] = rows[index] | change
            with self.assertRaisesRegex(ValueError, message, msg=(event, change)):
                c.check_cast(rows, want, state(93))

    def test_rejects_a_declined_cast_that_acts(self):
        want = c.outcomes("87", 19)[0]
        self.assertTrue(want["declined"])
        for change in ({"mp": "93/97/0"}, {"queue": "0120010300ff87"}, {"foes": join([0]*8)}, {"temp": "0/0/64"}):
            rows = recorded(want, 19)
            rows[1] = rows[1] | change
            with self.assertRaisesRegex(ValueError, "declined", msg=change):
                c.check_cast(rows, want, state(19))

    def test_records_allow_only_mp_and_xp(self):
        before = bytearray(735)
        for i in range(8):
            before[80*i+43] = 200
        before[567] = 93
        after = bytearray(before)
        for i in range(8):
            xp = 22 if i in (0, 1, 7) else 16
            after[80*i+19], after[80*i+43] = xp, 200-xp
        after[567] = 73
        c.check_records(before, after, 20, refreshed=True)
        for offset in (0, 7, 80+22, 160+61, 560+22, 560+45, 640, 719, 720, 728, 729, 734):
            broken = bytearray(after)
            broken[offset] ^= 1
            with self.assertRaises(ValueError, msg=offset):
                c.check_records(before, broken, 20, refreshed=False)
        stale = bytearray(after)
        stale[560+61] ^= 1  # Attack waits for a menu refresh, so it must match once the game saves
        c.check_records(before, stale, 20, refreshed=False)
        with self.assertRaises(ValueError):
            c.check_records(before, stale, 20, refreshed=True)


if __name__ == "__main__":
    unittest.main()
