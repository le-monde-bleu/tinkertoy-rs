#include <sys/types.h>
#include <cstring>
#include <concepts>
#include <Execution/Common/TaskControlBlockComponents.hpp>
namespace T = TaskControlBlockComponents;
struct Base: T::DedicatedNonRecyclableStackSupport<Base> {};
struct Id: T::DedicatedNonRecyclableStackSupport<Id>,
           T::UniqueNumericIdentifierSupport<Id,UInt32> {};
struct Both: T::DedicatedNonRecyclableStackSupport<Both>,
             T::UniqueNumericIdentifierSupport<Both,UInt32>,
             T::PriorityLevelSupport<Both,UInt32> {};
extern "C" {
    char stack_only[sizeof(Base)];
    char with_id[sizeof(Id)];
    char with_both[sizeof(Both)];
}
