#include <zephyr.h>
#include <irq.h>

extern void run_task(unsigned id);
K_THREAD_STACK_ARRAY_DEFINE(stacks, 4, 1024);
static struct k_thread tasks[4];
static struct k_sem events[4];

static void uart_irq(const void *arg) {
    *(volatile unsigned *)0x4000d038 = 0;
    k_sem_give(&events[0]);
}
void enable_rx(void) {
    IRQ_CONNECT(6, 3, uart_irq, NULL, 0);
    irq_enable(6);
}
void await_rx(void) { k_sem_take(&events[0], K_FOREVER); }
void pause_ms(unsigned ms) { k_msleep(ms); }
void signal_task(unsigned id) { k_sem_give(&events[id]); }
void await_task(unsigned id) { k_sem_take(&events[id], K_FOREVER); }
static void entry(void *id, void *b, void *c) { run_task((unsigned)id); }
void main(void) {
    for (unsigned i = 0; i < 4; ++i) k_sem_init(&events[i], 0, 1);
    for (unsigned i = 0; i < 4; ++i) {
        k_thread_create(&tasks[i], stacks[i], K_THREAD_STACK_SIZEOF(stacks[i]),
                        entry, (void *)i, NULL, NULL, 4-i, 0, K_NO_WAIT);
    }
}

unsigned input_stack(void) { return (unsigned)stacks[0]; }
