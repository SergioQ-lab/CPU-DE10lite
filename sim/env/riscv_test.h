// Entorno minimo para ejecutar los riscv-tests oficiales sobre este nucleo:
// solo modo maquina, arranque en 0x0 y resultado en "tohost" = 0xF0000000.
// (El entorno "p" oficial usa CSR que este nucleo no implementa.)
#ifndef _ENV_DE10LITE_H
#define _ENV_DE10LITE_H
#include "encoding.h"

#define RVTEST_RV64U .macro init; .endm
#define RVTEST_RV32U .macro init; .endm
#define RVTEST_RV64M .macro init; .endm
#define RVTEST_RV32M .macro init; .endm
#define TESTNUM gp

#define RVTEST_CODE_BEGIN                                               \
        .section .text.init;                                            \
        .align 2;                                                       \
        .weak mtvec_handler;                                            \
        .globl _start;                                                  \
_start: j reset_vector;                                                 \
        .align 2;                                                       \
trap_vector:                                                            \
        la t5, mtvec_handler;                                           \
        beqz t5, 1f;                                                    \
        jr t5;                                                          \
1:      li TESTNUM, 1000;   /* trampa inesperada: se informa como 1000 */ \
        j write_fail;                                                   \
write_fail:                                                             \
        slli t0, TESTNUM, 1; ori t0, t0, 1;                             \
        li t1, 0xF0000000; sw t0, 0(t1);                                \
2:      j 2b;                                                           \
write_pass:                                                             \
        li t0, 1; li t1, 0xF0000000; sw t0, 0(t1);                      \
3:      j 3b;                                                           \
reset_vector:                                                           \
        li TESTNUM, 0;                                                  \
        la t0, trap_vector;                                             \
        csrw mtvec, t0;                                                 \
        init;
#define RVTEST_CODE_END unimp
#define RVTEST_PASS j write_pass
#define RVTEST_FAIL j write_fail
#define EXTRA_DATA
#define RVTEST_DATA_BEGIN EXTRA_DATA .align 4; .global begin_signature; begin_signature:
#define RVTEST_DATA_END .align 4; .global end_signature; end_signature:
#endif
