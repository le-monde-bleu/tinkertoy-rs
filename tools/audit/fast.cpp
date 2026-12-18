// The two allocator headers define different global ResourceBlock types.
// Compile them as separate programs, as in the upstream test suites.
#include <cstdio>
#include <cstdint>
#include <MemoryAllocator/FastFixedSizeResourceAllocator.hpp>

int main() {
    ResourceBlock storage[3]{};
    FastFixedSizeResourceAllocator<ResourceBlock> pool;
    if (!pool.init(storage, sizeof storage)) return 1;
    auto a = pool.allocate();
    if (!a || !pool.allocate() || !pool.free(a)) return 2;
    auto c = pool.allocate();
    if (!c) return 3;
    printf("fast_reuse=%d\n", c == a);
}
