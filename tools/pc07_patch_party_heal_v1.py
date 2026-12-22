"""Healing events restore PC07 too. See docs/pc07_party_heal_v1.md."""
from pc07_patch_contract_v1 import SIZE, Patch

PATCH = Patch(
    name="party_heal",
    source=dict(path="private/test_runs/pc07_growth_g1/diagnostic.sfc", bytes=SIZE,
                sha256="8e7b75f9847d360ec28c840807a3089fd4da2bd2e5e8c75f60fb53160691994d"),
    receipt=dict(path="private/test_runs/pc07_growth_g1/receipt.json", bytes=43456,
                 sha256="58520da1366bb2be0a019c4edfd275dc86cc01219299094e4a18aacc261a6749"),
    spans=217,
    allocations=(("pc07-party-heal-code", 0x4B5900, 0x100),),
    edits=(  # the last four bytes of each loop: lda #$0000, rts
        ("party-hp-tail", 0x028D18, "a9000060", "5c00594b"),
        ("party-mp-tail", 0x028D5F, "a9000060", "5c03594b"),
    ),
    anchors=(
        ("retail-hp-routine", 0x028D1C, 41, "32d68dffbda4ae14118a2cd8d56c78d73e0936529893ca40e158608cb6c0986d"),
        ("bank-c2-rtl", 0x028009, 1, "8254c329a92850f6d539dd376f4816ee2764517da5e0235514af433164480d7a"),
    ),
    asm=dict(path="asm/pc07_party_heal_v1.asm", bytes=1163,
             sha256="8eb9e36b7e986be087936b71bf1440d26daed6657563229f806fda14b831b2ef"),
    code=dict(bytes=59, sha256="1356a0157d55a10a317e47c6a8245e1e87318f3a419c1702ede5b8310ae9c3ab"),
    inputs=("asm/pc07_party_heal_v1.asm",),
    scope="Event commands $F8-$FA restore PC07's HP and MP when $2830 holds her record. The original seven "
          "characters, the relocated Tech block and every other healing path are unchanged.",
)
