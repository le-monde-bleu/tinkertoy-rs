#include <sys/types.h>
#include <cstring>
#include <cstdio>
#include <cstdint>
#include <deque>
#include <Scheduler/Scheduler.hpp>
#include <MemoryAllocator/BinaryBuddyAllocator.hpp>
#include <Execution/Common/TaskControlBlockComponents.hpp>
#include <Execution/SimpleThreadBased/KernelServiceRoutines.hpp>
namespace T = TaskControlBlockComponents;
namespace K = KernelServiceRoutines::CreateThread::KPI;
struct Task: Scheduler::Schedulable, T::UniqueNumericIdentifierSupport<Task,UInt32>,
             T::PriorityLevelSupport<Task,unsigned>, T::StateSupport<Task,unsigned> {
    using Priority=unsigned;
    // Scheduler requires a const getter. Execution provides a non-const one.
    using Base=T::PriorityLevelSupport<Task,unsigned>;
    const unsigned& getPriority()const{return const_cast<Task*>(this)->Base::getPriority();}
};
struct Life;
namespace Scheduler::Traits {
template<> struct SchedulerTraits<Life>{using Task=::Task;};
}
namespace E=Scheduler::EventHandlers;
struct Life:Scheduler::Assembler<Scheduler::Policies::PrioritizedSingleQueue::Normal::StlPriorityQueueImp<Task>,
    E::TaskCreation::Preemptive::RunHigherPriority<Life>, E::TaskBlocked::Common::RunNext<Life>,
    E::TaskUnblocked::Preemptive::RunNextWithIdleTaskSupport<Life>,E::TaskTermination::Common::RunNext<Life>> {
    ::Task* getIdleTask(){return nullptr;}
};
static void life(){
    Life s;
    Task a,b;
    K::TaskInitializerBuilderWithArgs<Task,K::AssignUniqueIdentifier<Task>,K::AssignPriority<Task>> init;
    init(&a,0u,1u);
    for(unsigned n=0;n<6;++n){
        init(&b,1u,3u);
        auto record=[&](Task* t){
            printf(",%u%u%u%u",t->getUniqueIdentifier(),b.getPriority(),a.getState(),b.getState());
        };
        printf("life%u",n);
        auto cur=s.onTaskCreated(&a,&b);a.setState(1);b.setState(2);record(cur);
        cur=s.onTaskBlocked(cur);a.setState(2);b.setState(3);record(cur);
        cur=s.onTaskUnblocked(cur,&b);a.setState(1);b.setState(2);record(cur);
        cur=s.onTaskFinished(cur);a.setState(2);b.setState(0);record(cur);
        puts("");
    }
}
using Buddy = BinaryBuddyAllocator<4,16>;
OSDeclareMemoryAllocatorWithKernelServiceRoutines(Buddy, book)

struct Job : Scheduler::Schedulable {
    using Priority=unsigned;
    unsigned id, level;
    Job(unsigned i,unsigned l):id(i),level(l){}
    const Priority& getPriority()const{return level;}
};
using Policy=Scheduler::Policy<Job>;
static int made,freed;
struct Queue : Policy {
    bool desc;
    std::deque<Job*> items;
    explicit Queue(bool d):desc(d){++made;}
    ~Queue(){++freed;}
    Job* next() override {
        if(items.empty())return nullptr;
        auto x=items.front();items.pop_front();return x;
    }
    void ready(Job* j) override {
        auto it=items.begin();
        while(it!=items.end() && (!desc||(*it)->id>=j->id))++it;
        items.insert(it,j);
    }
};
struct Maker {
    static Policy* create(const unsigned& l){return new Queue(l==3);}
    static void destroy(Policy* p){delete p;}

};
int main(){
    life();
    {
        #ifdef NORMAL
        Scheduler::Policies::PrioritizedMultiQueue::Normal::StlMapImp<Job,Maker> q;
#else
        Scheduler::Policies::PrioritizedMultiQueue::Virtual::StlMapImp<Job,Maker> q;
#endif
        Job jobs[]={{0,1},{1,1},{2,3},{3,3}};
        for(int n=0;n<2;++n){
            printf("order%d,",n);
            for(auto& j:jobs)q.ready(&j);
            while(auto j=q.next())printf("%u",j->id);
            printf(",%d,%d\n",made,freed);
        }
    }
    printf("drop,%d,%d\n",made,freed);
    alignas(16) unsigned char arena[256]{};
    if(!book.init(arena,sizeof arena))return 1;
    void* slots[16]{};
    unsigned id,size;
    while(scanf("%u %u",&id,&size)==2){
        if(size){
            slots[id]=kmalloc(size);
            printf("alloc,%u,%u,%d\n",id,size,slots[id]?int(static_cast<unsigned char*>(slots[id])-arena):-1);
        }else{
            if(slots[id])kfree(slots[id]);slots[id]=nullptr;
            printf("free,%u\n",id);
        }
    }
}
