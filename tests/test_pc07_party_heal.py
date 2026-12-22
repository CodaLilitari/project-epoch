"""Offline checks of party-wide healing for PC07: the assembled routine and the session verifier. No ROM needed."""
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from mini65816 import Cpu
import pc07_party_heal as heal
import pc07_patch_contract_v1 as contract

PATCH = contract.load("party_heal")
AT = PATCH.allocations[0][1]
# asm/pc07_party_heal_v1.asm as Asar 1.91 assembles it.
CODE = bytes.fromhex("""4c06594c1859202e59d01c4bf41559f408805c1c8dc2800f202e59d00ae220b90900990700c220a90000
5c448dc2a03028b9000029ff00c9070060""")
RETAIL_HP, RETAIL_RTS, RETAIL_RTL = 0xC28D1C, 0xC28D44, 0xC28009
# A stand-in for the retail HP routine: lda $0005,y / inc / sta $0003,y / rts.
STAND_IN = bytes.fromhex("b905001a99030060")


def rom(address):
    if AT <= address < AT+len(CODE):
        return CODE[address-AT]
    if RETAIL_HP <= address < RETAIL_HP+len(STAND_IN):
        return STAND_IN[address-RETAIL_HP]
    if address == RETAIL_RTL:
        return 0x6B
    raise AssertionError(f"read ${address:06X}, outside the routine")


def run(entry, first):
    cpu = Cpu(rom, wide="ax", pc=AT+entry, a=0x2830, x=0x1234, y=0x2830, d=0x400)
    cpu.ram[0x2830:0x2880] = bytes((first, *range(101, 180)))
    cpu.ram[0x2835:0x2837] = (780).to_bytes(2, "little")
    cpu.run(RETAIL_RTS)
    return cpu


class RoutineTests(unittest.TestCase):
    def test_restores_her_record(self):
        for entry, field, value in ((0, 0x2833, (781).to_bytes(2, "little")), (3, 0x2837, bytes((109,)))):
            cpu = run(entry, 7)
            self.assertEqual(cpu.ram[field:field+len(value)], value)
            self.assertEqual({at for at in cpu.written if at > 0x700}, set(range(field, field+len(value))))
            self.assertEqual((cpu.a, cpu.x, cpu.s, cpu.d, cpu.dbr), (0, 0x1234, 0x6D8, 0x400, 0x7E))
            self.assertEqual((cpu.flag["m"], cpu.flag["x"], cpu.flag["z"]), (False, False, True))

    def test_leaves_anything_else_alone(self):
        for first in (n for n in range(256) if n != 7):
            for entry in (0, 3):
                cpu = run(entry, first)
                self.assertFalse(any(at > 0x700 for at in cpu.written), (first, entry))
                self.assertEqual((cpu.a, cpu.s), (0, 0x6D8))

    def test_code_matches_the_pin(self):
        self.assertEqual(dict(bytes=len(CODE), sha256=contract.sha(CODE)), PATCH.code)
        self.assertEqual([new for _, _, _, new in PATCH.edits],
                         [(b"\x5c"+(AT+entry).to_bytes(3, "little")).hex() for entry in (0, 3)])


def record(pc, hp, most, earring=0x9F):
    r = bytearray(range(80))
    r[0], r[0x2A], r[9] = pc, earring, 90+pc
    r[3:5], r[5:7], r[7:9] = hp.to_bytes(2, "little"), most.to_bytes(2, "little"), b"\0\0"
    return bytes(r)


class RuleTests(unittest.TestCase):
    def test_earrings(self):
        for earring, most, hp in ((0x9F, 780, 780), (0xA0, 780, 975), (0xA1, 780, 999), (0xA1, 501, 751), (0xA0, 3, 3)):
            r = heal.restored(record(7, 1, most, earring))
            self.assertEqual((heal.number(r, 3), r[7]), (hp, 97))
            self.assertEqual([i for i in range(80) if i not in (3, 4, 7) and r[i] != record(7, 1, most, earring)[i]], [])


class SessionTests(unittest.TestCase):
    """The verifier on made-up sessions."""

    def setUp(self):
        self.stored = [record(pc, 1, 500+pc) for pc in range(8)]
        patcher = mock.patch.object(heal, "envelope", lambda image: mock.Mock(character_record=self.stored[7]))
        patcher.start()
        self.addCleanup(patcher.stop)

    def files(self, name):
        boot = bytearray(0x2000)
        boot[0x200:0x430], boot[0x430:0x480] = b"".join(self.stored[:7]), bytes(range(80))
        bag = bytearray(512)
        bag[heal.SHELTER_SLOT], bag[256+heal.SHELTER_SLOT] = heal.SHELTER_ID, 12
        rest = bytes(boot[0x430:0x480])+bytes(15)
        after = [heal.restored(r) if i in heal.CASES[name].healed else r for i, r in enumerate(self.stored)]
        events = ["before", "hp", "hp done=0", "mp", "mp done=0", "after"]
        if name == "shelter":
            events = ["before", "healed", "after"]
        trace = "poll\tevent\tresult\tmap\thp\tmp\n"+"".join(
            "1\t{0}\t{2}\t01d0\t\t\n".format(*event.partition("=")) for event in events)
        left = bytearray(bag)
        left[256+heal.SHELTER_SLOT] -= name == "shelter"
        return {"boot.srm": bytes(boot), "before.bin": b"".join(self.stored)+rest+bytes(bag),
                "after.bin": b"".join(after)+rest+bytes(left), "events.tsv": trace.encode(),
                "before.png": b"\x89PNG", "after.png": b"\x89PNG"}

    def test_accepts_the_expected_sessions(self):
        for name in heal.CASES:
            detail = heal.check(name, self.files(name))
            self.assertEqual(detail["schala_hp"], 1 if name == "control" else 507)

    def test_rejects_wrong_sessions(self):
        for name in heal.CASES:
            for where, offset in (("after.bin", 3), ("after.bin", 0x233), ("after.bin", 0x245), ("after.bin", 650),
                                  ("after.bin", 725), ("after.bin", 735), ("after.bin", 735+267), ("before.bin", 0x12)):
                files = self.files(name)
                broken = bytearray(files[where])
                broken[offset] ^= 1
                with self.assertRaises(ValueError, msg=(name, where, offset)):
                    heal.check(name, files | {where: bytes(broken)})
            files = self.files(name)
            lines = files["events.tsv"].splitlines(keepends=True)
            for events in (lines[:-1], lines+lines[-1:], [lines[0], *lines[:0:-1]]):
                with self.assertRaises(ValueError):
                    heal.check(name, files | {"events.tsv": b"".join(events)})
            with self.assertRaises(ValueError):
                heal.check(name, files | {"after.png": b""})


if __name__ == "__main__":
    unittest.main()
