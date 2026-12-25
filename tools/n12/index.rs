// Test-only const index. Fall back to the original lookup for sparse namespaces.
const fn slot(r: Request) -> usize {
    match r {
        Request::Receive => 0,
        Request::Tick => 1,
        Request::Service(n) if n >= 16 => n as usize - 14,
        _ => usize::MAX,
    }
}
const fn index<S: System>() -> Option<[Option<(u8, Action)>; 10]> {
    let mut a = [None; 10];
    let mut i = 0;
    while i < S::TABLE.len() {
        let Binding(r, mask, action) = S::TABLE[i];
        let n = slot(r);
        if n >= a.len() {
            return None;
        }
        a[n] = Some((mask, action));
        i += 1;
    }
    Some(a)
}
fn lookup<S: System>(r: Request, caller: usize) -> Option<Action> {
    if let Some(a) = const { index::<S>() } {
        let (mask, action) = (*a.get(slot(r))?)?;
        (mask & (1 << caller) != 0).then_some(action)
    } else {
        S::TABLE
            .iter()
            .find(|b| b.0 == r && b.1 & (1 << caller) != 0)
            .map(|b| b.2)
    }
}
