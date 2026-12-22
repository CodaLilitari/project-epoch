"""Schala's victory: a turn through the four facings, then a signature pose. See docs/pc07_victory_v1.md.

New frames are drawn over her installed sprite, so their pixels stay in pinned private files. This module
packs them into 16x16 pieces and binds them to animation $0A, eight frames and eight durations.
`victory` is the pose Andrei chose. `victory_curtsy` is kept as an alternate.
"""
import json
import struct

import native_pc07_pose_codec_v1 as codec
from pc07_patch_contract_v1 import SIZE, Patch, need, read_pin

FIRST_FRAME, RECORDS_AT = 35, 0x421578  # her assembly records run from $421000, 40 bytes each
FIRST_TILE, TILES_AT = 0x18E, 0x4231C0  # tile numbers count 32-byte tiles from $420000
PRIMARY, TIMING, STRIDE, VICTORY = 0x424000, 0x425100, 0x404, 0x28
END = 0xFF
FACINGS = 4  # up, down, left, right. Idle frame N faces direction N.
TURN = (1, 3, 0, 2)  # down, right, up, left


def art(pin):
    drawn = json.loads(read_pin(pin))["frames"]
    return {name: [["0123456789ABC".index(c) for c in row] for row in rows] for name, rows in drawn.items()}


def pack(drawn):
    """Assembly records and tiles for the new frames. Tile 0 is blank."""
    tiles, records = [], []
    for rows in drawn.values():
        need(len(rows) == 48 and all(len(r) == 48 for r in rows), "48x48 canvas")
        pieces, words, spots = codec.four_piece_cover(rows), [0]*16, []
        need(pieces, "four 16x16 pieces")
        for p in range(4):
            x, y = pieces[p] if p < len(pieces) else (0, 0)
            spots += [x-16, y-40]
            for tile, at in zip(codec.piece_tiles(rows, pieces[p:p+1]), (2*p, 2*p+1, 8+2*p, 9+2*p)):
                if any(tile):
                    if tile not in tiles:
                        tiles.append(tile)
                    words[at] = FIRST_TILE+tiles.index(tile)
        records.append(struct.pack("<16H8b", *words, *spots))
    return b"".join(records), b"".join(map(codec.encode_tile, tiles))


def animation(frames, durations):
    """Eight frame numbers and eight durations. Names stand for new frames, in order of appearance."""
    names = tuple(dict.fromkeys(f for f in frames if type(f) is str))
    need(len(frames) == len(durations) == 7 and all(0 < d < 256 for d in durations), "seven steps and an end")
    numbers = [FIRST_FRAME+names.index(f) if f in names else f for f in frames]
    return names, bytes((*numbers, END)), bytes((*durations, 0))


def victory(name, pin, frames, durations, records, tiles):
    names, numbers, timing = animation(frames, durations)
    count = len(names)
    return Patch(
        name=name,
        source=dict(path="private/test_runs/pc07_party_heal_h1/diagnostic.sfc", bytes=SIZE,
                    sha256="0acf40514f9170629611c05d8f3322be28e0b79ecf3964fb8f7bc10daf389fcd"),
        receipt=dict(path="private/test_runs/pc07_party_heal_h1/receipt.json", bytes=43246,
                     sha256="6e4ebf9a6bc331af44ea405d76665ee94cef47c6560337bd1280eaa28f1f3e0d"),
        spans=218,
        allocations=(("pc07-victory-records", RECORDS_AT, 40*count), ("pc07-victory-tiles", TILES_AT, 0x640)),
        edits=tuple((f"pc07-primary-0a-facing{f}", PRIMARY+f*STRIDE+VICTORY, bytes((f, END, 0, 0)*2).hex(), numbers.hex())
                    for f in range(FACINGS))+(("pc07-timing-0a", TIMING+VICTORY, "0500000005000000", timing.hex()),),
        data=(("pc07-victory-records", records, lambda: pack(art(pin))[0]),
              ("pc07-victory-tiles", tiles, lambda: pack(art(pin))[1])),
        inputs=("tools/pc07_patch_victory_v1.py", "tools/native_pc07_pose_codec_v1.py"),
        private=(pin["path"],),
        scope="Animation $0A of PC07 in all four facings, with new frames in new space. Every installed frame, "
              "tile, palette and other animation is unchanged.",
    )


PATCH = victory(  # turn, hands together, eyes closed
    "victory", dict(path="private/research/victory_v1/art/heart.json", bytes=2792,
                    sha256="7eafdda94785ff8931eeb694d55386494323346f98d32a2ddc48cfb3bc57c7a6"),
    (*TURN, 1, 30, "smile"), (8, 8, 8, 8, 8, 14, 20),
    records="a16f8b7ca419e56944ffda9ae9c8e4dfdfcaf4210108ae10452d33dc8cc56a45",
    tiles="c7ca1e21cd9623fa32cecbf54fa148e9788981e1acde81e433f57d5b2e4cb5f2")
