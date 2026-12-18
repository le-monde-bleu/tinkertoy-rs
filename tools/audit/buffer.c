#include <stdio.h>
#include <string.h>
#include "Print.h"
#undef printf
void _putchar(char c) { (void)c; }
int main(void) {
    char embedded[4];
    int count = snprintf_(embedded, sizeof embedded, "A%cB", 0);
    printf("embedded=%d:%02x%02x%02x%02x\n", count, embedded[0], embedded[1], embedded[2], embedded[3]);
    int sizes[] = {0, 1, 4, 7, 8};
    for (unsigned i = 0; i < sizeof sizes / sizeof *sizes; ++i) {
        char buf[8];
        memset(buf, '!', sizeof buf);
        int n = sizes[i];
        int len = snprintf_(buf, n, "%+06d", -123);
        printf("buf%d=%d:", n, len);
        for (unsigned j = 0; j < sizeof buf; ++j) printf("%02x", (unsigned char)buf[j]);
        puts("");
    }
}
