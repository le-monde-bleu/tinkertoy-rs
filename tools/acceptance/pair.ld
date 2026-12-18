ENTRY(reset)
SECTIONS {
 .text 0 : { LONG(0x20002000) LONG(reset | 1) *(.text*) *(.rodata*) }
 .ARM.exidx : { *(.ARM.exidx*) }
 .bss 0x20000000 (NOLOAD) : { *(.bss*) *(COMMON) }
 .data : { *(.data*) }
 ASSERT(SIZEOF(.data) == 0, "no initialized RAM")
 ASSERT(SIZEOF(.bss) <= 6144, "stack overlap")
}
