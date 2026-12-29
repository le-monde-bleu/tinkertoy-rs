use tt_modules::scheduler::{assembly::*, State};
pub fn sample(mut submit: impl FnMut(u32) -> u32) {
    assert_eq!(submit(35), 0);
    assert_eq!(submit(85), 1);
}
// Logical jobs share a worker. Job numbers never become machine slots.
pub fn select(s: &mut (impl Schedule<2, 4, true> + Handle<Create>), priority: usize) -> usize {
    let job = usize::from(s.current().is_some());
    let chosen = s.send(Create(job, priority)).unwrap().unwrap();
    assert_eq!(s.current(), Some(chosen));
    assert_eq!(s.state(chosen), Some(State::Running));
    if job == 1 {
        assert_eq!(s.state(0), Some(State::Ready));
    }
    chosen
}
