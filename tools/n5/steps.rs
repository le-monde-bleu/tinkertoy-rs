// Capacity is probed via real submissions; the owner labels are the
// reference interpretation of the public results, not private state reads.
fn witness() {
    let mut data = [[0]; 2];
    let mut s = WithQueue::<2, Ring<Key>>::new(&mut data);
    for (op, id, value, accepted, owner) in [
        (1, 1, 0, true, "producer"),
        (6, 1, 0, true, "cancelled-loan"),
        (1, 2, 0, false, "cancelled-loan"),
        (2, 1, 78, true, "late-write"),
        (3, 1, 0, true, "stopped"),
        (1, 2, 0, false, "stopped"),
        (4, 1, 0, true, "returned"),
        (1, 2, 0, true, "producer"),
        (4, 1, 0, false, "producer"),
        (2, 2, 79, true, "written"),
        (5, 2, 0, true, "notified"),
        (3, 2, 0, true, "stopped"),
        (4, 2, 0, true, "consumer"),
    ] {
        let ok = s.command(op, id, value);
        assert_eq!(ok, accepted);
        println!("@ {op} {id} {value} {ok} {owner}");
    }
    let mut pool = Storage::default();
    let a = pool.put(1).unwrap();
    let b = pool.put(2).unwrap();
    let mut called = false;
    assert_eq!(
        s.try_consume(2, |v| {
            called = true;
            assert_eq!(v, 79);
            pool.put(v)
        }),
        None
    );
    assert!(called && !s.command(1, 3, 0));
    println!("@ stage refused retained=79 available=0");
    assert_eq!(pool.take(b), Some(2));
    let (value, slot) = s.try_consume(2, |v| pool.put(v)).unwrap();
    assert_eq!(
        (value, pool.take(slot), pool.take(a)),
        (79, Some(79), Some(1))
    );
    assert_eq!(s.try_consume(2, Some), None);
    assert!(s.command(1, 3, 0));
    println!("@ stage accepted visible=79 next=3");
}
