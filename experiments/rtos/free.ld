MEMORY {
 FLASH : ORIGIN = 0, LENGTH = 64K
 RAM : ORIGIN = 0x20000000, LENGTH = 8K
}
SECTIONS {
 .vectors : { KEEP(*(.vectors)) } > FLASH
 .text : { *(.text .text.*) *(.rodata .rodata.*) } > FLASH
 .data : { __data = .; *(.data .data.*) . = ALIGN(4); __edata = .; } > RAM AT> FLASH
 __load = LOADADDR(.data);
 .bss (NOLOAD) : { __bss = .; *(.bss .bss.*) *(COMMON) . = ALIGN(8); __ebss = .; } > RAM
 /DISCARD/ : { *(.ARM.exidx*) }
}
ASSERT(__ebss<=0x20001c00, "reserve 1 KiB MSP")
