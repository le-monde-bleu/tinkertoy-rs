#include <cstdio>
#include <cstdint>
#include <type_traits>
#include <Scheduler/Scheduler.hpp>
namespace E = Scheduler::EventHandlers;
namespace P = Scheduler::Policies;
struct Job: Scheduler::Schedulable {
    using Priority = unsigned;
    using Tick = unsigned;
    unsigned id, level, left = 2;
    Job(unsigned id, unsigned level): id(id), level(level) {}
    const Priority& getPriority() const { return level; }
    void tick() { --left; }
    bool hasUsedUpTimeAllotment() { return left == 0; }
    void allocateTicks(unsigned ticks) { left = ticks; }
};
struct Slice { unsigned operator()(unsigned) const { return 2; } };
template<int I> struct System;
namespace Scheduler::Traits {
template<int I> struct SchedulerTraits<System<I>> { using Task = Job; };
}
template<int I> using Queue = std::conditional_t<(I&1)!=0,
    P::PrioritizedSingleQueue::Normal::StlPriorityQueueImp<Job>,
    P::FIFO::Normal::StlQueueImp<Job>>;
template<int I> using Creation = std::conditional_t<(I&2)!=0,
    E::TaskCreation::Preemptive::RunHigherPriority<System<I>>,
    E::TaskCreation::Cooperative::KeepRunningCurrent<System<I>>>;
template<int I> using Wake = std::conditional_t<(I&4)!=0,
    E::TaskUnblocked::Preemptive::RunNextWithIdleTaskSupport<System<I>>,
    E::TaskUnblocked::Cooperative::KeepRunningCurrentWithIdleTaskSupport<System<I>>>;
template<int I> using Timer = std::conditional_t<(I/8)==0,
    E::TimerInterrupt::Cooperative::KeepRunningCurrent<System<I>>,
    std::conditional_t<(I/8)==1,E::TimerInterrupt::Preemptive::RunNext<System<I>>,
    E::TimerInterrupt::Preemptive::KeepRunningCurrentWithAutoRechargeOnQuantumUsedUp<System<I>,Slice>>>;
template<int I> struct System: Scheduler::Assembler<Queue<I>,Creation<I>,Wake<I>,Timer<I>,
    E::TaskBlocked::Common::RunNext<System<I>>,E::TaskYielding::Common::RunNext<System<I>>,
    E::TaskTermination::Common::RunNext<System<I>>> {
    Job* getIdleTask(){ return nullptr; }
};

template<int I> void probe(){
    System<I> s;
    Job a(0,1), b(1,3), c(2,2), d(3,0);
    Job* cur = &a;
    printf("%d,",I);
    auto step = [&](Job* next){ cur=next; printf("%u",cur->id); };
    step(s.onTaskCreated(cur,&b));
    step(s.onTaskCreated(cur,&c));
    step(s.onTaskCreated(cur,&d));
    Job* saved=cur;
    step(s.onTaskBlocked(cur));
    step(s.onTaskUnblocked(cur,saved));
    for(int i=0;i<3;++i) step(s.onTimerInterrupt(cur));
    step(s.onTaskYielded(cur));
    for(int i=0;i<3;++i) step(s.onTaskFinished(cur));
    printf(",%u%u%u%u\n",a.left,b.left,c.left,d.left);
    if constexpr(I<23) probe<I+1>();
}
int main(){probe<0>();}
