"""Offline checks of the PC07 level-up routine and its write contract. No ROM or assembler needed."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from mini65816 import Cpu
import pc07_growth_contract_v1 as contract
import schala_progression as progression
import validate_rom_write_intents as guard

# asm/pc07_growth_v1.asm as Asar 1.91 assembles it. The contract pins the same bytes.
CODE = bytes.fromhex("""
4c06504c4251ad8bb2d00eae85b2bd0000c907f0085c30f6c15cb8f7c19ba20000bf00584bd91200b009e8e8e0080090f08019bf01584b
c22129ff00790500c9e7039003a9e703990500e220a20000bf08584bd91200b009e8e8e0080090f08019bf09584bc22129ff00790900c9
63009003a96300990900e220af10584b20185118b92f00652cb004c9639002a963990b00af11584b20185118b93000652cb004c9639002
a963990c00af13584b20185118b93200652cb004c9639002a963990f00af14584b20185118b93300652cb004c9639002a963991000af15
584b20185118b93400652cb004c9639002a963990e00af16584b20185118b93500652cb004c9639002a963991100a932d90d00b003990d
005cb8f7c1c22029ff008528642cb9120029ff00aaa90000caf011300f186528c9640090f3e96400e62c80f4e22060e00e00d023a50dc9
11efd01ca50ec9efced015a944528537e220a9478539a9018530a9065c435ac25c0f314b""")
ROW = contract.growth_row()
DESIGN = progression.descriptor_from_content(progression.load_content())
RECORD = 0x5F2D  # her battle record, third in the party
RETAIL_STEP, RETAIL_RTS = 0xC1F630, 0xC1F7B8
NAME_SET, NAME_NEXT = 0xC25A43, 0x4B310F
STACK = set(range(0x6C8, 0x6D9))


def rom(address):
    for start, data in ((contract.CODE_AT, CODE), (contract.ROW_AT, ROW)):
        if start <= address < start+len(data):
            return data[address-start]
    raise AssertionError(f"read ${address:06X}, outside the routine and her row")


def step(record, risen=True):
    cpu = Cpu(rom, pc=contract.CODE_AT, a=0x12, x=0x3456, y=7)
    cpu.ram[RECORD:RECORD+80] = record
    cpu.ram[0xB285:0xB287] = RECORD.to_bytes(2, "little")
    cpu.ram[0xB28B] = 0 if risen else 0xFF
    return cpu.run(RETAIL_STEP, RETAIL_RTS), cpu


def hers(level, tabs=(0, 0, 0)):
    """A record at `level`, before that level's growth. Unrelated bytes are filled so a stray write shows."""
    record = bytearray(range(100, 180))
    before = progression.project_level(level-1, DESIGN)
    record[0], record[18] = 7, level
    record[5:7], record[9:11] = before["hp"].to_bytes(2, "little"), before["mp"].to_bytes(2, "little")
    power, speed, magic = tabs
    record[0x0D] = 10+speed
    record[0x2F:0x36] = bytes((2+power, 5, speed, 7, 9, 10+magic, 10))
    return record


