"""A small native-mode 65C816 interpreter, for testing short routines without an emulator.

Binary arithmetic only. No timing, interrupts, block moves or hardware registers; anything
unsupported raises. Bank $7E/$7F and the low-RAM mirrors are writable, the rest is `rom`.
"""

OPS = """brk:- ora:idpx cop:- ora:sr tsb:dp ora:dp asl:dp ora:idl php ora:immM asl:A phd tsb:abs ora:abs asl:abs ora:long
bpl:rel ora:idpy ora:idp ora:isry trb:dp ora:dpx asl:dpx ora:idly clc ora:absy inc:A tcs trb:abs ora:absx asl:absx ora:longx
jsr:abs and:idpx jsl:long and:sr bit:dp and:dp rol:dp and:idl plp and:immM rol:A pld bit:abs and:abs rol:abs and:long
bmi:rel and:idpy and:idp and:isry bit:dpx and:dpx rol:dpx and:idly sec and:absy dec:A tsc bit:absx and:absx rol:absx and:longx
rti:- eor:idpx wdm:- eor:sr mvp:- eor:dp lsr:dp eor:idl pha eor:immM lsr:A phk jmp:abs eor:abs lsr:abs eor:long
bvc:rel eor:idpy eor:idp eor:isry mvn:- eor:dpx lsr:dpx eor:idly cli eor:absy phy tcd jml:long eor:absx lsr:absx eor:longx
rts adc:idpx per:- adc:sr stz:dp adc:dp ror:dp adc:idl pla adc:immM ror:A rtl jmp:iabs adc:abs ror:abs adc:long
bvs:rel adc:idpy adc:idp adc:isry stz:dpx adc:dpx ror:dpx adc:idly sei adc:absy ply tdc jmp:iabsx adc:absx ror:absx adc:longx
bra:rel sta:idpx brl:rell sta:sr sty:dp sta:dp stx:dp sta:idl dey bit:immM txa phb sty:abs sta:abs stx:abs sta:long
bcc:rel sta:idpy sta:idp sta:isry sty:dpx sta:dpx stx:dpy sta:idly tya sta:absy txs txy stz:abs sta:absx stz:absx sta:longx
ldy:immX lda:idpx ldx:immX lda:sr ldy:dp lda:dp ldx:dp lda:idl tay lda:immM tax plb ldy:abs lda:abs ldx:abs lda:long
bcs:rel lda:idpy lda:idp lda:isry ldy:dpx lda:dpx ldx:dpy lda:idly clv lda:absy tsx tyx ldy:absx lda:absx ldx:absy lda:longx
cpy:immX cmp:idpx rep:imm8 cmp:sr cpy:dp cmp:dp dec:dp cmp:idl iny cmp:immM dex wai:- cpy:abs cmp:abs dec:abs cmp:long
bne:rel cmp:idpy cmp:idp cmp:isry pei:- cmp:dpx dec:dpx cmp:idly cld cmp:absy phx stp:- jml:iabsl cmp:absx dec:absx cmp:longx
cpx:immX sbc:idpx sep:imm8 sbc:sr cpx:dp sbc:dp inc:dp sbc:idl inx sbc:immM nop xba cpx:abs sbc:abs inc:abs sbc:long
beq:rel sbc:idpy sbc:idp sbc:isry pea:abs sbc:dpx inc:dpx sbc:idly sed:- sbc:absy plx xce:- jsr:iabsx sbc:absx inc:absx sbc:longx"""
TABLE = [op.partition(":")[::2] for op in OPS.split()]
SIZES = {"dp": 1, "dpx": 1, "dpy": 1, "idp": 1, "idpx": 1, "idpy": 1, "idl": 1, "idly": 1, "sr": 1, "isry": 1,
         "abs": 2, "absx": 2, "absy": 2, "iabs": 2, "iabsx": 2, "iabsl": 2, "long": 3, "longx": 3,
         "imm8": 1, "rel": 1, "rell": 2}
BRANCHES = {"bpl": ("n", False), "bmi": ("n", True), "bvc": ("v", False), "bvs": ("v", True),
            "bcc": ("c", False), "bcs": ("c", True), "bne": ("z", False), "beq": ("z", True)}
FLAGS = "nvmxdizc"  # bit 7 down to bit 0


