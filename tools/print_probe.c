// Test-only AAPCS32 caller. The reference and the Rust kernel share no formatter.
#include "Print.h"

void _putchar(char byte) {
    volatile unsigned *uart = (volatile unsigned *)0x4000c000;
    while (uart[6] & 32) {}
    uart[0] = (unsigned char)byte;
}

static __attribute__((noinline)) int compare(const char *fmt, ...) {
    va_list args, copy;
    va_start(args, fmt);
    va_copy(copy, args);
    int expected = vprintf_(fmt, copy);
    va_end(copy);
    unsigned words[] = {(unsigned)fmt, (unsigned)&args};
    unsigned *cursor = words;
    register int result asm("r0") = 5;
    register unsigned **list asm("r1") = &cursor;
    asm volatile("svc 0" : "+r"(result), "+r"(list) :: "memory", "cc", "r2", "r3");
    va_end(args);
    return expected == result;
}

int compare_print(void) {
    char local[] = "stack";
    return compare("%+06d %#08x %#X %#o %#b %p %%\n", -123, 42, 127, 9, 5, (void *)0xabcd)
        && compare("%-6.3s %s %c %hhd %hu %ld %zu %td %i\n", local, "ROM", 'Q', 255, 65537, -22L, 4u, -7, 0)
        && compare("%*.*u %lld %llu %jx\n", -7, 4, 42u, -4294967297LL, 9000000000ULL, 0x123456789ULL)
        && compare("%.2f %.1F %.2e %.1E %.3g %.3G\n", 1.25, -3.5, 125.0, 0.125, 14.5, 12500000.0);
}
