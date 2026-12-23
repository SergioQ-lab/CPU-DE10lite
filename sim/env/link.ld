OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS
{
  . = 0x00000000;
  .text.init : { *(.text.init) }
  .text : { *(.text .text.*) }
  . = ALIGN(4096);
  _data_lma = .;
  . = DATA_BASE + _data_lma;      /* 0 = RAM, 0x20000000 = zona con esperas */
  .data : AT(_data_lma) { *(.data .data.* .rodata .rodata.*) }
  .bss : AT(_data_lma + SIZEOF(.data)) { *(.bss .bss.*) }
  _end = .;
}
