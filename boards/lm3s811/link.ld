ENTRY(reset)
MEMORY {
 FLASH : ORIGIN = 0, LENGTH = 64K
 RAM : ORIGIN = 0x20000000, LENGTH = 8K
}
__ram_start = ORIGIN(RAM);
__ram_end = ORIGIN(RAM) + LENGTH(RAM);
SECTIONS {
 .vectors : {
 LONG(__ram_end); LONG(reset);
 LONG(fault); LONG(fault); LONG(fault); LONG(fault); LONG(fault);
 LONG(0); LONG(0); LONG(0); LONG(0); LONG(switch);
 LONG(fault); LONG(0); LONG(fault); LONG(switch);
 LONG(fault); LONG(fault); LONG(fault); LONG(fault); LONG(fault); LONG(fault); LONG(switch);
 } > FLASH
 .text : { *(.text .text.*) *(.rodata .rodata.*) __flash_end = .; } > FLASH
 .data : { __data = .; *(.data .data.*) . = ALIGN(4); __edata = .; } > RAM AT> FLASH
 __load = LOADADDR(.data);
 .bss (NOLOAD) : { __bss = .; *(.bss .bss.*) *(COMMON) . = ALIGN(8); __ebss = .; } > RAM
 .stacks (NOLOAD) : { *(.stacks) } > RAM
 /DISCARD/ : { *(.ARM.exidx*) }
}

ASSERT(ADDR(.stacks)+SIZEOF(.stacks)<=0x20001800, "reserve 2K for MSP")
