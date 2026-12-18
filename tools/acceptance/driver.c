#include <stdint.h>
#define REG(x) (*(volatile uint32_t *)(x))
extern unsigned step(unsigned);
__attribute__((noreturn)) void reset(void) {
    for (unsigned i=0; i<6144; i+=4) REG(0x20000000+i)=0;
    // Fill only below the current MSP, never overwrite the live frame.
    unsigned sp;
    __asm volatile("mov %0, sp" : "=r"(sp));
    for(unsigned i=0x20001800; i<sp; i+=4) REG(i)=0xa5a5a5a5;
    REG(0x4000d02c)=0x70;
    REG(0x4000d030)=0x301;
    for (;;) {
        while (REG(0x4000d018)&16) {}
        unsigned id=step(REG(0x4000d000)&255);
        while (REG(0x4000d018)&32) {}
        REG(0x4000d000)=id;
    }
}
