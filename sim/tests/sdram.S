# Lecturas y escrituras de SDRAM (0x2000_0000) en el SoC completo. gp = nº de caso.
    .section .text.init
    .globl _start
    .macro CHECK n, reg, val
    li gp, \n
    li t6, \val
    bne \reg, t6, fail
    .endm
_start:
    li s0, 0x20000000
    li a0, 0x1111
    li a1, 0x2222
    li a2, 0x3333
    sh a0, 0(s0)
    sh a1, 2(s0)
    sh a2, 4(s0)

    lhu t0, 0(s0)          # 1: lectura seguida de instrucciones de ALU
    nop
    nop
    CHECK 1, t0, 0x1111
    lhu t0, 2(s0)          # 2: idem, otra direccion
    nop
    nop
    CHECK 2, t0, 0x2222
    lhu t0, 4(s0)          # 3: load-use
    addi t1, t0, 1
    CHECK 3, t1, 0x3334
    lhu t0, 0(s0)          # 4-6: lecturas consecutivas
    lhu t1, 2(s0)
    lhu t2, 4(s0)
    nop
    CHECK 4, t0, 0x1111
    CHECK 5, t1, 0x2222
    CHECK 6, t2, 0x3333
    li a0, 0xAB            # 7: escritura de un solo byte
    sb a0, 1(s0)
    lhu t0, 0(s0)
    nop
    CHECK 7, t0, 0xAB11
    li gp, 0
    li t0, 1
    j out
fail:
    slli t0, gp, 1
    ori t0, t0, 1
out:
    li t1, 0xF0000000
    sw t0, 0(t1)
1:  j 1b
