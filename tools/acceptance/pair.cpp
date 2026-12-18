#include <new>
#include <cstdint>
#include <Scheduler/Scheduler.hpp>
namespace E = Scheduler::EventHandlers;
struct Job : Scheduler::Schedulable, Listable<Job> {};
struct System;
namespace Scheduler::Traits {
template<> struct SchedulerTraits<System> { using Task=Job; };
}
struct System : Scheduler::Assembler<Scheduler::Policies::FIFO::Normal::LinkedListImp<Job>,
    E::TaskCreation::Cooperative::KeepRunningCurrent<System>,
    E::TaskBlocked::Common::RunNext<System>,
    E::TaskUnblocked::Cooperative::KeepRunningCurrentWithIdleTaskSupport<System>,
    E::TaskYielding::Common::RunNext<System>,
    E::TaskTermination::Common::RunNext<System>> {
    Job* getIdleTask() { return nullptr; }
};
struct State {
    System queue;
    Job jobs[COUNT];
    Job* current = jobs;
};
alignas(State) static unsigned char storage[sizeof(State)];
extern "C" unsigned step(unsigned op) {
    if (!op) { new (storage) State{}; return 0; }
    auto& s=*std::launder(reinterpret_cast<State*>(storage));
    auto& q=s.queue;
    auto& c=s.current;
    if (op<COUNT) c=q.onTaskCreated(c,s.jobs+op);
    else if(op==10) c=q.onTaskYielded(c);
    else if(op==11) c=q.onTaskBlocked(c);
    else if(op==12) c=q.onTaskFinished(c);
    else if(op>=20 && op<20+COUNT) c=q.onTaskUnblocked(c,s.jobs+(op-20));
    else return 255;
    return c ? c-s.jobs : 254;
}
