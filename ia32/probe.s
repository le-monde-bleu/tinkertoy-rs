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
