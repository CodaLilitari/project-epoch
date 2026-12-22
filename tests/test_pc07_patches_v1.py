"""Offline checks of the shared contract for small PC07 patches, run on every patch. No ROM or assembler needed."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import pc07_patch_contract_v1 as contract
import validate_rom_write_intents as guard


class PatchTests(unittest.TestCase):
    """Each patch on a made-up image that has only the bytes it checks."""

    def activate(self, name):
        patch = contract.load(name)
        image = bytearray(contract.SIZE)
        image[0x410000:0x7E0000] = b"\xFF"*(0x7E0000-0x410000)
        for _, at in contract.CHECKSUMS:
            image[at:at+4] = b"\xFF\xFF\0\0"  # any checksum and its complement
        for _, start, before, _ in patch.edits:
            image[start:start+len(before)//2] = bytes.fromhex(before)
        # The real anchors are retail bytes. Pin whatever this image holds there instead.
        patch = replace(patch, anchors=tuple((n, a, size, contract.sha(image[a:a+size])) for n, a, size, _ in patch.anchors))
        contents = {allocation: bytes(range(1, 1+min(size, 200))) for allocation, _, size in patch.allocations}
        source = bytes(image)
        target, sections = contract.derive(patch, source, contents)
        spans = [dict(id=str(i), file_start=0x700000+16*i, bytes=16, file_end_exclusive=0x700010+16*i)
                 for i in range(patch.spans)]
        parent = dict(manifest=dict(named_allocation_provenance=dict(
            occupied_spans=spans[:-1], new_allocations=spans[-1:], all_disjoint=True, FF_alone_is_authority=False,
            inherited_expanded_fill=dict(contract.FILL))))
        contract._ACTIVE = dict(patch=patch, source=source, target=target, sections=sections,
                                reservation=contract.reserve(patch, parent), assembler=None)
        self.addCleanup(setattr, contract, "_ACTIVE", None)
        return patch, source, target, parent, contents

    def each(self):
        for name in contract.NAMES:
            with self.subTest(patch=name):
                contract._ACTIVE = None
                yield (*self.activate(name), f"private/test_runs/pc07_{name}_offline/diagnostic.sfc")

    def test_pinned_sources(self):
        for name in contract.NAMES:
            patch = contract.load(name)
            if patch.asm:
                raw = (ROOT/patch.asm["path"]).read_bytes()
                self.assertEqual((len(raw), contract.sha(raw)), (patch.asm["bytes"], patch.asm["sha256"]), name)
            if all((ROOT/path).is_file() for path in patch.private):  # the drawings are not in Git
                for allocation, wanted, make in patch.data:
                    self.assertEqual(contract.sha(make()), wanted, allocation)
            self.assertTrue(all((ROOT/path).is_file() for path in patch.inputs))

    def test_audits_accept_only_the_exact_change(self):
        for patch, source, target, _, _, output in self.each():
            manifest = contract.template(output)
            self.assertEqual(guard.validate_pc07_patch_v1_manifest(manifest)["status"], "metadata-valid")
            result = guard.audit_pc07_patch_v1_images(manifest, source, target)
            self.assertTrue(result["complete_diff_coverage"] and result["inverse_restores_parent"])
            self.assertFalse(result["production_approval"] or manifest["production_approval"])
            for offset in (0x0C25C2, 0x24F050, patch.edits[0][1]-1, patch.allocations[0][1]-1, 0x7DFFFF):
                broken = bytearray(target)
                broken[offset] ^= 1
                with self.assertRaises(ValueError):
                    guard.audit_pc07_patch_v1_images(manifest, source, bytes(broken))
            for change in (dict(production_approval=True), dict(output=patch.source["path"]), dict(patch="other"),
                           dict(evidence_level="verified-runtime")):
                with self.assertRaises(ValueError):
                    guard.audit_pc07_patch_v1_images(manifest | change, source, target)

    def test_rejects_wrong_preimages_anchors_and_overlaps(self):
        for patch, source, _, parent, contents, _ in self.each():
            starts = [start for _, start, _, _ in patch.edits]+[at for _, at, _, _ in patch.anchors]
            for start in starts+[start for _, start, _ in patch.allocations]:
                broken = bytearray(source)
                broken[start] ^= 1
                with self.assertRaises(ValueError):
                    contract.derive(patch, bytes(broken), contents)
            _, start, _ = patch.allocations[0]
            spans = parent["manifest"]["named_allocation_provenance"]["occupied_spans"]
            spans[0] = dict(id="squatter", file_start=start+8, bytes=4, file_end_exclusive=start+12)
            with self.assertRaisesRegex(ValueError, "overlaps squatter"):
                contract.reserve(patch, parent)
            for path in (patch.source["path"], "tools/diagnostic.sfc", "../diagnostic.sfc"):
                with self.assertRaises(ValueError):
                    contract.output_path(patch.name, path)

    def test_unknown_patch(self):
        for name in ("growth", "", "party_heal_v1"):
            with self.assertRaises(ValueError):
                contract.load(name)


if __name__ == "__main__":
    unittest.main()
