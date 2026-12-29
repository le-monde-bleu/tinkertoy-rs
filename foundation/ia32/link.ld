ENTRY(_start)
SECTIONS {
 . = 0x100000;
 .text : { KEEP(*(.multiboot)) *(.text .text.*) }
 .rodata : { *(.rodata .rodata.*) }
 .data : { *(.data .data.*) }
 .bss : { *(.stacks) *(.bss .bss.*) }
 /DISCARD/ : { *(.eh_frame*) *(.comment) }
}
