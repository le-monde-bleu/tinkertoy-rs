#include <cstdio>
#include <Scheduler/Scheduler.hpp>
struct Plain {};
struct App;
namespace Scheduler::Traits {
template<> struct SchedulerTraits<App> { using Task = Plain; };
}
using Fifo = Scheduler::Policies::FIFO::Normal::StlQueueImp<Plain>;
#if CASE == 1
struct App : Scheduler::Assembler<Fifo> {};
static_assert(Scheduler::ProvidesTimerInterruptHandler<App>, "missing_timer");
#elif CASE == 2
using High = Scheduler::Policies::PrioritizedSingleQueue::Normal::StlPriorityQueueImp<Plain>;
High policy;
#else
struct App : Scheduler::Assembler<Fifo,Scheduler::EventHandlers::TimerInterrupt::Cooperative::KeepRunningCurrent<App>> {};
static_assert(Scheduler::ProvidesTimerInterruptHandler<App>);
#endif
