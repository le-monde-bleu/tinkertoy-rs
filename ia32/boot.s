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
    lea eax,[gate]
    mov word ptr [idt+2040],ax
    mov dword ptr [idt+2042],0x8e000008
    shr eax,16
    mov word ptr [idt+2046],ax
    lidt [idtr]
    // Synthesize the initial frame for task B.
    mov ebx,esp
    lea esp,[stack_b_top]
    push 2
    push 8
    lea eax,[second]
    push eax
    pushad
    mov [other],esp
    mov esp,ebx
    mov ebp,0x4242
    mov eax,1
    lea edx,[argument]
    int 255
    cmp eax,42
    jne fail
    cmp ebp,0x4242
    jne fail
    mov eax,3
    int 255
    jmp stop
second:
    mov eax,2
    lea edx,[argument]
    int 255
fail:
    mov al,70
    mov dx,0x3f8
    out dx,al
stop:
    hlt
    jmp stop
gate:
    pushad
    mov eax,esp
    lea esp,[kernel_top]
    sub esp,12
    push eax
    call route
    mov esp,eax
    popad
    iretd
.section .rodata
.balign 8
gdt:
    .quad 0,0x00cf9a000000ffff,0x00cf92000000ffff
    .quad 0x00cffa000000ffff,0x00cff2000000ffff
gdtr:
    .word 39
    .long gdt
idtr:
    .word 2047
    .long idt
argument:
    .long 41
.section .bss
.balign 16
idt: .skip 2048
.global other
other: .skip 16
.skip 4096
stack_a_top:
.skip 4096
stack_b_top:
.skip 4096
kernel_top:


