"""Modelo de referencia RV32IM en Python, escrito a partir de la especificacion
y no del VHDL, para que un mismo error no se repita en los dos lados."""
M32 = 0xFFFFFFFF
TOHOST = 0xF0000000


def s32(x):
    return x - (1 << 32) if x & 0x80000000 else x


def sext(x, bits):
    return ((x & ((1 << bits) - 1)) ^ (1 << (bits - 1))) - (1 << (bits - 1))


def muldiv(f3, a, b):
    sa, sb = s32(a), s32(b)
    if f3 == 0: return a * b
    if f3 == 1: return (sa * sb) >> 32
    if f3 == 2: return (sa * b) >> 32
    if f3 == 3: return (a * b) >> 32
    if f3 in (4, 6):
        if b == 0: return -1 if f3 == 4 else a
        q = abs(sa) // abs(sb)
        q = -q if (sa < 0) != (sb < 0) else q
        return q if f3 == 4 else sa - q * sb
    if b == 0: return -1 if f3 == 5 else a
    return a // b if f3 == 5 else a % b


def alu(f3, alt, a, b):
    sh = b & 31
    return [a - b if alt else a + b, a << sh, int(s32(a) < s32(b)), int(a < b), a ^ b,
            s32(a) >> sh if alt else a >> sh, a | b, a & b][f3]


def run(image, limit=200000):
    """Ejecuta la imagen y devuelve (traza de escrituras, codigo tohost, nº de instrucciones)."""
    mem = bytearray(image) + bytearray(262144 - len(image))
    x, trace, pc = [0] * 32, [], 0
    csr = {0x300: 0, 0x304: 0, 0x305: 4, 0x340: 0, 0x341: 0, 0x342: 0, 0x343: 0}
    for n in range(limit):
        i = int.from_bytes(mem[pc:pc + 4], 'little')
        op, rd, f3, r1, r2, f7 = i & 127, i >> 7 & 31, i >> 12 & 7, i >> 15 & 31, i >> 20 & 31, i >> 25
        a, b, nxt, wr = x[r1], x[r2], pc + 4, None
        imm = sext(i >> 20, 12)
        if op == 0x37: wr = i & 0xFFFFF000
        elif op == 0x17: wr = pc + (i & 0xFFFFF000)
        elif op == 0x6F:
            wr = pc + 4
            nxt = pc + sext((i >> 31) << 20 | (i >> 12 & 255) << 12 | (i >> 20 & 1) << 11 | (i >> 21 & 1023) << 1, 21)
        elif op == 0x67: wr, nxt = pc + 4, (a + imm) & ~1
        elif op == 0x63:
            t = [a == b, a != b, None, None, s32(a) < s32(b), s32(a) >= s32(b), a < b, a >= b][f3]
            if t: nxt = pc + sext((i >> 31) << 12 | (i >> 7 & 1) << 11 | (i >> 25 & 63) << 5 | (i >> 8 & 15) << 1, 13)
        elif op == 0x03:
            ad, sz = (a + imm) & 0x3FFFF, 1 << (f3 & 3)      # 0x2000_0000 es un alias de la RAM
            wr = int.from_bytes(mem[ad:ad + sz], 'little')
            if f3 < 2: wr = sext(wr, 8 * sz)
        elif op == 0x23:
            ad, sz = (a + sext(f7 << 5 | rd, 12)) & M32, 1 << f3
            if ad == TOHOST: return trace, b, n
            ad &= 0x3FFFF
            mem[ad:ad + sz] = (b & ((1 << 8 * sz) - 1)).to_bytes(sz, 'little')
        elif op == 0x13: wr = alu(f3, f3 == 5 and f7 == 0x20, a, imm & M32)
        elif op == 0x33: wr = muldiv(f3, a, b) if f7 == 1 else alu(f3, f7 == 0x20, a, b)
        elif op == 0x0F: pass
        elif op == 0x73 and f3:
            c, src = i >> 20, r1 if f3 & 4 else a
            wr = csr[c]
            if f3 & 3 == 1: csr[c] = src
            elif r1: csr[c] = wr | src if f3 & 3 == 2 else wr & ~src & M32
        elif i in (0x73, 0x100073):
            st = csr[0x300]
            csr[0x341], csr[0x342] = pc, 11 if i == 0x73 else 3
            csr[0x343] = 0
            csr[0x300] = (st & ~0x88) | (st >> 3 & 1) << 7
            nxt = csr[0x305]
        elif i == 0x30200073:
            st = csr[0x300]
            csr[0x300] = (st & ~0x88) | (st >> 7 & 1) << 3 | 0x80
            nxt = csr[0x341]
        else: raise ValueError(f'instruccion {i:08x} en pc={pc:x}')
        if wr is not None and rd:
            x[rd] = wr & M32
            trace.append((rd, x[rd]))
        pc = nxt & M32
    raise RuntimeError('limite de instrucciones')
