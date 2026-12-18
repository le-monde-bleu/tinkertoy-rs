// Host-only probes of pinned headers. No changes to the reference sources.
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <Scheduler/Policy/FIFO.hpp>
#include <Scheduler/EventHandler/TaskSelfPriorityChangedHandler.hpp>
#include <Scheduler/EventHandler/TaskUnblockedHandler.hpp>
#include <MemoryAllocator/FixedSizeResourceAllocator.hpp>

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
    Run equal;
    equal.ready(&b); // A has just lowered its level to that of waiting B.
    printf("self_lower_equal=%d\n", *equal.onTaskPriorityChanged(&a));
    Run wake;
    printf("wake_equal=%d\n", *wake.onTaskUnblocked(&a, &b));
    Run idle;
    printf("wake_idle=%d\n", *idle.onTaskUnblocked(idle.getIdleTask(), &b));
    Run fifo;
    fifo.ready(&a);
    fifo.ready(&b);
    printf("fifo=%d\n", *fifo.next());
    printf("align3=%zu\n", ConstantAligner<3>{}(4));
    printf("align8=%zu\n", ConstantAligner<8>{}(9));
    uint64_t storage[4]{};
    FixedSizeResourceAllocator<uint64_t,4> pool;
    if (!pool.init(storage,sizeof storage)) return 1;
    printf("small=%d\n", pool.allocate(4)!=nullptr);
    printf("exact=%d\n", pool.allocate(8)!=nullptr);
}
