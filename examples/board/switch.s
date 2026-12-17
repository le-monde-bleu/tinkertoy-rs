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
    svc #0
.thumb_func
fault:
    b fault
.thumb_func
switch:
    // Only reset enters with MSP. All application exceptions use PSP.
    tst lr, #4
    bne 2f
    ldr r0, =0x20002000
    msr msp, r0
    bl boot
    b 3f
2:  mrs r0, psp
    stmdb r0!, {r4-r11}
    mrs r1, ipsr
    bl handle
3:  ldmia r0!, {r4-r11}
    msr psp, r0
    ldr lr, =0xfffffffd
    bx lr

