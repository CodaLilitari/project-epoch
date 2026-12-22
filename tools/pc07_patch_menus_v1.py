"""The menu pages accept an eighth character. See docs/pc07_menus_v1.md."""
from pc07_patch_contract_v1 import SIZE, Patch

PATCH = Patch(
    name="menus",
    source=dict(path="private/test_runs/pc07_victory_v1/diagnostic.sfc", bytes=SIZE,
                sha256="4dd69e7f9e94b085c12261b75cbadd9feeb9fcbbde3706126ec7099cfdf937a7"),
    receipt=dict(path="private/test_runs/pc07_victory_v1/receipt.json", bytes=44323,
                 sha256="6f0973f7dbba32e4ba9c9c3bc0647fdd7dcd2e8c88d596d91d4907e857c3a4de"),
    spans=220,
    allocations=(("pc07-menus-code", 0x4B5A00, 0x400),),
    edits=(
        ("menu-name", 0x02887C, "22c30147", "22005a4b"),
        ("menu-sixth-letter", 0x02F062, "7a688587", "5c035a4b"),
        ("menu-slot-of-character", 0x02F63C, "8d2c0da8", "22065a4b"),
        ("menu-colours-rebuilt", 0x02F5E2, "e600a500", "22095a4b"),
        ("menu-slots-hidden", 0x02F56A, "f480192b", "220c5a4b"),
        ("menu-slots-emptied", 0x02F58A, "f4c0192b", "220f5a4b"),
        ("menu-party-slots-emptied", 0x02CE2C, "f480192b", "22125a4b"),
        ("menu-exchange-animation", 0x02C9A5, "aae22098", "22155a4b"),
        ("menu-tech-caster", 0x02B9F5, "5c120a4b", "5c185a4b"),
        ("menu-tech-row", 0x02BAFC, "5c150a4beaea", "08e2202026f6"),  # the retail bytes, now that she has a slot
        # a cancelled pick branches to the last three bytes, so they are the retail sound call again
        ("menu-exchange-swap", 0x02C6D5, "ad0d0f8d010f5c8a0347eaea", "5c1b5a4beaeaeaeaea20c2ea"),
        ("shop-party-list", 0x02DBE9, "e230a200", "221e5a4b"),
        ("menu-tech-cost", 0x4B0A18, "4c0b0b", "4c215a"),
    ),
    anchors=(
        ("bank-c2-rtl", 0x02800D, 1, "8254c329a92850f6d539dd376f4816ee2764517da5e0235514af433164480d7a"),
        ("retail-weapon-colours", 0x02F5ED, 57, "01e66bd7a18087d05baecb4d6d36fe3bfa1d40b101139cc0481cb4f04c0bd3f5"),
        ("retail-refusal-sound", 0x02EACC, 10, "e76fdaecf4464d0b3f2940b19b2c506b0cda5bdb1dc765b1fc9e1912bd4c22d5"),
        ("schala-colours", 0x240C00, 24, "8d5953b31b0ca6624d94c0c29935d34519418bc04f9e780fc466dca0c0c9ef3d"),
        ("schala-name", 0x4A14A0, 6, "e74a442df969184f5d5a2d99698f3879eafd675b3cd79c3df5986f3f3cf0cf55"),
    ),
    asm=dict(path="asm/pc07_menus_v1.asm", bytes=9691,
             sha256="5d999918530913fff051a8febace9773ed0c0a4d280c2f13b81e6c50f4a34da7"),
    code=dict(bytes=764, sha256="4c03856d5908371d61500c51faa4d91abe86b18298fde80bb56900e235ae1cf8"),
    inputs=("asm/pc07_menus_v1.asm",),
    scope="PC07 gets her name and a small sprite on every menu page, from a ninth sprite slot the game leaves empty. "
          "The menu's Exchange page keeps to the formations the save code accepts, a shop leaves her out, and the Dual "
          "and Triple Tech lists open again for everyone. Pages without her behave as before.",
)
