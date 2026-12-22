"""Read-only check that Schala's level-up routine is the retail routine with a different row.

Runs the retail code from a private clean ROM and the new code from the private growth build in
the 65816 interpreter. Her routine is given each original character's own growth row in turn,
from level 2 to 99, with and without Tabs. Both must leave the same record, byte for byte.
Takes a couple of minutes. Prints a summary and writes nothing.
"""
import argparse
from pathlib import Path

from mini65816 import Cpu
import pc07_growth_contract_v1 as contract
from pc07_level_up import ROMS
from pc07_mastery import digest, need

RETAIL = "06d1c2b06b716052c5596aaa0c2e5632a027fee1a9a28439e509f813c30829a9"
RECORD, RETAIL_STEP, RETAIL_RTS = 0x5E2D, 0xC1F630, 0xC1F7B8
STARTERS, HP, MP, RATES = 0x0C0000, 0x0C258A, 0x0C25C2, 0x0C25FA


def level_up(rom, start, record):
    cpu = Cpu(rom, pc=start, s=0x06D0)
    cpu.ram[RECORD:RECORD+80] = record
    cpu.ram[0xB285:0xB287] = RECORD.to_bytes(2, "little")
    cpu.run(RETAIL_RTS)
    return cpu.ram[RECORD:RECORD+80], cpu.steps


def compare(retail, growth):
    checked, longest = 0, [0, 0]
    for pc in range(7):
        row = retail[HP+8*pc:HP+8*pc+8]+retail[MP+8*pc:MP+8*pc+8]+retail[RATES+7*pc:RATES+7*pc+7]

        def original(address):
            return retail[address & 0x3FFFFF]

        def schala(address):
            if contract.ROW_AT <= address < contract.ROW_AT+len(row):
                return row[address-contract.ROW_AT]
            return growth[address if address < 0x800000 else address & 0x3FFFFF]

        for tabs in (0, 9, 45):
            old = bytearray(retail[STARTERS+80*pc:STARTERS+80*pc+80])
            for offset in (0x2F, 0x34, 0x0D):
                old[offset] = min(99, old[offset]+tabs)
            new = bytearray(old)
            new[0] = 7
            for level in range(2, 100):
                old[18] = new[18] = level
                old, a = level_up(original, RETAIL_STEP, old)
                new, b = level_up(schala, contract.CODE_AT, new)
                need(old[1:] == new[1:], f"character {pc}, {tabs} Tabs, level {level}")
                checked, longest = checked+1, [max(longest[0], a), max(longest[1], b)]
    return checked, longest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("retail", "growth"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    images = args.retail.read_bytes(), args.growth.read_bytes()
    need((digest(images[0]), digest(images[1])) == (RETAIL, ROMS["g1"]), "expected clean US Rev 0 and the g1 build")
    count, longest = compare(*images)
    print(f"{count} level steps identical. Longest: {longest[0]} retail and {longest[1]} new instructions.")
