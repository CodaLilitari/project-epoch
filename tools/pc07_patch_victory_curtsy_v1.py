"""An alternate victory for Schala, kept buildable: the same turn, ending in a curtsy. See docs/pc07_victory_v1.md."""
from pc07_patch_victory_v1 import TURN, victory

PATCH = victory(
    "victory_curtsy", dict(path="private/research/victory_v1/art/curtsy.json", bytes=5448,
                           sha256="76ed1dd360664e3e16b3594c67f20ef8649dd418c67fa1639fa80e7804a249d6"),
    (*TURN, 1, "dip", "curtsy"), (8, 8, 8, 8, 8, 10, 20),
    records="c9eec383f3569f862a862b8773eb5180d0f36e9fd44e60f269a72067cf793461",
    tiles="081e9f4ca7ffa711de719763aa596d88273ef36fd2ead1f464bbf6792acfd60b")
