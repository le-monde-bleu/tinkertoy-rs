#![no_std]
#![forbid(unsafe_code)]
use tt_contracts::transfer::Transport;
#[derive(Default)]
enum State {
    #[default]
    Idle,
    Pending {
        wrote: bool,
        stopped: bool,
        returned: bool,
        notified: bool,
        canceled: bool,
    },
    Ready,
}

pub struct WithQueue<'a, const N: usize, Q> {
    lanes: [(u16, State); N],
    data: &'a mut [[u8; 1]; N],
    last: u16,
    queue: [Q; N],
}
impl<'a, const N: usize, Q: Transport<u16>> WithQueue<'a, N, Q> {
    pub fn new(data: &'a mut [[u8; 1]; N]) -> Self {
        Self {
            lanes: core::array::from_fn(|_| (0, State::Idle)),
            data,
            last: 0,
            queue: core::array::from_fn(|_| Q::default()),
        }
    }
    pub fn command(&mut self, op: u8, id: u16, v: u8) -> bool {
        if id == 0 {
            return false;
        }
        if op == 1 {
            let Some(slot) = self.lanes.get_mut(v as usize) else {
                return false;
            };
            if !matches!(slot.1, State::Idle) || self.last.checked_add(1) != Some(id) {
                return false;
            }
            self.last = id;
            *slot = (
                id,
                State::Pending {
                    wrote: false,
                    stopped: false,
                    returned: false,
                    notified: false,
                    canceled: false,
                },
            );
            return true;
        }
        let Some(i) = self.lanes.iter().position(|s| s.0 == id) else {
            return false;
        };
        let State::Pending {
            wrote,
            stopped,
            returned,
            notified,
            canceled,
        } = &mut self.lanes[i].1
        else {
            return false;
        };
        match op {
            2 if !*wrote && !*stopped && v <= 125 => {
                self.data[i][0] = v;
                *wrote = true;
            }
            3 if !*stopped && (*wrote || *canceled) => *stopped = true,
            4 if *stopped && !*returned => *returned = true,
            5 if *wrote && !*notified => {
                if !self.queue[i].push(id) || self.queue[i].pop() != Some(id) {
                    return false;
                }
                *notified = true;
            }
            6 if !*canceled => *canceled = true,
            _ => return false,
        }
        if *returned && *canceled {
            self.lanes[i] = (0, State::Idle)
        } else if *returned && *notified {
            self.lanes[i].1 = State::Ready
        }
        true
    }
    pub fn try_consume<T>(
        &mut self,
        id: u16,
        stage: impl FnOnce(u8) -> Option<T>,
    ) -> Option<(u8, T)> {
        let i = self
            .lanes
            .iter()
            .position(|s| s.0 == id && matches!(s.1, State::Ready))?;
        let v = self.data[i][0];
        let t = stage(v)?;
        self.lanes[i] = (0, State::Idle);
        Some((v, t))
    }
}
