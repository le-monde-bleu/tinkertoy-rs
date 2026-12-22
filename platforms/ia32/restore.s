    call setup
    lidt [idtr]
    mov esp,eax
    popad
    iretd
