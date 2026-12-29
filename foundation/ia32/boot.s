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
    sub esp,8
    lea eax,[tt_stacks]
    push eax
    lea eax,[tt_state]
    push eax
    call tt_boot
    lidt [idtr]
    mov esp,eax
    popad
    iretd
// Each stub passes its vector separately to preserve Context.hpp layout.
// Faults carrying an error code never return and do not consume Context.
.macro vector n
    .section .rodata
    .long stub\n
    .section .text
stub\n:
    cli
    pushad
    mov ecx,\n
    jmp enter
.endm
.section .rodata
.global vectors
vectors:
.irp v,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,255
    vector \v
.endr
.section .text
enter:
    cld
    mov eax,esp
    lea esp,[kernel_top]
    push ecx
    push eax
    lea eax,[tt_stacks]
    push eax
    lea eax,[tt_state]
    push eax
    call tt_trap
    mov esp,eax
    popad
    iretd
.global bcmp, memmove
.section .text.bcmp,"ax"
bcmp:
    push esi
    push edi
    mov esi,[esp+12]
    mov edi,[esp+16]
    mov ecx,[esp+20]
    xor eax,eax
    repe cmpsb
    setne al
    pop edi
    pop esi
    ret
.section .text.memmove,"ax"
memmove:
    mov eax,[esp+4]
    cmp eax,[esp+8]
    jbe memcpy
    push esi
    push edi
    mov ecx,[esp+20]
    lea edi,[eax+ecx-1]
    mov esi,[esp+16]
    lea esi,[esi+ecx-1]
    std
    rep movsb
    cld
    pop edi
    pop esi
    ret
.global memcpy
.section .text.memcpy,"ax"
memcpy:
    push esi
    push edi
    mov edi,[esp+12]
    mov esi,[esp+16]
    mov ecx,[esp+20]
    mov eax,edi
    rep movsb
    pop edi
    pop esi
    ret
.global memset
.section .text.memset,"ax"
memset:
    push edi
    mov edi,[esp+8]
    mov eax,[esp+12]
    mov ecx,[esp+16]
    rep stosb
    mov eax,[esp+8]
    pop edi
    ret
.section .data
.balign 8
gdt:
    .quad 0,0x00cf9a000000ffff,0x00cf92000000ffff
    .quad 0x00cffa000000ffff,0x00cff2000000ffff
tss_desc:
    .quad 0x0000890000000067
gdtr:
    .word 47
    .long gdt
idtr:
    .word 2047
    .long idt
.global stack_a_top
.section .bss
.balign 16
.global idt
idt: .skip 2048
tss: .skip 112
.skip 4096
stack_a_top:
.skip 4096
ring0_top:
.skip 8192
kernel_top:
