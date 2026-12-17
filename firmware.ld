ENTRY(reset)
MEMORY {
 FLASH : ORIGIN = 0, LENGTH = 64K
 RAM : ORIGIN = 0x20000000, LENGTH = 8K
}
SECTIONS {
 .vectors : { LONG(ORIGIN(RAM)+LENGTH(RAM)); LONG(reset); } > FLASH
 .text : { *(.text .text.*) *(.rodata .rodata.*) } > FLASH
 .data : { *(.data .data.*) } > RAM AT> FLASH
 .bss (NOLOAD) : { *(.bss .bss.*) } > RAM
 /DISCARD/ : { *(.ARM.exidx*) }
}
ASSERT(SIZEOF(.data)==0 && SIZEOF(.bss)==0, "startup requires stack-only state")
