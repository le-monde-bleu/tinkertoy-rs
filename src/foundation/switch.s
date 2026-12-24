.syntax unified
.thumb
.section .text.start,"ax"
.global reset, switch, fault
.thumb_func
reset:
    ldr r0, =0x20000000
    ldr r1, =0x20002000
    ldr r2, =0xa5a5a5a5
1:  str r2, [r0], #4
    cmp r0, r1
    blo 1b
    ldr r0, =__data
    ldr r1, =__edata
    ldr r2, =__load
4:  cmp r0, r1
    bhs 5f
    ldr r3, [r2], #4
    str r3, [r0], #4
    b 4b
5:  ldr r0, =__bss
    ldr r1, =__ebss
    movs r2, #0
6:  cmp r0, r1
    bhs 7f
    str r2, [r0], #4
    b 6b
7:  svc #0
.thumb_func
fault:
    b fault
.thumb_func
switch:
    // Only reset enters with MSP. All application exceptions use PSP.
    tst lr, #4
    bne 2f
    .ifdef TT_IRQ
    // Boot SVC returns to thread mode. Reject handler-mode reentry.
    tst lr, #8
    beq fault
    .endif
    ldr r0, =0x20002000
    msr msp, r0
    bl boot
    b 3f
2:  mrs r0, psp
    .ifdef TT_GUARD
    // r0-r3 are already in the hardware frame. Do not touch the task stack.
    .global tt_check
tt_check:
    ldr r1, =TT_WINDOW
    ldmia r1, {r2,r3}
    cmp r0,r2
    blo fault
    cmp r0,r3
    bhi fault
    tst r0,#3
    bne fault
    .global tt_save
tt_save:
    .endif
    stmdb r0!, {r4-r11}
    mrs r1, ipsr
    bl handle
3:  ldmia r0!, {r4-r11}
    msr psp, r0
    ldr lr, =0xfffffffd
    bx lr

