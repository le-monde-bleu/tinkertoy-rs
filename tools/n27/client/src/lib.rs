#![no_std]
#![forbid(unsafe_code)]
use control::{ClosedSession, Session};
use tinkertoy_rs::{
    interaction::{CleanSession, Endpoint, Message, ResultKind},
    modules::{InlineStage, Stage, Step},
    request::Ring,
    transfer::Tagged,
};

#[cfg(feature = "log")]
mod journal;
#[cfg(feature = "log")]
pub use journal::Journal;
type Link = Endpoint<Tagged, Ring<Message>, false, 1>;
type Tasks = fixed::Fixed<scan::Scan>;

struct Calibrate<S>(S);
impl<S: Step> Step for Calibrate<S> {
    fn process(&mut self, sample: u8) -> u8 {
        self.0.process(sample).saturating_add(2).min(125)
    }
}

pub struct Loop<S> {
    link: Link,
    stage: S,
    control: ClosedSession<1>,
    sequence: u16,
    pending: bool,
    hot: bool,
}

pub fn start(storage: &mut ()) -> Loop<impl Step + '_> {
    Loop {
        link: Link::connect::<CleanSession>(),
        stage: Calibrate(<InlineStage as Stage<Tasks>>::bind(storage)),
        control: ClosedSession::default(),
        sequence: 0,
        pending: false,
        hot: false,
    }
}

impl<S: Step> Loop<S> {
    pub fn command(
        &mut self,
        input: [u8; 4],
        #[cfg(feature = "log")] log: &mut Journal<'_>,
    ) -> [u8; 4] {
        let [op, lo, hi, v] = input;
        let id = u16::from_le_bytes([lo, hi]);
        let (key, value) = match op {
            1 => self.link.begin(0, v as u16).ok().map(|k| (k, 0)),
            2 if v <= 125 && self.link.response(id, v) => Some((id, v)),
            3 if self.link.cancel(0, id) => Some((id, 0)),
            4 => {
                self.link.tick();
                Some((0, 0))
            }
            5 if !self.pending => self.next(),
            12 if self.control.command(5, id, 0) => Some((id, 0)),
            6 => {
                let result = self.control.try_consume(id, |value| {
                    #[cfg(feature = "log")]
                    log.reserve(id, value)?;
                    Some(value >= 80)
                });
                result.map(|(_, hot)| {
                    self.hot = hot;
                    self.pending = false;
                    (id, hot as u8)
                })
            }
            #[cfg(feature = "log")]
            7..=11 => log.step(op, id).map(|value| (id, value)),
            13 => Some((self.sequence, self.hot as u8)),
            _ => None,
        }
        .unwrap_or((0, 0));
        let ok = key != 0 || op == 4 || op == 13;
        let [l, h] = if ok { key.to_le_bytes() } else { [lo, hi] };
        [
            if ok { op | 128 } else { 255 },
            l,
            h,
            if ok { value } else { op },
        ]
    }

    fn next(&mut self) -> Option<(u16, u8)> {
        let m = self.link.receive()?;
        match m.result {
            ResultKind::Cancelled => Some((m.id, 254)),
            ResultKind::Timeout => Some((m.id, 253)),
            ResultKind::Data(x) => {
                // Endpoint and controller have independent issue sequences.
                let k = self.sequence.checked_add(1)?;
                let y = self.stage.process(x);
                for (op, v) in [(1, 0), (2, y), (3, 0), (4, 0)] {
                    assert!(self.control.command(op, k, v));
                }
                self.sequence = k;
                self.pending = true;
                Some((k, y))
            }
        }
    }
}

#[cfg(test)]
#[test]
fn serial() {
    let mut cell = ();
    let mut app = start(&mut cell);
    #[cfg(feature = "log")]
    let mut buf = [0];
    #[cfg(feature = "log")]
    let mut log = Journal::new(&mut buf);
    let history: &[u8] = if cfg!(feature = "log") {
        include_bytes!("../log.bin")
    } else {
        include_bytes!("../plain.bin")
    };
    for (i, row) in history.chunks_exact(8).enumerate() {
        let result = app.command(
            row[..4].try_into().unwrap(),
            #[cfg(feature = "log")]
            &mut log,
        );
        assert_eq!(&result, &row[4..], "UART step {i}");
    }
}
