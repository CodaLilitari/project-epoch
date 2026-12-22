"""Offline checks of Schala's victory: packing, the animation entry and the session verifier. No ROM or drawing needed."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import native_pc07_pose_codec_v1 as codec
import pc07_patch_contract_v1 as contract
import pc07_patch_victory_v1 as patch
import pc07_victory as c


def figure(cells):
    rows = [[0]*48 for _ in range(48)]
    for x, y, color in cells:
        rows[y][x] = color
    return rows


BODY = [(x, y, 1+(x+y) % 12) for x in range(9, 24) for y in range(9, 40)]


class PackTests(unittest.TestCase):
    def test_frames_survive_the_sprite_format(self):
        drawn = {"a": figure(BODY), "b": figure([*BODY, *((x, y, 3) for x in range(4, 9) for y in range(10, 20))]),
                 "c": figure([(x, y, 5) for x in range(3, 30) for y in range(11, 40)])}
        records, tiles = patch.pack(drawn)
        self.assertEqual(len(records), 120)
        canvas = bytes(32*patch.FIRST_TILE)+tiles
        for i, rows in enumerate(drawn.values()):
            self.assertEqual(codec.decode_record(canvas, records[40*i:40*i+40]), rows)
        words = [int.from_bytes(records[i:i+2], "little") for r in range(0, 120, 40) for i in range(r, r+32, 2)]
        last = patch.FIRST_TILE+len(tiles)//32
        self.assertTrue(all(w == 0 or patch.FIRST_TILE <= w < last for w in words))
        self.assertEqual(len({tiles[i:i+32] for i in range(0, len(tiles), 32)}), len(tiles)//32)

    def test_rejects_figures_that_do_not_fit(self):
        for rows in (figure([(0, 0, 1), (20, 0, 1), (40, 0, 1), (0, 40, 1), (40, 40, 1)]), figure([])[:47]):
            with self.assertRaises(ValueError):
                patch.pack({"a": rows})


class AnimationTests(unittest.TestCase):
    def test_entries(self):
        names, frames, durations = patch.animation((*patch.TURN, 1, 30, "smile"), (8, 8, 8, 8, 8, 14, 20))
        self.assertEqual((names, frames, durations), (("smile",), bytes((1, 3, 0, 2, 1, 30, 35, 255)), bytes((8, 8, 8, 8, 8, 14, 20, 0))))
        self.assertEqual(patch.animation((1, "a", "b", "a", 2, 3, "b"), (1,)*7)[1][:7], bytes((1, 35, 36, 35, 2, 3, 36)))
        for frames, durations in (((1,)*8, (1,)*8), ((1,)*7, (1,)*6), ((1,)*7, (1, 1, 1, 0, 1, 1, 1))):
            with self.assertRaises(ValueError):
                patch.animation(frames, durations)

    def test_both_victories_touch_the_same_bytes(self):
        chosen, alternate = contract.load("victory"), contract.load("victory_curtsy")
        self.assertEqual([e[:3] for e in chosen.edits], [e[:3] for e in alternate.edits])
        self.assertEqual([e[1] for e in chosen.edits], [0x424028, 0x42442C, 0x424830, 0x424C34, 0x425128])
        self.assertNotEqual(chosen.edits[0][3], alternate.edits[0][3])
        self.assertEqual(len({e[3] for e in chosen.edits[:4]}), 1)
        self.assertLess(0x4231C0+chosen.allocations[1][2], 0x424000)


def tsv(head, rows):
    return ("\t".join(head)+"\n"+"".join("\t".join(map(str, r))+"\n" for r in rows)).encode()


class SessionTests(unittest.TestCase):
    """The verifier on made-up sessions."""

    def battle(self, hers):
        others = [(5+10*i, "pose", 0, i, 40+i, 2) for i in range(5)]+[(7+10*i, "pose", 1, i, 50+i, 3) for i in range(6)]
        rows = sorted(others+[(t, "pose", 2, s, p, 0) for t, s, p in hers])
        files = {"poses.tsv": tsv(("frame", "event", "seat", "step", "picture", "facing"),
                                  [(0, "start", "", "", "", ""), *rows, (67, "end", "", "", "", "")]),
                 "post.bin": b"p", "home.bin": b"h", "observed.srm": b"s"}
        return files | {f"v_{t:03d}.png": b"\x89PNG" for t in range(2, 172, 2)}

    def exchange(self, loop, gaps, start=2882):
        rows, at = [(2771, 0, 220, 0, 0, 0)], start
        for i in range(12):
            rows.append((at, 5, 66, 11, i % len(loop), loop[i % len(loop)]))
            at += gaps[i % len(loop)]
        files = {"poses.tsv": tsv(("poll", "slot", "bank", "animation", "step", "picture"), rows), "picked.png": b"\x89PNG"}
        return files | dict.fromkeys(("picked.bin", "end.bin"), b"r") | dict.fromkeys(("observed.srm", "boot.srm"), b"s")

    def test_accepts_the_planned_pose(self):
        detail = c.check_win(self.battle(c.planned(9)), self.battle([(9, 0, 0)]))
        self.assertEqual((detail["facing"], detail["poses"][-1]), (0, [63, 6, 35]))
        picked = self.exchange(list(c.FRAMES[4:7]), list(c.DURATIONS[4:7]))
        self.assertEqual(c.check_picked(picked, self.exchange([1], [40]))["repeats"], 4)

    def test_rejects_other_battles(self):
        still, good = self.battle([(9, 0, 0)]), c.planned(9)
        for hers in (good[:-1], [*good[:-1], (63, 6, 36)], [(t+2, s, p) for t, s, p in good], [(9, 0, 0)]):
            with self.assertRaisesRegex(ValueError, "her victory"):
                c.check_win(self.battle(hers), still)
        for change in ({"post.bin": b"x"}, {"observed.srm": b"x"}, {"v_100.png": b""}):
            with self.assertRaises(ValueError):
                c.check_win(self.battle(good) | change, still)
        with self.assertRaisesRegex(ValueError, "Crono's and Marle's"):
            broken = self.battle(good)
            c.check_win(broken | {"poses.tsv": broken["poses.tsv"].replace(b"\t42\t", b"\t43\t")}, still)

    def test_rejects_other_picks(self):
        still, loop, gaps = self.exchange([1], [40]), list(c.FRAMES[4:7]), list(c.DURATIONS[4:7])
        for bad in (self.exchange([1, 30, 36], gaps), self.exchange(loop, [8, 14, 21]), self.exchange([1], [40]),
                    self.exchange(loop, gaps) | {"end.bin": b"x"}, self.exchange(loop, gaps) | {"observed.srm": b"x"}):
            with self.assertRaises(ValueError):
                c.check_picked(bad, still)


if __name__ == "__main__":
    unittest.main()
