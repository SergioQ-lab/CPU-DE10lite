#!/usr/bin/env python3
"""Verificacion del nucleo RV32IM en simulacion.

  ./run.py                      todo
  ./run.py official [nombre]    solo los riscv-tests (o uno, p. ej. rv32um-div)
  ./run.py random [N]           N programas aleatorios comparados con iss.py
  ./run.py soc                  SoC completo leyendo y escribiendo la SDRAM

Variables: SRC = carpeta con el VHDL a probar (por defecto ../src), GHDL = ejecutable.
Necesita ghdl, clang, ld.lld y llvm-objcopy. Sale con 1 si hay fallos no previstos.
"""
import os, pathlib, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import iss

HERE = pathlib.Path(__file__).resolve().parent
B, TP = HERE / 'build', HERE / 'third_party'
SRC = pathlib.Path(os.environ.get('SRC', HERE.parent / 'src')).resolve()
GHDL = os.environ.get('GHDL') or next((str(p) for p in [TP / 'ghdl/bin/ghdl'] if p.exists()), 'ghdl')
RTL = ['riscv_pkg', 'register_file', 'decoder', 'multiplier', 'divider', 'alu', 'branch_unit',
       'csr_unit', 'hazard_unit', 'cpu_core']
STD = ['--std=08', '-frelaxed', f'--workdir={B}']
SOC = ['main_memory', 'seven_seg', 'uart_rx', 'uart_tx', 'mmio_bridge', 'VGA_640_480', 'vga_framebuffer',
       'sdram_controller', 'dcache', 'soc']
# Tests oficiales que este nucleo no pasa por lo que implementa, no por un error de calculo
KNOWN = {
    'rv32ui-ma_data': 'accesos desalineados sin soporte',
    'rv32mi-lh-misaligned': 'accesos desalineados sin soporte',
    'rv32mi-lw-misaligned': 'accesos desalineados sin soporte',
    'rv32mi-ma_addr': 'no genera la excepcion de acceso desalineado',
    'rv32mi-ma_fetch': 'no genera la excepcion de salto desalineado',
    'rv32mi-illegal': 'el decoder ignora los bits [1:0]: 0x00000000 no es ilegal',
    'rv32mi-pmpaddr': 'PMP no implementado',
    'rv32mi-scall': 'mstatus.MPP deberia valer siempre 11 (solo hay modo M)',
}
failed = []
TESTS = ('https://github.com/riscv-software-src/riscv-tests.git', 'd11abcf43810c3f3abcb3e033d4b7de165cd07e7')
ENV = ('https://github.com/riscv/riscv-test-env.git', '6de71edb142be36319e380ce782c3d1830c65d68')


