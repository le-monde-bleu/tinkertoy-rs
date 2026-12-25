#[cfg(all(not(feature = "linked"), not(feature = "buddy"), not(feature = "kill")))]
lifecycle! {
    memory: free_list, constant(8),
    ready: lazy, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, terminate
}

#[cfg(all(not(feature = "linked"), not(feature = "buddy"), feature = "kill"))]
lifecycle! {
    memory: free_list, constant(8),
    ready: lazy, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, kill
}

#[cfg(all(not(feature = "linked"), feature = "buddy", not(feature = "kill")))]
lifecycle! {
    memory: buddy, constant(8),
    ready: lazy, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, terminate
}

#[cfg(all(not(feature = "linked"), feature = "buddy", feature = "kill"))]
lifecycle! {
    memory: buddy, constant(8),
    ready: lazy, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, kill
}

#[cfg(all(feature = "linked", not(feature = "buddy"), not(feature = "kill")))]
lifecycle! {
    memory: free_list, constant(8),
    ready: linked, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, terminate
}

#[cfg(all(feature = "linked", not(feature = "buddy"), feature = "kill"))]
lifecycle! {
    memory: free_list, constant(8),
    ready: linked, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, kill
}

#[cfg(all(feature = "linked", feature = "buddy", not(feature = "kill")))]
lifecycle! {
    memory: buddy, constant(8),
    ready: linked, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, terminate
}

#[cfg(all(feature = "linked", feature = "buddy", feature = "kill"))]
lifecycle! {
    memory: buddy, constant(8),
    ready: linked, drop, 4, round_robin, true,
    events: Higher, Balance, Keep, Balance, countdown(2),
    task: packed, checked, count, kill
}

