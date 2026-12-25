// Native recipe. With sparse use --features alloc or --features buddy-heap.
lifecycle! {
    memory: free_list, constant(8),
    ready: lazy, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, terminate
}
