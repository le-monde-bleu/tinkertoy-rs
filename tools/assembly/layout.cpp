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
struct Explicit: T::DedicatedNonRecyclableStackSupport<Explicit>,
                 T::UniqueNumericIdentifierSupport<Explicit,UInt32>,
                 T::PriorityLevelSupport<Explicit,UInt32>,
                 T::StateSupport<Explicit,UInt8> {};
struct Packed: T::DedicatedNonRecyclableStackSupport<Packed>,
               T::UniqueNumericIdentifierSupportWithoutDeclaration<Packed,UInt8>,
               T::PriorityLevelSupportWithoutDeclaration<Packed,UInt8>,
               T::StateSupportWithoutDeclaration<Packed,UInt8> {
    UInt8 identifier:4, priority:2, state:2;
};
extern "C" {
    char task_state[sizeof(Explicit)];
    char task_packed[sizeof(Packed)];
    char stack_only[sizeof(Base)];
    char with_id[sizeof(Id)];
    char with_both[sizeof(Both)];
}
