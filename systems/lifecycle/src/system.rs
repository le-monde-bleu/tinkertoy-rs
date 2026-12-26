// Native recipe. With sparse use --features bounded-sparse.
lifecycle! {
    memory: free_list, constant(8),
    ready: lazy, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, terminate
}
