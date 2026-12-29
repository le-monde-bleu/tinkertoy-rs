// ARM experiment only: same FIFO order, four permanent Gateway slots.
struct ArrayReady {
    using SchedulableTask = ThreadControlBlock;
    ThreadControlBlock* items[4]{};
    unsigned head = 0, len = 0;
    ThreadControlBlock* next() {
        if (!len) return nullptr;
        auto* task = items[head];
        head = (head + 1) & 3;
        --len;
        return task;
    }
    void ready(ThreadControlBlock* task) {
        if (len == 4) __builtin_trap();
        items[(head + len) & 3] = task;
        ++len;
    }
};
