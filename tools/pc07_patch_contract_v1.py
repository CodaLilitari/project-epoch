"""Small guarded patches for the private PC07 builds, each derived from the one before. No production admission.

A patch names its pinned parent and receipt, its allocations, every byte it replaces and the bytes its
code relies on. This module assembles it, derives the target and checks the complete difference. Patches
live in `pc07_patch_<name>_v1.py`, and `build_pc07_patch_v1.py` writes the result.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from importlib import import_module
import json
import os
import re
import subprocess

from pc07_growth_contract_v1 import ASSEMBLERS, FILL
from pc07_run_pose_write_contract_v1 import NPC_SPANS, SIZE, encoded, need, read_pin, resolve, sha

SCHEMA = "project-epoch-private-pc07-patch-v1"
NAMES = ("party_heal", "victory", "victory_curtsy", "menus")
CHECKSUMS = (("checksum-primary", 0xFFDC), ("checksum-mirror", 0x40FFDC))
_ACTIVE = None


@dataclass(frozen=True)
class Patch:
    name: str
    source: dict        # the parent image: path, bytes, sha256
    receipt: dict       # the receipt that emitted it
    spans: int          # named allocations the parent's census lists
    allocations: tuple  # (name, file offset, size), new space in the expansion
    edits: tuple        # (name, file offset, old hex, new hex), exact replacements
    scope: str
    anchors: tuple = ()  # (name, file offset, length, sha256), bytes the patch relies on and leaves alone
    asm: dict = None    # pinned source assembled into the first allocation
    code: dict = None   # its assembled size and hash
    data: tuple = ()    # (allocation name, sha256, function returning the bytes)
    inputs: tuple = ()  # tracked files that define the patch
    private: tuple = ()  # pinned private files that `data` reads


def load(name):
    need(name in NAMES, "unknown patch")
    patch = import_module(f"pc07_patch_{name}_v1").PATCH
    need(type(patch) is Patch and patch.name == name, "patch definition")
    return patch


def output_path(name, relative):
    need(type(relative) is str
         and re.fullmatch(rf"private/test_runs/pc07_{name}_[a-z0-9_]+/diagnostic\.sfc", relative) is not None,
         "fresh private destination required")
    return resolve(relative)


def reserve(patch, parent):
    old = parent["manifest"]["named_allocation_provenance"]
    occupied = old["occupied_spans"]+old["new_allocations"]
    need(len(occupied) == patch.spans and old["all_disjoint"] is True and old["FF_alone_is_authority"] is False
         and old["inherited_expanded_fill"] == FILL, "parent allocation census")
    new = []
    for name, start, size in patch.allocations:
        end = start+size
        need(FILL["start"] <= start < end <= FILL["end"], "expansion bounds")
        for row in occupied+new:
            a, b = row["file_start"], row["file_end_exclusive"]
            need(0 <= a < b <= SIZE and b-a == row["bytes"] and (end <= a or b <= start), f"{name} overlaps {row['id']}")
        new.append(dict(id=name, file_start=start, bytes=size, file_end_exclusive=end))
    return dict(occupied_spans=occupied, occupied_spans_checked=len(occupied), new_allocations=new,
                inherited_expanded_fill=FILL, all_disjoint=True, FF_alone_is_authority=False, production_approval=False)


def assemble(patch, directory):
    tool = ASSEMBLERS[os.name]
    read_pin(tool)
    raw = read_pin(patch.asm)
    source, out = directory/"patch.asm", directory/"patch.bin"
    need(not source.exists() and not out.exists(), "fresh assembly")
    source.write_bytes(f"arch 65816\nnorom\norg $000000\nbase ${patch.allocations[0][1]:06X}\n".encode()+raw)
    out.write_bytes(b"")
    run = subprocess.run([str(resolve(tool["path"])), "--no-title-check", "--fix-checksum=off", str(source), str(out)],
                         cwd=directory, capture_output=True, timeout=30,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    need(run.returncode == 0, (run.stdout+run.stderr).decode(errors="replace"))
    code = out.read_bytes()
    need(dict(bytes=len(code), sha256=sha(code)) == patch.code, "assembled bytes")
    return code, tool


def derive(patch, source, contents):
    """The target image and every section that differs. `contents` maps allocation names to bytes."""
    need(len(source) == SIZE and source[:0x10000] == source[0x400000:0x410000], "source extent or mirror")
    for name, start, length, wanted in patch.anchors:
        need(sha(source[start:start+length]) == wanted, f"{name} anchor")
    target, sections = bytearray(source), []

    def put(name, start, before, after):
        need(len(before) == len(after) and source[start:start+len(before)] == before, f"{name} preimage")
        target[start:start+len(after)] = after
        sections.append((name, start, len(after)))

    for name, start, before, after in patch.edits:
        put(name, start, bytes.fromhex(before), bytes.fromhex(after))
    need(set(contents) == {name for name, _, _ in patch.allocations}, "allocation contents")
    for name, start, size in patch.allocations:
        data = contents[name]
        need(0 < len(data) <= size and source[start:start+size] == b"\xff"*size, f"{name} reservation")
        put(name, start, b"\xff"*len(data), data)
    checksum = sum(target) & 0xFFFF
    pair = (checksum ^ 0xFFFF).to_bytes(2, "little")+checksum.to_bytes(2, "little")
    for name, start in CHECKSUMS:
        put(name, start, source[start:start+4], pair)
    need(sum(target) & 0xFFFF == checksum and target[:0x10000] == target[0x400000:0x410000], "checksum or mirror")
    return bytes(target), sorted(sections, key=lambda s: s[1])


@contextmanager
def snapshot(name, directory):
    global _ACTIVE
    need(_ACTIVE is None, "nested snapshot")
    patch = load(name)
    source, parent = read_pin(patch.source), json.loads(read_pin(patch.receipt))
    need(parent["emitted"] is True and parent["target"] == {k: patch.source[k] for k in ("bytes", "sha256")}
         and parent["manifest"]["output"] == patch.source["path"]
         and parent["current_shared_intent"]["status"] == "metadata-valid"
         and parent["current_shared_diff"]["status"] == "images-valid"
         and parent["current_shared_diff"]["complete_diff_coverage"] is True, "accepted parent receipt")
    reservation, contents, tool = reserve(patch, parent), {}, None
    if patch.asm:
        contents[patch.allocations[0][0]], tool = assemble(patch, directory)
    for allocation, wanted, make in patch.data:
        contents[allocation] = make()
        need(sha(contents[allocation]) == wanted, f"{allocation} contents")
    target, sections = derive(patch, source, contents)
    _ACTIVE = dict(patch=patch, source=source, target=target, sections=sections, reservation=reservation, assembler=tool)
    try:
        yield _ACTIVE
    finally:
        _ACTIVE = None


def template(relative):
    need(_ACTIVE is not None, "current snapshot required")
    s, patch = _ACTIVE, _ACTIVE["patch"]
    output_path(patch.name, relative)
    return deepcopy(dict(
        schema=SCHEMA, patch=patch.name, output=relative, source=patch.source, accepted_parent_receipt=patch.receipt,
        target=dict(bytes=SIZE, sha256=sha(s["target"])),
        sections=[dict(id=name, file_start=a, bytes=n, preimage_sha256=sha(s["source"][a:a+n]),
                       target_sha256=sha(s["target"][a:a+n])) for name, a, n in s["sections"]],
        anchors=[dict(id=name, file_start=a, bytes=n, sha256=h) for name, a, n, h in patch.anchors],
        named_allocation_provenance=s["reservation"], assembly_input=patch.asm, assembled=patch.code,
        data=[dict(id=name, sha256=h) for name, h, _ in patch.data], scope=patch.scope,
        native_execution=False, production_approval=False, evidence_level="verified-static"))


def validate_manifest(manifest):
    need(type(manifest) is dict and encoded(manifest) == encoded(template(manifest.get("output"))), "fixed patch manifest")
    return dict(schema=SCHEMA, patch=manifest["patch"], status="metadata-valid", sha256=sha(encoded(manifest)),
                production_approval=False)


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
    need(source[0x30000:0x400000] == target[0x30000:0x400000], "retail tables and assets")
    return dict(schema=SCHEMA, patch=manifest["patch"], status="images-valid", complete_diff_coverage=True,
                changed_bytes=changed, declared_sections=len(manifest["sections"]), inverse_restores_parent=True,
                npc_spans_unchanged=len(NPC_SPANS), retail_tables_unchanged=True, native_execution=False,
                production_approval=False)