class Cpu:
    """`wide` names the 16-bit registers: "a" for the accumulator, "x" for both index registers."""

    def __init__(self, rom, wide="x", **registers):
        self.rom = rom  # callable: 24-bit address -> byte
        self.ram = bytearray(0x20000)
        self.a = self.x = self.y = self.d = self.pc = 0
        self.s, self.dbr = 0x06D8, 0x7E
        self.flag = dict.fromkeys(FLAGS, False)
        self.flag.update(m="a" not in wide, x="x" not in wide)
        self.written, self.steps = set(), 0
        for name, value in registers.items():
            getattr(self, name)
            setattr(self, name, value)

    def where(self, address):
        bank, low = address >> 16 & 0xFF, address & 0xFFFF
        if bank in (0x7E, 0x7F):
            return (bank-0x7E) << 16 | low
        return low if bank & 0x7F < 0x40 and low < 0x2000 else None

    def read(self, address, size=1):
        value = 0
        for i in range(size):
            at = self.where(address+i)
            value |= (self.rom(address+i & 0xFFFFFF) if at is None else self.ram[at]) << 8*i
        return value

    def write(self, address, value, size=1):
        for i in range(size):
            at = self.where(address+i)
            if at is None:
                raise ValueError(f"write to ${address+i:06X}")
            self.ram[at] = value >> 8*i & 0xFF
            self.written.add(at)

    def push(self, value, size):
        for i in reversed(range(size)):
            self.write(self.s, value >> 8*i)
            self.s = self.s-1 & 0xFFFF

    def pull(self, size):
        self.s = self.s+size & 0xFFFF
        return self.read(self.s-size+1, size)

    def set(self, register, value, size):
        """Load a register, keeping A's hidden high byte in 8-bit mode."""
        value &= (1 << 8*size)-1
        self.test(value, size)
        setattr(self, register, self.a & 0xFF00 | value if register == "a" and size == 1 else value)

    def test(self, value, size):
        self.flag["n"], self.flag["z"] = bool(value >> 8*size-1 & 1), value == 0

    def status(self, value=None):
        if value is None:
            return sum(self.flag[name] << 7-i for i, name in enumerate(FLAGS))
        for i, name in enumerate(FLAGS):
            self.flag[name] = bool(value >> 7-i & 1)
        if self.flag["x"]:
            self.x, self.y = self.x & 0xFF, self.y & 0xFF

    def effective(self, mode, raw):
        """The data address of a memory operand."""
        data = self.dbr << 16
        if mode in ("abs", "absx", "absy"):
            return data+raw+{"abs": 0, "absx": self.x, "absy": self.y}[mode] & 0xFFFFFF
        if mode in ("long", "longx"):
            return raw+(self.x if mode == "longx" else 0) & 0xFFFFFF
        base = (self.s if mode in ("sr", "isry") else self.d)+raw
        base = base+{"dpx": self.x, "idpx": self.x, "dpy": self.y}.get(mode, 0) & 0xFFFF
        if mode in ("dp", "dpx", "dpy", "sr"):
            return base
        if mode in ("idl", "idly"):
            return self.read(base, 3)+(self.y if mode == "idly" else 0) & 0xFFFFFF
        return data+self.read(base, 2)+(self.y if mode in ("idpy", "isry") else 0) & 0xFFFFFF

    def add(self, value, size):
        if self.flag["d"]:
            raise ValueError("decimal mode")
        top, a = 1 << 8*size, self.a & (1 << 8*size)-1
        total = a+value+self.flag["c"]
        self.flag["c"] = total >= top
        self.flag["v"] = bool(~(a ^ value) & (a ^ total) & top >> 1)
        self.set("a", total, size)

    def run(self, *stops, limit=200000):
        """Execute until the program counter reaches one of `stops`, and return it."""
        while self.pc not in stops:
            self.steps += 1
            if self.steps > limit:
                raise ValueError(f"still running at ${self.pc:06X}")
            self.step()
        return self.pc

    def step(self):
        name, mode = TABLE[self.read(self.pc)]
        if mode == "-":
            raise ValueError(f"unsupported {name} at ${self.pc:06X}")
        wide_a, wide_x = 1 if self.flag["m"] else 2, 1 if self.flag["x"] else 2
        size = wide_x if name[-1] in "xy" and name[:2] in ("ld", "st", "cp", "in", "de") else wide_a
        length = {"immM": wide_a, "immX": wide_x}.get(mode, SIZES.get(mode, 0))
        bank = self.pc & 0xFF0000
        raw = self.read(self.pc+1, length) if length else 0
        after = bank | self.pc+1+length & 0xFFFF
        self.pc = after

        def operand():
            return raw if mode[:3] == "imm" else self.read(self.effective(mode, raw), size)

        if name in BRANCHES or name in ("bra", "brl"):
            bits = 8*length
            offset = raw-(1 << bits) if raw >> bits-1 else raw
            flag, wanted = BRANCHES.get(name, (None, None))
            if flag is None or self.flag[flag] == wanted:
                self.pc = bank | after+offset & 0xFFFF
        elif name in ("jmp", "jml", "jsr", "jsl"):
            if name in ("jsr", "jsl"):
                self.push(after-1 if name == "jsl" else after-1 & 0xFFFF, 3 if name == "jsl" else 2)
            if mode in ("abs", "long"):
                self.pc = raw if mode == "long" else bank | raw
            elif mode == "iabsx":
                self.pc = bank | self.read(bank | raw+self.x & 0xFFFF, 2)
            else:
                self.pc = self.read(raw, 3) if mode == "iabsl" else bank | self.read(raw, 2)
        elif name == "rts":
            self.pc = bank | self.pull(2)+1 & 0xFFFF
        elif name == "rtl":
            target = self.pull(3)
            self.pc = target & 0xFF0000 | target+1 & 0xFFFF
        elif name in ("rep", "sep"):
            self.status(self.status() & ~raw if name == "rep" else self.status() | raw)
        elif name in ("clc", "sec", "clv", "cld", "cli", "sei"):
            self.flag[name[2]] = name[:2] == "se"
        elif name == "nop":
            pass
        elif name == "xba":
            self.a = self.a >> 8 | (self.a & 0xFF) << 8
            self.test(self.a & 0xFF, 1)
        elif name in ("lda", "ldx", "ldy"):
            self.set(name[2], operand(), size)
        elif name in ("sta", "stx", "sty", "stz"):
            self.write(self.effective(mode, raw), 0 if name == "stz" else getattr(self, name[2]), size)
        elif name in ("adc", "sbc"):
            self.add(operand() if name == "adc" else operand() ^ (1 << 8*size)-1, size)
        elif name in ("cmp", "cpx", "cpy"):
            left = getattr(self, "a" if name == "cmp" else name[2]) & (1 << 8*size)-1
            right = operand()
            self.flag["c"] = left >= right
            self.test(left-right & (1 << 8*size)-1, size)
        elif name in ("and", "ora", "eor"):
            left, right = self.a, operand()
            self.set("a", left & right if name == "and" else left | right if name == "ora" else left ^ right, size)
        elif name in ("bit", "tsb", "trb"):
            value = operand()
            self.flag["z"] = not value & self.a & (1 << 8*size)-1
            if name == "bit" and mode != "immM":
                self.flag["n"], self.flag["v"] = bool(value >> 8*size-1 & 1), bool(value >> 8*size-2 & 1)
            elif name != "bit":
                self.write(self.effective(mode, raw), value | self.a if name == "tsb" else value & ~self.a, size)
        elif name in ("inx", "iny", "dex", "dey"):
            self.set(name[2], getattr(self, name[2])+(1 if name[0] == "i" else -1), size)
        elif name in ("inc", "dec", "asl", "lsr", "rol", "ror"):
            at = None if mode == "A" else self.effective(mode, raw)
            value = self.a & (1 << 8*size)-1 if at is None else self.read(at, size)
            if name in ("inc", "dec"):
                value += 1 if name == "inc" else -1
            else:
                carry = self.flag["c"] and name[0] == "r"
                if name in ("asl", "rol"):
                    self.flag["c"], value = bool(value >> 8*size-1), value << 1 | carry
                else:
                    self.flag["c"], value = bool(value & 1), value >> 1 | carry << 8*size-1
            value &= (1 << 8*size)-1
            if at is None:
                self.set("a", value, size)
            else:
                self.write(at, value, size)
                self.test(value, size)
        elif name in ("tcs", "txs"):
            self.s = self.a if name == "tcs" else self.x
        elif name[0] == "t":
            source, target = name[1].replace("c", "a"), name[2].replace("c", "a")
            full = target == "d" or "d" in name[1:] or name == "tsc"
            self.set(target, getattr(self, source), 2 if full else wide_a if target == "a" else wide_x)
        elif name in ("pha", "phx", "phy", "phd", "phb", "phk", "php", "pea"):
            value = {"b": self.dbr, "k": bank >> 16, "p": self.status(), "e": raw}.get(name[2] if name != "pea" else "e")
            self.push(getattr(self, name[2]) if value is None else value,
                      {"a": wide_a, "x": wide_x, "y": wide_x, "d": 2}.get(name[2], 1) if name != "pea" else 2)
        elif name == "plp":
            self.status(self.pull(1))
        elif name == "plb":
            self.dbr = self.pull(1)
            self.test(self.dbr, 1)
        elif name in ("pla", "plx", "ply", "pld"):
            size = {"a": wide_a, "d": 2}.get(name[2], wide_x)
            self.set(name[2], self.pull(size), size)
        else:
            raise ValueError(f"unsupported {name} {mode} at ${bank | self.pc:06X}")
