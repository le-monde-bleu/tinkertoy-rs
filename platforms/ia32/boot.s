.section .multiboot,"a"
.long 0x1badb002, 0, -0x1badb002
.section .text
.global _start
_start:
    cli
    cld
    lgdt [gdtr]
    push 8
    lea eax,[flat_code]
    push eax
    retf
flat_code:
    mov ax,16
    mov ds,ax
    mov es,ax
    mov ss,ax
    mov fs,ax
    mov gs,ax
    lea esp,[stack_a_top]

    lea eax,[tss]
    mov [tss_desc+2],ax
    shr eax,16
    mov [tss_desc+4],al
    mov [tss_desc+7],ah
    lea eax,[ring0_top]
    mov [tss+4],eax
    mov word ptr [tss+8],16
    mov word ptr [tss+102],104
    mov ax,40
    ltr ax