def sh(*cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit(f"ERROR: {' '.join(map(str, cmd))}\n{r.stdout}{r.stderr}")
    return r.stdout


def fetch(name, src):
    d = TP / name
    if not d.exists():
        d.mkdir(parents=True)
        sh('git', 'init', '-q', d)
        sh('git', '-C', d, 'fetch', '-q', '--depth', '1', *src)
        sh('git', '-C', d, 'checkout', '-q', 'FETCH_HEAD')
    return d


def build(name, asm, inc=(), slow=False):
    elf, img = B / f'{name}.elf', B / f'{name}.bin'
    sh('clang', '--target=riscv32', '-march=rv32im_zicsr_zifencei', '-mabi=ilp32', '-mno-relax', '-nostdlib',
       '-fuse-ld=lld', '-static', f"-Wl,-T,{HERE / 'env/link.ld'}",
       f"-Wl,--defsym=DATA_BASE={0x20000000 if slow else 0}", *[f'-I{i}' for i in inc], asm, '-o', elf)
    sh('llvm-objcopy', '-O', 'binary', elf, img)
    data = img.read_bytes()
    data += bytes(-len(data) % 4)
    (B / f'{name}.hex').write_text(''.join(f"{int.from_bytes(data[i:i+4], 'little'):08x}\n" for i in range(0, len(data), 4)))
    return data


def simulate(name, stalls=0, trace=None):
    g = [f"-gHEX_FILE={B / (name + '.hex')}", f'-gSTALLS={stalls}'] + ([f'-gTRACE_FILE={trace}'] if trace else [])
    r = subprocess.run([GHDL, '--elab-run', *STD, 'tb_cpu_core', *g, '--ieee-asserts=disable'],
                       capture_output=True, text=True, cwd=B)
    m = re.search(r'RESULT (.*)', r.stdout + r.stderr)
    return m.group(1).strip() if m else 'ERROR ' + (r.stdout + r.stderr).strip()[-300:]


def official(only=None):
    t, e = fetch('riscv-tests', TESTS), fetch('riscv-test-env', ENV)
    inc = [HERE / 'env', e, t / 'isa/macros/scalar']
    names = [f'{s}-{p.stem}' for s in ('rv32ui', 'rv32um', 'rv32mi') for p in sorted((t / 'isa' / s).glob('*.S'))]
    names = [n for n in names if only in (None, n)]

    def one(n):
        s, f = n.split('-', 1)
        build(n, t / 'isa' / s / f'{f}.S', inc)
        build(n + '.slow', t / 'isa' / s / f'{f}.S', inc, True)
        return n, simulate(n), simulate(n + '.slow', 7)
    print(f"{'test':28}{'sin esperas':34}con esperas")
    res = []
    with ThreadPoolExecutor(os.cpu_count()) as ex:
        for n, a, b in ex.map(one, names):
            print(f"{n:28}{a:34}{b}{'   previsto: ' + KNOWN[n] if n in KNOWN else ''}")
            if n not in KNOWN and not (a.startswith('PASS') and b.startswith('PASS')): failed.append(n)
            res.append((n, a.startswith('PASS'), b.startswith('PASS')))
    for s in ('rv32ui', 'rv32um', 'rv32mi'):
        k = [r for r in res if r[0].startswith(s)]
        if k: print(f'{s}: {sum(r[1] for r in k)}/{len(k)} sin esperas, {sum(r[2] for r in k)}/{len(k)} con esperas')


CORNER = [0, 1, 2, 0x7FFFFFFF, 0x80000000, 0x80000001, 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFF, 0x10000]
RR = 'add sub sll slt sltu xor srl sra or and'.split()
MD = 'mul mulh mulhsu mulhu div divu rem remu'.split()
RI = 'addi slti sltiu xori ori andi'.split()


def program(seed, size=600):
    """Programa aleatorio que siempre termina. x31 = base de datos, x30 y x29 = trampas."""
    r = random.Random(seed)
    reg = lambda: f'x{r.choice([0, 1, 2, 3, 4, 5, 6, 7, r.randrange(29)])}'   # pocos registros: mas dependencias
    o = ['.section .text.init', '.globl _start', '_start: la x30, trap', 'csrw mtvec, x30', 'la x31, data+1024', 'j go',
         '.align 2', 'trap: csrr x30, mepc', 'csrr x29, mcause', 'csrr x28, mstatus', 'addi x30, x30, 4',
         'csrw mepc, x30', 'mret', 'go:']
    o += [f'li x{i}, {r.choice(CORNER + [r.getrandbits(32)] * 8)}' for i in range(1, 29)]
    for k in range(size):
        o.append(f'L{k}:')
        c = r.random()
        if c < .28: o.append(f'{r.choice(RR)} {reg()}, {reg()}, {reg()}')
        elif c < .43: o.append(f'{r.choice(RI)} {reg()}, {reg()}, {r.randrange(-2048, 2048)}')
        elif c < .48: o.append(f"{r.choice(['slli', 'srli', 'srai'])} {reg()}, {reg()}, {r.randrange(32)}")
        elif c < .58: o.append(f'{r.choice(MD)} {reg()}, {reg()}, {reg()}')
        elif c < .72:
            m = r.choice(['lb', 'lbu', 'lh', 'lhu', 'lw'])
            o.append(f"{m} {reg()}, {r.randrange(-256, 256) * 4 + r.randrange(4) // {'b': 1, 'h': 2, 'w': 4}[m[1]] * {'b': 1, 'h': 2, 'w': 4}[m[1]]}(x31)")
        elif c < .82:
            m = r.choice(['sb', 'sh', 'sw'])
            z = {'b': 1, 'h': 2, 'w': 4}[m[1]]
            o.append(f'{m} {reg()}, {r.randrange(-256, 256) * 4 + r.randrange(4) // z * z}(x31)')
        elif c < .91: o.append(f"{r.choice(['beq', 'bne', 'blt', 'bge', 'bltu', 'bgeu'])} {reg()}, {reg()}, L{min(size, k + r.randrange(1, 6))}")
        elif c < .93: o.append(f'jal {reg()}, L{min(size, k + r.randrange(1, 6))}')
        elif c < .94: o += [f'la x27, L{min(size, k + r.randrange(1, 6))}', f'jalr {reg()}, 0(x27)']
        elif c < .96: o.append(f"{r.choice(['lui', 'auipc'])} {reg()}, {r.getrandbits(20)}")
        elif c < .985:
            m = r.choice(['csrrw', 'csrrs', 'csrrc', 'csrrwi', 'csrrsi', 'csrrci'])
            o.append(f"{m} {reg()}, mscratch, {r.randrange(32) if m[-1] == 'i' else reg()}")
        elif c < .99: o.append(f'csrrwi {reg()}, mstatus, {r.choice([0, 8])}')
        else: o.append(r.choice(['ecall', 'ebreak']))
    o += [f'L{size}:'] + [f'lw x1, {i * 4}(x31)' for i in range(-256, 256)]      # vuelca la memoria a la traza
    o += ['li x2, 1', 'li x3, 0xF0000000', 'sw x2, 0(x3)', '1: j 1b', '.data', '.align 4', 'data:']
    o += [f'.word {r.getrandbits(32)}' for _ in range(512)]
    return '\n'.join(o) + '\n'


def one_random(seed):
    n = f'rand{seed}'
    (B / f'{n}.S').write_text(program(seed))
    out = [seed, 0]
    for st in (0, 7):
        img = n + ('.slow' if st else '')
        ref, _, out[1] = iss.run(build(img, B / f'{n}.S', slow=st > 0))
        tr = B / f'{img}.trace'
        res = simulate(img, st, tr)
        got = [(int(a), int(b, 16)) if 'X' not in b and 'U' not in b else (int(a), b) for a, b in (l.split() for l in tr.read_text().splitlines())]
        k = next((i for i, (g, w) in enumerate(zip(got, ref)) if g != w), None)
        if k is None and len(got) != len(ref): k = min(len(got), len(ref))
        ok = res.startswith('PASS') and k is None
        out.append('PASS' if ok else f'FALLA en la escritura {k}: ' +
                   (f'obtenido x{got[k][0]}={got[k][1]:08x}, esperado x{ref[k][0]}={ref[k][1]:08x}' if k is not None and k < min(len(got), len(ref)) else res))
    return out


def rand(n=100):
    bad, total = [0, 0], 0
    with ThreadPoolExecutor(os.cpu_count()) as ex:
        for seed, count, a, b in ex.map(one_random, range(1, n + 1)):
            total += count
            bad[0] += a != 'PASS'; bad[1] += b != 'PASS'
            if a != 'PASS' or b != 'PASS': print(f'semilla {seed}: sin esperas {a} | con esperas {b}')
    if any(bad): failed.append('aleatorios')
    print(f'aleatorios: {n - bad[0]}/{n} sin esperas, {n - bad[1]}/{n} con esperas ({total} instrucciones por modo)')


def soc():
    d = B / 'soc'
    d.mkdir(exist_ok=True)
    f = ['--std=08', '-frelaxed', f'--workdir={d}', f'-P{d}']
    sh(GHDL, '-a', *f, '--work=altera_mf', HERE / 'tb/altera_mf_stub.vhd')
    for m in RTL + SOC:
        if (SRC / f'{m}.vhd').exists(): sh(GHDL, '-a', *f, SRC / f'{m}.vhd')
    tb = (HERE / 'tb/tb_soc.vhd').read_text()
    if not re.search(r'I_uart_rx', (SRC / 'soc.vhd').read_text()): tb = tb.replace(" I_uart_rx => '1',", '')
    (d / 'tb_soc.vhd').write_text(tb)
    sh(GHDL, '-a', *f, d / 'tb_soc.vhd')
    build('sdram', HERE / 'tests/sdram.S')
    (d / 'program.hex').write_text((B / 'sdram.hex').read_text())
    ok = []
    for lat, txt in ((0, 'latencia de la hoja de datos'), (1, 'un ciclo mas, como supone el controlador')):
        r = subprocess.run([GHDL, '--elab-run', *f, 'tb_soc', f'-gEXTRA_LAT={lat}', '--ieee-asserts=disable'],
                           capture_output=True, text=True, cwd=d)
        m = re.search(r'RESULT (.*)', r.stdout + r.stderr)
        res = m.group(1).strip() if m else 'ERROR ' + (r.stdout + r.stderr)[-300:]
        ok.append(res.startswith('PASS'))
        print(f'SoC + SDRAM, {txt}: {res}')
    if not all(ok): failed.append('soc')


if __name__ == '__main__':
    B.mkdir(exist_ok=True)
    for f in [SRC / f'{m}.vhd' for m in RTL] + [HERE / 'tb/tb_cpu_core.vhd']:
        sh(GHDL, '-a', *STD, f)
    a = sys.argv[1:] or ['all']
    if a[0] in ('all', 'official'): official(a[1] if len(a) > 1 else None)
    if a[0] in ('all', 'random'): rand(int(a[1]) if len(a) > 1 else 100)
    if a[0] in ('all', 'soc'): soc()
    print('FALLOS NO PREVISTOS: ' + ', '.join(failed) if failed else 'Sin fallos no previstos')
    sys.exit(bool(failed))
