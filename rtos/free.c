#include "FreeRTOS.h"
#include "task.h"
#include "event_groups.h"

extern void run_task(unsigned id);
extern void vPortSVCHandler(void), xPortPendSVHandler(void), xPortSysTickHandler(void);
extern unsigned __data, __edata, __load, __bss, __ebss;
static StaticTask_t tasks[5];
static StackType_t idle[128], stacks[4][256];
static StaticEventGroup_t group;
static EventGroupHandle_t events;
static TaskHandle_t receiver;
void enable_rx(void) {
    receiver = xTaskGetCurrentTaskHandle();
    *(volatile uint8_t *)0xe000e406 = 192;
    *(volatile unsigned *)0xe000e100 = 1u << 6;
}
void await_rx(void) { ulTaskNotifyTake(pdTRUE, portMAX_DELAY); }
static void uart_irq(void) {
    *(volatile unsigned *)0x4000d038 = 0;
    BaseType_t ready = pdFALSE;
    vTaskNotifyGiveFromISR(receiver, &ready);
    portYIELD_FROM_ISR(ready);
}

void vApplicationGetIdleTaskMemory(StaticTask_t **task, StackType_t **stack, uint32_t *n) {
    *task = &tasks[4];
    *stack = idle;
    *n = 128;
}
void pause_ms(unsigned n) { vTaskDelay(pdMS_TO_TICKS(n)); }
void signal_task(unsigned id) { xEventGroupSetBits(events, 1u << id); }
void await_task(unsigned id) {
    xEventGroupWaitBits(events, 1u << id, pdTRUE, pdTRUE, portMAX_DELAY);
}
static void entry(void *id) { run_task((unsigned)id); }
static void reset(void) {
    unsigned *src = &__load;
    for (unsigned *p = &__data; p < &__edata;) *p++ = *src++;
    for (unsigned *p = &__bss; p < &__ebss;) *p++ = 0;
    events = xEventGroupCreateStatic(&group);
    for (unsigned i = 0; i < 4; ++i) {
        xTaskCreateStatic(entry, "iot", 256, (void *)i, i+1, stacks[i], &tasks[i]);
    }
    vTaskStartScheduler();
    for (;;) {}
}
__attribute__((section(".vectors"),used))
const uintptr_t vectors[23] = {
    [0]=0x20002000, [1]=(uintptr_t)reset, [11]=(uintptr_t)vPortSVCHandler,
    [14]=(uintptr_t)xPortPendSVHandler, [15]=(uintptr_t)xPortSysTickHandler,
    [22]=(uintptr_t)uart_irq
};

unsigned input_stack(void) { return (unsigned)stacks[0]; }
