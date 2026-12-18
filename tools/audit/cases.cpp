// Host-only probes of pinned headers. No changes to the reference sources.
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <Scheduler/Policy/FIFO.hpp>
#include <Scheduler/EventHandler/TaskSelfPriorityChangedHandler.hpp>
#include <Scheduler/EventHandler/TaskUnblockedHandler.hpp>
#include <MemoryAllocator/FixedSizeResourceAllocator.hpp>

#include <Scheduler/Constraint/Schedulable.hpp>
#include <Scheduler/Constraint/QuantumSpecifier.hpp>
#include <Scheduler/EventHandler/TaskQuantumUsedUpHandler.hpp>
#include <Scheduler/EventHandler/TimerInterruptHandler.hpp>
struct Job: Scheduler::Schedulable {
    using Tick = unsigned;
    using Priority = unsigned;
    unsigned left = 2, level = 0;
    void tick() { --left; }
    bool hasUsedUpTimeAllotment() { return !left; }
    void allocateTicks(unsigned n) { left = n; }
    const Priority& getPriority() const { return level; }
};
struct Slice { unsigned operator()(unsigned) const { return 2; } };
struct ClockRun;
namespace Scheduler::Traits {
template<> struct SchedulerTraits<ClockRun> { using Task = Job; };
}
struct ClockRun : Scheduler::Policies::FIFO::Normal::StlQueueImp<Job>,
    Scheduler::EventHandlers::TimerInterrupt::Preemptive::KeepRunningCurrentWithAutoRechargeOnQuantumUsedUp<ClockRun, Slice> {};
struct Run;
namespace Scheduler::Traits {
template<> struct SchedulerTraits<Run> { using Task = int; };
}
struct Run : Scheduler::Policies::FIFO::Normal::StlQueueImp<int>,
             Scheduler::EventHandlers::TaskSelfPriorityChanged::Preemptive::Balance<Run>,
             Scheduler::EventHandlers::TaskUnblocked::Preemptive::RunNextWithIdleTaskSupport<Run> {
    int idle = -1;
    int* getIdleTask() { return &idle; }
};

int main() {
    int a = 0, b = 1;
    ClockRun clock;
    Job x, y;
    clock.ready(&y);
    printf("tick_first=%d\n", clock.onTimerInterrupt(&x) == &x);
    printf("tick_left=%u\n", x.left);
    printf("tick_switch=%d\n", clock.onTimerInterrupt(&x) == &y);
    printf("tick_recharge=%u\n", x.left);
    Run equal;
    equal.ready(&b); // A has just lowered its level to that of waiting B.
    printf("self_lower_equal=%d\n", *equal.onTaskPriorityChanged(&a));
    Run wake;
    printf("wake_equal=%d\n", *wake.onTaskUnblocked(&a, &b));
    Run group;
    int c = 2;
    group.onTaskUnblocked(nullptr, &b);
    group.onTaskUnblocked(nullptr, &c);
    printf("group_first=%d\n", *group.onTaskUnblocked(&a, nullptr));
    printf("group_second=%d\n", *group.next());
    printf("group_third=%d\n", *group.next());
    Run idle;
    printf("wake_idle=%d\n", *idle.onTaskUnblocked(idle.getIdleTask(), &b));
    Run fifo;
    fifo.ready(&a);
    fifo.ready(&b);
    printf("fifo=%d\n", *fifo.next());
    printf("align3=%zu\n", ConstantAligner<3>{}(4));
    printf("align8=%zu\n", ConstantAligner<8>{}(9));
    uint64_t wide[65]{};
    FixedSizeResourceAllocator<uint64_t,65> many;
    if (!many.init(wide, sizeof wide)) return 2;
    int count = 0;
    while (count < 66 && many.allocate()) ++count;
    printf("capacity=%d\n", count);
    if (count == 65 && many.free(&wide[33])) {
        printf("reuse33=%d\n", many.allocate() == &wide[33]);
    }
    uint64_t storage[4]{};
    FixedSizeResourceAllocator<uint64_t,4> pool;
    if (!pool.init(storage,sizeof storage)) return 1;
    printf("small=%d\n", pool.allocate(4)!=nullptr);
    printf("exact=%d\n", pool.allocate(8)!=nullptr);
}
