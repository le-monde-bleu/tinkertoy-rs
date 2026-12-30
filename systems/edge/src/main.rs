#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[path = "../../shared/alarm.rs"]
mod alarm;
use tt_modules::execution::Registry as Handlers;
type Dispatch = alarm::Nested<Handlers<3>, 1>;
fn events() -> Dispatch {
    Dispatch::new(Handlers([None, Some(control), Some(alarm::urgent)]))
}
use tt_modules::services::full::{Auto, Bound, Direct, Phase};
use tt_startup::write;
type Port = Direct;
type Mode = Auto;
type Pipe = Bound<Port, Mode, 2, 2>;
static PIPE: Pipe = Pipe::new();
type Jobs = Option<u8>;
extern "C" fn control() -> ! {
    let mut owner = PIPE.owner().unwrap();
    let mut app = demo_sampler::App::default();
    let mut pipe = tt_stages::Pipeline::new(Jobs::default(), tt_stages::calibrate);
    let old = owner.issue(0, 0).unwrap();
    let mut partial = PIPE.lend(0, old.sequence()).unwrap();
    assert!(partial.push(55));
    assert!(owner.cancel(old, 0));
    #[cfg(feature = "acceptance")]
    assert!(!owner.confirm_stopped(old) && owner.issue(0, 0).is_err());
    partial.abort();
    assert!(owner.confirm_stopped(old));
    let hot = owner.issue(0, 0).unwrap();
    #[cfg(feature = "acceptance")]
    assert!((hot.slot(), hot.client(), hot.sequence()) == (0, 0, 4));
    let post = |i, k, raw| {
        let mut w = PIPE.lend(i, k).unwrap();
        demo_sampler::sample(raw, |b| assert!(w.push(b)));
        Port::release(w.finish().ok().unwrap());
    };
    post(0, hot.sequence(), 4095);
    #[cfg(feature = "acceptance")]
    assert!(!owner.complete(old, old.sequence()) && !owner.complete(hot, old.sequence()));
    assert!(owner.complete(hot, hot.sequence()) && owner.confirm_stopped(hot));
    let cold = owner.issue(1, 1).unwrap();
    post(1, cold.sequence(), 0);
    assert!(owner.complete(cold, cold.sequence()) && owner.confirm_stopped(cold));
    assert!(owner.notify(cold) && !owner.notify(hot));
    let d = owner.claim(cold, 1).unwrap();
    assert!(owner.commit(d, |b| app.accept(b)).ok() == Some(true));
    assert!(owner.ack(cold, 1) && owner.notify(hot));
    #[cfg(feature = "acceptance")]
    assert!(owner.claim(hot, 1).is_none());
    let d = owner.claim(hot, 0).unwrap();
    assert!(owner.commit(d, |b| app.accept(b)).ok() == Some(false));
    write(b"EDGE STOP RETRY\n");
    demo_edge::run(
        app.take().unwrap(),
        |feedback| {
            let request = if let Some(raw) = feedback {
                let next = owner.issue(0, 0).unwrap();
                #[cfg(feature = "acceptance")]
                assert!(next.sequence() == 8);
                post(0, next.sequence(), raw);
                assert!(
                    owner.complete(next, next.sequence())
                        && owner.confirm_stopped(next)
                        && owner.notify(next)
                );
                next
            } else {
                hot
            };
            let d = owner.claim(request, 0).unwrap();
            assert!(owner.commit(d, |b| app.accept(b)).ok() == Some(true));
            assert!(owner.ack(request, 0));
            #[cfg(feature = "acceptance")]
            assert!(!owner.ack(request, 0));
            app.take().unwrap()
        },
        |reading| {
            let tag = pipe.request().unwrap();
            assert!(pipe.response(tag, reading));
            let id = pipe.prepare().unwrap();
            (id, pipe.act(id, Some).unwrap())
        },
        |id, v| tt_temperature::report(id, v, alarm::raise),
        |msg| write(msg),
    );
    assert!(owner.notice().is_none() && app.take().is_none());
    assert!((0..2).all(|i| owner.phase(i) == Some(Phase::Free)));
    write(b"EDGE FREE\n");
    alarm::finish()
}
tt_startup::install!(crate::alarm::Driver);
