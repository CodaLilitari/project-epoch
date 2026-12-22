"""Build one private PC07 patch after the shared intent and complete-diff audits."""
import argparse

import pc07_patch_contract_v1 as contract
import validate_rom_write_intents as guard

INPUTS = ("tools/build_pc07_patch_v1.py", "tools/pc07_patch_contract_v1.py", "tools/pc07_growth_contract_v1.py",
          "tools/pc07_run_pose_write_contract_v1.py", "tools/validate_rom_write_intents.py")


def build(patch, name):
    relative = f"private/test_runs/pc07_{patch}_{name}/diagnostic.sfc"
    folder = contract.output_path(patch, relative).parent
    contract.need(not folder.exists(), "fresh build name required")
    (folder/"assembly").mkdir(parents=True)
    with contract.snapshot(patch, folder/"assembly") as images:
        manifest = contract.template(relative)
        intent = guard.validate_pc07_patch_v1_manifest(manifest)
        diff = guard.audit_pc07_patch_v1_images(manifest, images["source"], images["target"])
        contract.need(intent["status"] == "metadata-valid" and diff["status"] == "images-valid"
                      and diff["complete_diff_coverage"] is True, "both shared audits before emission")
        contract.need(not guard.APPROVED_PRODUCTION_ALLOCATIONS and not guard.APPROVED_PRODUCTION_HOOKS,
                      "production stays closed")
        inputs = INPUTS+(f"tools/pc07_patch_{patch}_v1.py",)+images["patch"].inputs+images["patch"].private
        receipt = dict(schema=contract.SCHEMA, emitted=True, manifest=manifest, source=manifest["source"],
                       target=manifest["target"], current_shared_intent=intent, current_shared_diff=diff,
                       assembler=images["assembler"],
                       inputs={path: contract.sha(contract.resolve(path).read_bytes()) for path in inputs},
                       native_execution=False, production_approval=False, evidence_level="verified-static",
                       reproduction=f"python -B tools/build_pc07_patch_v1.py {patch} {name}")
        for file, data in (("write_intents.json", contract.encoded(manifest)), ("diagnostic.sfc", images["target"]),
                           ("receipt.json", contract.encoded(receipt))):
            with (folder/file).open("xb") as out:
                out.write(data)
    print(folder.name, manifest["target"]["sha256"], diff["changed_bytes"], "bytes changed")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patch", choices=contract.NAMES)
    parser.add_argument("name", help="fresh name, used in private/test_runs/pc07_<patch>_<name>")
    options = parser.parse_args()
    build(options.patch, options.name)
