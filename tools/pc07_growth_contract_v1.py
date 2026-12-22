"""Level-ups for PC07 as a guarded private derivative of p2. No production admission.

Two named allocations, three exact code sites and the header checksum. The parent image, its
receipt, the source, the assembler and the assembled bytes are all pinned. See
docs/pc07_level_up_v1.md.
"""
from contextlib import contextmanager
from copy import deepcopy
import json
import os
import re
import subprocess

from pc07_run_pose_write_contract_v1 import NPC_SPANS, SIZE, encoded, need, read_pin, resolve, sha
import schala_progression as progression

SCHEMA = "project-epoch-private-pc07-growth-v1"
SOURCE = dict(path="private/test_runs/pc07_prism_p2/diagnostic.sfc", bytes=SIZE,
              sha256="9ae413f65c657aec1c1b0a18f72dc9849c873cbed712f904d5d25d9907b7f8ab")
PARENT = dict(path="private/test_runs/pc07_prism_p2/receipt.json", bytes=48390,
              sha256="44d177a52abc55a268583756088d388345ea7e90b3dd6771582d9f3f2b91f030")
ASM = dict(path="asm/pc07_growth_v1.asm", bytes=3516, sha256="c6b02ea5a1db201f2e8081b17e3f1119e511a70d3ed5f515bf5a83cdfdb67201")
CODE = dict(bytes=366, sha256="fb06f9741bc93a5975e86a3c8ed2d237cd49771edd73c8334b97ab7fa73dcde7")
ROW_SHA = "7537779d7d8fe80552316f95a668de09902397402970094e69db368c61072537"
# Both assemble this source, and the six earlier Dream and Prism modules, to the same bytes.
ASSEMBLERS = {
    "nt": dict(path="private/tools/asar-1.91/asar.exe", bytes=501248,
               sha256="ecb04bce4a9a5a3b4dab4c9fafdc7875f30763fec15dec640b9cac11e11496e8"),
    "posix": dict(path="private/research/level_up_v1/bin/asar-1.91-linux-x64", bytes=1646784,
                  sha256="b405776b1f19c3f1c71dfb14d6f13a2079f94464bfe32c0373d416ad263c4b5f"),
}
CODE_AT, ROW_AT = 0x4B5000, 0x4B5800
ALLOCATIONS = (("pc07-growth-code", CODE_AT, 0x800), ("pc07-growth-row", ROW_AT, 0x100))
HOOKS = (  # name, file offset, bytes in p2, new bytes
    ("level-step", 0x01F626, "ad8bb2c900", "5c00504bea"),
    ("retail-xp-path", 0x01F9B1, "5c03314bea", "ad01af3029"),  # p2's XP gate gives way to the retail bytes
    ("battler-name", 0x025A2E, "5c0f314b", "5c03504b"),
)
FILL = dict(start=0x410000, end=0x7E0000, fill=255)
_ACTIVE = None


def growth_row():
    """Four HP brackets, four MP brackets and seven stat rates. The rest of the design stays out."""
    design = progression.descriptor_from_content(progression.load_content())
    row = bytes((*design.hp_growth, *design.mp_growth, *design.stat_growth))
    need(len(row) == 23 and sha(row) == ROW_SHA, "authored growth row")
    return row


def output_path(relative):
    need(type(relative) is str and re.fullmatch(r"private/test_runs/pc07_growth_[a-z0-9_]+/diagnostic\.sfc", relative),
         "fresh private growth destination required")
    return resolve(relative)


def reserve(parent):
    old = parent["manifest"]["named_allocation_provenance"]
    occupied = old["occupied_spans"]+old["new_allocations"]
    need(len(occupied) == 215 and old["all_disjoint"] is True and old["FF_alone_is_authority"] is False
         and old["inherited_expanded_fill"] == FILL, "parent allocation census")
    new = []
    for name, start, size in ALLOCATIONS:
        end = start+size
        need(FILL["start"] <= start < end <= FILL["end"], "expansion bounds")
        for row in occupied+new:
            a, b = row["file_start"], row["file_end_exclusive"]
            need(0 <= a < b <= SIZE and b-a == row["bytes"] and (end <= a or b <= start), f"{name} overlaps {row['id']}")
        new.append(dict(id=name, file_start=start, bytes=size, file_end_exclusive=end))
    return dict(occupied_spans=occupied, occupied_spans_checked=len(occupied), new_allocations=new,
                inherited_expanded_fill=FILL, all_disjoint=True, FF_alone_is_authority=False, production_approval=False)


