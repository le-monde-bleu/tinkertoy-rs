#![forbid(unsafe_code)]
use std::cell::RefCell;
use tt_modules::{
    memory::{Allocate, Allocator, Exact, Fixed},
    scheduler::{
        assembly::{Create, Handle, Kill},
        Multi,
    },
    services::task::{create, remove},
    task::*,
};
#[test]
fn admission_and_withdrawal_are_ordered() {
    let pool = Allocator::<_, Exact>::new(Fixed::<8>::new(2));
    let log = RefCell::new(Vec::new());
    let mut tasks = Controller::<_, 2>::default();
    let mut run = Multi::<2, 2, false>::new(1);
    let build = |slot| {
        Ok(Task::new(
            reserve(&pool, slot, 8).ok_or(7u8)?,
            With {
                base: With {
                    base: Packed::new(slot, 0, State::Vacant).unwrap(),
                    extra: String::from("inner"),
                },
                extra: String::from("outer"),
            },
            (),
        ))
    };
    let ready = |level| Chain(SetLevel(level), SetState(State::Ready));
    assert_eq!(
        create(
            &mut tasks,
            &mut run,
            build,
            Chain(SetLevel(9), |_| panic!())
        ),
        Err(CreateError::Init(9))
    );
    assert_eq!(
        create(&mut tasks, &mut run, build, SetLevel(1)),
        Err(CreateError::NotReady)
    );
    assert_eq!(
        create(&mut tasks, &mut run, build, ready(3)),
        Err(CreateError::Rejected)
    );
    assert!(tasks.get(0).is_none() && run.current().is_none());
    assert_eq!(
        create(&mut tasks, &mut run, build, ready(1)),
        Ok((0, Some(0)))
    );
    assert_eq!(
        remove(&mut tasks, &mut run, 0, |_| panic!()),
        Err(Error::Busy)
    );
    tasks.transition(0, State::Running).unwrap();
    assert_eq!(
        create(&mut tasks, &mut run, build, ready(0)),
        Ok((1, Some(0)))
    );
    let job = tasks.get(1).unwrap();
    assert_eq!(
        (job.id(), job.priority(), job.state()),
        (1, 0, State::Ready)
    );
    assert_eq!(
        create(&mut tasks, &mut run, |_| panic!(), ready(1)),
        Err(CreateError::Full)
    );
    assert!(pool.allocate(8).is_none());
    assert_eq!(
        remove(&mut tasks, &mut run, 0, |_| panic!()),
        Err(Error::Busy)
    );
    let record = |s: &str| log.borrow_mut().push(s.to_owned());
    let next = remove(
        &mut tasks,
        &mut run,
        1,
        |t: Task<Recyclable<_>, With<With<Packed, String>, String>>| {
            t.retire(
                |_| record("io"),
                (
                    |outer: String| record(&outer),
                    (|inner: String| record(&inner), |_| record("base")),
                ),
                |stack| {
                    record("stack");
                    drop(stack);
                },
            )
        },
    )
    .unwrap();
    assert_eq!(next, Some(0));
    assert_eq!(
        remove(&mut tasks, &mut run, 1, |_| panic!()),
        Err(Error::Missing)
    );
    assert_eq!(*log.borrow(), ["io", "outer", "inner", "base", "stack"]);
    assert_eq!(
        create(&mut tasks, &mut run, build, ready(1)),
        Ok((1, Some(0)))
    );
}

#[test]
fn injected_scheduler_choice_is_not_the_created_slot() {
    struct Stub;
    impl Handle<Create> for Stub {
        fn send(&mut self, Create(id, level): Create) -> tt_modules::scheduler::assembly::Outcome {
            assert_eq!((id, level), (0, 1));
            Ok(None)
        }
    }
    impl Handle<Kill> for Stub {
        fn send(&mut self, Kill(id): Kill) -> tt_modules::scheduler::assembly::Outcome {
            assert_eq!(id, 0);
            Ok(None)
        }
    }
    let mut c = Controller::<_, 1>::default();
    assert_eq!(
        create(
            &mut c,
            &mut Stub,
            |slot| Ok(Task::new(
                Recyclable {
                    slot,
                    allocation: ()
                },
                Packed::new(slot, 1, State::Vacant).unwrap(),
                ()
            )),
            SetState(State::Ready)
        ),
        Ok((0, None))
    );
    assert_eq!(remove(&mut c, &mut Stub, 0, drop), Ok(None));
}

#[test]
fn independent_single_slot_controller() {
    struct Single<T>(Option<T>);
    impl<T: Status> Lifecycle<T> for Single<T> {
        fn create<E>(
            &mut self,
            build: impl FnOnce(usize) -> Result<T, E>,
            admit: impl FnOnce(usize, &T) -> bool,
        ) -> Result<usize, CreateError<E>> {
            if self.0.is_some() {
                return Err(CreateError::Full);
            }
            let t = build(0).map_err(CreateError::Init)?;
            if t.state() != State::Ready {
                return Err(CreateError::NotReady);
            }
            if !admit(0, &t) {
                return Err(CreateError::Rejected);
            }
            self.0 = Some(t);
            Ok(0)
        }
        fn retire(
            &mut self,
            id: usize,
            withdraw: impl FnOnce(usize, &T) -> bool,
            finish: impl Finalize<T>,
        ) -> Result<(), Error>
        where
            T: Retirable,
        {
            let t = self.0.as_ref().filter(|_| id == 0).ok_or(Error::Missing)?;
            if !matches!(t.state(), State::Ready | State::Blocked) || !withdraw(id, t) {
                return Err(Error::Busy);
            }
            finish.finish(self.0.take().unwrap());
            Ok(())
        }
    }
    struct Peer(bool);
    impl Handle<Create> for Peer {
        fn send(&mut self, _: Create) -> tt_modules::scheduler::assembly::Outcome {
            if self.0 {
                Ok(None)
            } else {
                Err(tt_modules::scheduler::Error::WrongState)
            }
        }
    }
    impl Handle<Kill> for Peer {
        fn send(&mut self, _: Kill) -> tt_modules::scheduler::assembly::Outcome {
            self.send(Create(0, 0))
        }
    }
    let mut c = Single(None);
    let build = |slot| {
        Ok(Task::new(
            Recyclable {
                slot,
                allocation: (),
            },
            Packed::new(slot, 1, State::Ready).unwrap(),
            (),
        ))
    };
    let mut done = 0;
    assert_eq!(
        create(&mut c, &mut Peer(false), build, SetState(State::Ready)),
        Err(CreateError::Rejected)
    );
    assert!(c.0.is_none());
    assert_eq!(
        create(&mut c, &mut Peer(true), build, SetState(State::Ready)),
        Ok((0, None))
    );
    assert_eq!(
        remove(&mut c, &mut Peer(false), 0, |_| panic!()),
        Err(Error::Busy)
    );
    assert!(c.0.is_some());
    remove(&mut c, &mut Peer(true), 0, |_| done += 1).unwrap();
    assert_eq!(
        remove(&mut c, &mut Peer(true), 0, |_| panic!()),
        Err(Error::Missing)
    );
    assert_eq!(done, 1);
}
