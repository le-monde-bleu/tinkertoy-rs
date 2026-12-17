ENTRY(reset)
MEMORY {
 FLASH : ORIGIN = 0, LENGTH = 64K
 RAM : ORIGIN = 0x20000000, LENGTH = 8K
}
SECTIONS {
 .vectors : {
 LONG(0x20002000); LONG(reset);
 LONG(fault); LONG(fault); LONG(fault); LONG(fault); LONG(fault);
 LONG(0); LONG(0); LONG(0); LONG(0); LONG(switch);
 LONG(fault); LONG(0); LONG(fault); LONG(switch);
 LONG(fault); LONG(fault); LONG(fault); LONG(fault); LONG(fault); LONG(fault); LONG(switch);
 } > FLASH
 .text : { *(.text .text.*) *(.rodata .rodata.*) } > FLASH
 .data : { *(.data .data.*) } > RAM AT> FLASH
 .bss (NOLOAD) : { *(.bss .bss.*) *(COMMON) . = ALIGN(8); } > RAM
 .stacks (NOLOAD) : { *(.stacks) } > RAM
 /DISCARD/ : { *(.ARM.exidx*) }
}
ASSERT(SIZEOF(.data)==0, "startup assumes no initialized data")
ASSERT(ADDR(.stacks)+SIZEOF(.stacks)<=0x20001800, "reserve 2K for MSP")