class LevelUpTests(unittest.TestCase):
    def test_every_level_matches_the_design(self):
        for level in range(2, 100):
            record = hers(level)
            end, cpu = step(record)
            got = cpu.ram[RECORD:RECORD+80]
            want = progression.project_level(level, DESIGN)
            stats = [want["stats"][n] for n in ("power", "stamina", "speed", "magic", "hit", "evade", "magic_defense")]
            self.assertEqual(end, RETAIL_RTS)
            self.assertEqual((int.from_bytes(got[5:7], "little"), got[9], list(got[0x0B:0x12])),
                             (want["hp"], want["mp"], stats), level)
            changed = {i for i in range(80) if got[i] != record[i]}
            self.assertLessEqual(changed, {5, 6, 9, 10, 0x0B, 0x0C, 0x0E, 0x0F, 0x10, 0x11})
            allowed = {RECORD+i for i in (5, 6, 9, 10, *range(0x0B, 0x12))} | set(range(0x28, 0x2E)) | STACK
            self.assertLessEqual(cpu.written, allowed)
            self.assertEqual((cpu.flag["m"], cpu.flag["x"], cpu.d, cpu.dbr, cpu.s), (True, False, 0, 0x7E, 0x6D8))

    def test_tabs_and_caps(self):
        for level in range(2, 100):
            for tabs in ((9, 3, 5), (97, 60, 89)):
                _, cpu = step(hers(level, tabs))
                got = cpu.ram[RECORD:RECORD+80]
                self.assertEqual(got[0x0B], min(99, 2+tabs[0]+25*(level-1)//100))
                self.assertEqual(got[0x0E], min(99, 10+tabs[2]+105*(level-1)//100))
                self.assertEqual(got[0x0D], min(50, 10+tabs[1]))

    def test_everyone_else_keeps_the_retail_routine(self):
        for pc in range(256):
            if pc != 7:
                record = hers(20)
                record[0] = pc
                end, cpu = step(record)
                self.assertEqual((end, cpu.x, cpu.written, cpu.flag["m"]), (RETAIL_STEP, RECORD, set(), True))

    def test_no_growth_without_a_new_level(self):
        for pc in (0, 7):
            record = hers(20)
            record[0] = pc
            end, cpu = step(record, risen=False)
            self.assertEqual((end, cpu.written), (RETAIL_RTS, set()))

    def test_damaged_level_does_not_loop(self):
        record = hers(2)
        record[18] = 0
        end, cpu = step(record)
        self.assertEqual((end, cpu.ram[RECORD+0x0E]), (RETAIL_RTS, 10))


class NameTests(unittest.TestCase):
    def look_up(self, x, table, message=4):
        cpu = Cpu(rom, wide="ax", pc=contract.CODE_AT+3, x=x, d=0x200)
        cpu.ram[0x20C:0x210] = bytes((message, *table))
        return cpu.run(NAME_SET, NAME_NEXT), cpu

    def test_battle_messages_say_schala(self):
        for message in range(12):
            end, cpu = self.look_up(14, (0x11, 0xEF, 0xCE), message)
            self.assertEqual((end, cpu.a & 0xFF, cpu.flag["m"]), (NAME_SET, 6, True))
            self.assertEqual((bytes(cpu.ram[0x237:0x23A]), cpu.ram[0x230]), (b"\x44\x52\x47", 1))
            self.assertEqual(cpu.written, {0x230, 0x237, 0x238, 0x239})

    def test_all_other_names_continue_untouched(self):
        cases = [(2*pc, (0x11, 0xEF, 0xCE)) for pc in range(40) if pc != 7]
        cases += [(14, table) for table in ((0x11, 0xEF, 0xCC), (0x12, 0xEF, 0xCE), (0x11, 0xEE, 0xCE), (0, 0, 0))]
        for x, table in cases:
            end, cpu = self.look_up(x, table)
            self.assertEqual((end, cpu.x, cpu.written, cpu.flag["m"]), (NAME_NEXT, x, set(), False), (x, table))


class ContractTests(unittest.TestCase):
    """The write contract on a made-up image that has only the bytes it checks."""

    @classmethod
    def setUpClass(cls):
        image = bytearray(contract.SIZE)
        image[0x410000:0x7E0000] = b"\xFF"*(0x7E0000-0x410000)
        for header in (0xFFDC, 0x40FFDC):
            image[header:header+4] = b"\xFF\xFF\0\0"  # any checksum and its complement
        for _, start, before, _ in contract.HOOKS:
            image[start:start+len(before)//2] = bytes.fromhex(before)
        cls.source = bytes(image)
        cls.target, cls.sections = contract.derive(cls.source, CODE, ROW)
        cls.name = "private/test_runs/pc07_growth_offline/diagnostic.sfc"

    def setUp(self):
        spans = [dict(id=str(i), file_start=0x410000+16*i, bytes=16, file_end_exclusive=0x410010+16*i) for i in range(215)]
        parent = dict(manifest=dict(named_allocation_provenance=dict(
            occupied_spans=spans[:210], new_allocations=spans[210:], all_disjoint=True, FF_alone_is_authority=False,
            inherited_expanded_fill=dict(contract.FILL))))
        self.parent = parent
        contract._ACTIVE = dict(source=self.source, target=self.target, sections=self.sections,
                                reservation=contract.reserve(parent), assembler=None)
        self.addCleanup(setattr, contract, "_ACTIVE", None)

    def test_pins(self):
        self.assertEqual(dict(bytes=len(CODE), sha256=contract.sha(CODE)), contract.CODE)
        source = (ROOT/contract.ASM["path"]).read_bytes()
        self.assertEqual((len(source), contract.sha(source)), (contract.ASM["bytes"], contract.ASM["sha256"]))
        self.assertEqual(ROW, progression.encode_descriptor(DESIGN)[0x18:0x2F])

    def test_audits_accept_only_the_exact_change(self):
        manifest = contract.template(self.name)
        self.assertEqual(guard.validate_pc07_growth_v1_manifest(manifest)["status"], "metadata-valid")
        result = guard.audit_pc07_growth_v1_images(manifest, self.source, self.target)
        self.assertTrue(result["complete_diff_coverage"] and result["inverse_restores_parent"])
        self.assertFalse(result["production_approval"] or manifest["production_approval"])
        for offset in (0x0C25C2, 0x01F630, contract.CODE_AT-1, contract.ROW_AT+23, 0x24F050):
            broken = bytearray(self.target)
            broken[offset] ^= 1
            with self.assertRaises(ValueError):
                guard.audit_pc07_growth_v1_images(manifest, self.source, bytes(broken))
        for change in (dict(production_approval=True), dict(output=contract.SOURCE["path"]),
                       dict(evidence_level="verified-runtime")):
            with self.assertRaises(ValueError):
                guard.audit_pc07_growth_v1_images(manifest | change, self.source, self.target)

    def test_rejects_wrong_preimages_and_overlaps(self):
        for start in (0x01F626, 0x01F9B1, 0x025A2E, contract.CODE_AT+5, contract.ROW_AT+0x40):
            broken = bytearray(self.source)
            broken[start] ^= 1
            with self.assertRaises(ValueError):
                contract.derive(bytes(broken), CODE, ROW)
        spans = self.parent["manifest"]["named_allocation_provenance"]["occupied_spans"]
        spans[0] = dict(id="squatter", file_start=contract.ROW_AT+8, bytes=4, file_end_exclusive=contract.ROW_AT+12)
        with self.assertRaisesRegex(ValueError, "overlaps squatter"):
            contract.reserve(self.parent)
        for name in ("private/test_runs/pc07_prism_p2/diagnostic.sfc", "tools/diagnostic.sfc", "../diagnostic.sfc"):
            with self.assertRaises(ValueError):
                contract.output_path(name)


if __name__ == "__main__":
    unittest.main()