def assemble(directory):
    tool = ASSEMBLERS[os.name]
    read_pin(tool)
    raw = read_pin(ASM)
    source, out = directory/"growth.asm", directory/"growth.bin"
    need(not source.exists() and not out.exists(), "fresh assembly")
    source.write_bytes(f"arch 65816\nnorom\norg $000000\nbase ${CODE_AT:06X}\n".encode()+raw)
    out.write_bytes(b"")
    run = subprocess.run([str(resolve(tool["path"])), "--no-title-check", "--fix-checksum=off", str(source), str(out)],
                         cwd=directory, capture_output=True, timeout=30,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    need(run.returncode == 0, (run.stdout+run.stderr).decode(errors="replace"))
    code = out.read_bytes()
    need(dict(bytes=len(code), sha256=sha(code)) == CODE, "assembled bytes")
    return code, tool


def derive(source, code, row):
    need(len(source) == SIZE and source[:0x10000] == source[0x400000:0x410000], "source extent or mirror")
    target, sections = bytearray(source), []

    def put(name, start, before, after):
        need(len(before) == len(after) and source[start:start+len(before)] == before, f"{name} preimage")
        target[start:start+len(after)] = after
        sections.append((name, start, len(after)))

    for name, start, before, after in HOOKS:
        put(name, start, bytes.fromhex(before), bytes.fromhex(after))
    for (name, start, size), data in zip(ALLOCATIONS, (code, row)):
        need(len(data) <= size and source[start:start+size] == b"\xff"*size, f"{name} reservation")
        put(name, start, b"\xff"*len(data), data)
    checksum = sum(target) & 0xFFFF
    pair = (checksum ^ 0xFFFF).to_bytes(2, "little")+checksum.to_bytes(2, "little")
    for name, start in (("checksum-primary", 0xFFDC), ("checksum-mirror", 0x40FFDC)):
        put(name, start, source[start:start+4], pair)
    need(sum(target) & 0xFFFF == checksum and target[:0x10000] == target[0x400000:0x410000], "checksum or mirror")
    return bytes(target), sorted(sections, key=lambda s: s[1])


@contextmanager
def snapshot(directory):
    global _ACTIVE
    need(_ACTIVE is None, "nested snapshot")
    source, parent = read_pin(SOURCE), json.loads(read_pin(PARENT))
    need(parent["emitted"] is True and parent["target"] == {k: SOURCE[k] for k in ("bytes", "sha256")}
         and parent["manifest"]["output"] == SOURCE["path"]
         and parent["current_shared_intent"]["status"] == "metadata-valid"
         and parent["current_shared_diff"]["status"] == "images-valid"
         and parent["current_shared_diff"]["complete_diff_coverage"] is True, "accepted parent receipt")
    reservation = reserve(parent)
    code, tool = assemble(directory)
    target, sections = derive(source, code, growth_row())
    _ACTIVE = dict(source=source, target=target, sections=sections, reservation=reservation, assembler=tool)
    try:
        yield _ACTIVE
    finally:
        _ACTIVE = None


def template(relative):
    output_path(relative)
    need(_ACTIVE is not None, "current snapshot required")
    s = _ACTIVE
    return deepcopy(dict(
        schema=SCHEMA, output=relative, source=SOURCE, accepted_parent_receipt=PARENT,
        target=dict(bytes=SIZE, sha256=sha(s["target"])),
        sections=[dict(id=name, file_start=a, bytes=n, preimage_sha256=sha(s["source"][a:a+n]),
                       target_sha256=sha(s["target"][a:a+n])) for name, a, n in s["sections"]],
        named_allocation_provenance=s["reservation"], assembly_input=ASM, assembled=CODE,
        growth_row=dict(bytes=23, sha256=ROW_SHA, source="assets/source/schala/v0/content/schala_progression_v0.json"),
        scope="PC07 level-ups in battle and her name in battle messages. Equipment, Tech rows, saves and "
              "the original seven characters' growth are unchanged.",
        native_execution=False, production_approval=False, evidence_level="verified-static"))


def validate_manifest(manifest):
    need(type(manifest) is dict and encoded(manifest) == encoded(template(manifest.get("output"))), "fixed growth manifest")
    return dict(schema=SCHEMA, status="metadata-valid", sha256=sha(encoded(manifest)), production_approval=False)


def audit_images(manifest, source, target):
    validate_manifest(manifest)
    s = _ACTIVE
    need(type(source) is bytes and type(target) is bytes and source == s["source"] and target == s["target"], "exact pair")
    inverse, cursor, changed = bytearray(target), 0, 0
    for row in manifest["sections"]:
        a, b = row["file_start"], row["file_start"]+row["bytes"]
        need(cursor <= a < b <= SIZE and source[cursor:a] == target[cursor:a], "undeclared or overlapping change")
        changed += sum(x != y for x, y in zip(source[a:b], target[a:b]))
        inverse[a:b] = source[a:b]
        cursor = b
    need(source[cursor:] == target[cursor:] and bytes(inverse) == source, "complete inverse")
    for name, a, b in NPC_SPANS:
        need(source[a:b] == target[a:b], name)
    for name, a, b in (("retail tables and assets", 0x30000, 0x400000), ("earlier expansion", 0x410000, CODE_AT),
                       ("later expansion", ROW_AT+0x100, SIZE)):
        need(source[a:b] == target[a:b], name)
    return dict(schema=SCHEMA, status="images-valid", complete_diff_coverage=True, changed_bytes=changed,
                declared_sections=len(manifest["sections"]), inverse_restores_parent=True,
                npc_spans_unchanged=len(NPC_SPANS), retail_growth_tables_unchanged=True,
                native_execution=False, production_approval=False)
