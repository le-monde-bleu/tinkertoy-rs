.section .multiboot,"a"
.long 0x1badb002, 0, -0x1badb002
.section .text
.global _start
_start:
    cli
    cld
    lgdt [gdtr]
    // Establish a known flat stack before the first far-return push.
    mov ax,16
    mov ss,ax
    lea esp,[stack_a_top]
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
    .ifdef APP
    call setup
    lidt [idtr]
    mov esp,eax
    popad
    iretd
    .else
    mov ebx,esp
    lea esp,[stack_b_top]
    push 2
    push 8
    lea eax,[second]
    push eax
    pushad
    mov eax,esp
    mov esp,ebx
    sub esp,12
    push eax
    call setup
    add esp,16
    lidt [idtr]
    int3
    mov ebp,0x4242
    mov eax,1
    push 41
    mov edx,esp
    int 255
    add esp,4
    cmp eax,42
    jne fail
    cmp ebp,0x4242
    jne fail
    mov eax,3
    int 255
    sti
    // IRQ0 must preempt A and dispatch B before A can continue.
wait_tick:
    hlt
    cmp byte ptr [done],1
    jne wait_tick
    cli
    mov ax,35
    mov ds,ax
    mov es,ax
    push 35
    lea eax,[user_top]
    push eax
    push 0x202
    push 27
    lea eax,[user]
    push eax
    iretd
second:
    mov eax,2
    int 255
    mov eax,4
    int 255
    jmp fail
user:
    // i386 va_list is an argument pointer, without AAPCS32 cursor indirection.
    // "R3:%d" followed by a NUL.
    push 0x64
    push 0x253a3352
    mov ecx,esp
    push 43
    mov ebx,esp
    push ebx
    push ecx
    mov edx,esp
    mov eax,5
    int 255
    cmp eax,5
    jne fail
    mov eax,6
    int 255
    cmp eax,43
    jne fail
wait_uart:
    mov eax,7
    int 255
    test eax,eax
    jz wait_uart
    ud2
fail:
    ud2
    .endif

// Each stub passes its vector separately to preserve Context.hpp layout.
// Faults carrying an error code never return and do not consume Context.
.macro vector n
    .section .rodata
    .long stub\n
    .section .text
stub\n:
    cli
    .ifdef TT_IRQ
    // Faults and NMI must not reset a live dispatcher's kernel stack.
    .if \n < 32
1:  hlt
    jmp 1b
    .endif
    .endif
    .ifdef TT_GUARD
    .if \n == 255
    .global tt_check
tt_check:
    cmp esp,[TT_WINDOW]
    jb tt_stop
    cmp esp,[TT_WINDOW+4]
    ja tt_stop
    test esp,3
    jnz tt_stop
    .global tt_save
tt_save:
    .endif
    .endif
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
.ifdef TT_GUARD
tt_stop:
    jmp tt_stop
.endif
enter:
    .ifdef TT_IRQ
    // A synchronous trap in the dispatcher must not reset its active stack.
    cmp esp,offset ring0_top
    jb 1f
    cmp esp,offset kernel_top
    ja 1f
2:  hlt
    jmp 2b
1:
    .endif
    cld
    mov eax,esp
    lea esp,[kernel_top]
    sub esp,8
    push ecx
    push eax
    call route
    mov esp,eax
    popad
    iretd
.global bcmp, memmove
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
.global user_top,stack_a_top
.section .bss
.balign 16
.global idt,done
idt: .skip 2048
done: .skip 16
tss: .skip 112
.skip 4096
stack_a_top:
.skip 4096
stack_b_top:
.skip 4096
user_top:
.skip 4096
ring0_top:
.skip 8192
kernel_top:
