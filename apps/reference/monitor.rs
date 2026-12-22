use tinkertoy_rs::kernel::*;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Event {
    Timer(u8),
    ReaderDone,
    Dry,
    Wet,
}
impl Priority for Event {
    fn priority(&self) -> u8 {
        match self {
            Self::Dry | Self::Wet => 1,
            _ => 0,
        }
    }
}
pub type Monitor = Kernel<Event, Highest, Preempt, 4>;
pub type Baseline = Kernel<Event, Fifo, Cooperative, 4>;

pub struct Reader<F> {
    pub threshold: u8,
    pub observe: F,
}
impl<F: FnMut(Event)> Dispatch<Event> for Reader<F> {
    fn handle(&mut self, task: Event) -> Step<Event> {
        (self.observe)(task);
        match task {
            Event::Timer(value) => Step::Post {
                event: if value < self.threshold {
                    Event::Dry
                } else {
                    Event::Wet
                },
                resume: Event::ReaderDone,
            },
            _ => Step::Done,
        }
    }
}

pub fn demo<P: Policy<Event>, H: OnCreate<Event, P>>(
    kernel: &mut Kernel<Event, P, H, 4>,
    observe: impl FnMut(Event),
) -> Result<(), Event> {
    let mut reader = Reader {
        threshold: 40,
        observe,
    };
    for value in [25, 65] {
        kernel.post(Event::Timer(value))?;
        kernel.drain(&mut reader)?;
    }
    Ok(())
}
