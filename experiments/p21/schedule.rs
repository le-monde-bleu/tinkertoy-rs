//! FIFO of permanent workers, including the running head. No Multi or Assembler.
use super::{Array, SLOTS};
use tt_modules::scheduler::Ready;
use tt_modules::scheduler::{assembly::*, Error, State};
pub struct Run {
    state: [State; SLOTS],
    q: Array<SLOTS>,
}
impl Default for Run {
    fn default() -> Self {
        Self {
            state: [State::Vacant; SLOTS],
            q: Array::default(),
        }
    }
}
impl Schedule<SLOTS, 1, false> for Run {
    fn current(&self) -> Option<usize> {
        self.q.top().map(|(_, i)| i)
    }
    fn state(&self, i: usize) -> Option<State> {
        self.state.get(i).copied()
    }
    fn level(&self, i: usize) -> Option<usize> {
        self.state(i).filter(|s| *s != State::Vacant).map(|_| 0)
    }
    fn remaining(&self, _: usize) -> Option<u16> {
        None
    }
}
impl Run {
    fn enter(&mut self, i: usize, expected: State) -> Outcome {
        if i == 0 || self.state(i) != Some(expected) {
            return Err(Error::WrongState);
        }
        self.state[i] = if self.current().is_none() {
            State::Running
        } else {
            State::Ready
        };
        self.q.push(0, i, |_, _, _| false);
        Ok(self.current())
    }
}
impl Handle<Create> for Run {
    fn send(&mut self, Create(i, l): Create) -> Outcome {
        if l != 0 {
            return Err(Error::InvalidLevel);
        }
        self.enter(i, State::Vacant)
    }
}
impl Handle<Wake> for Run {
    fn send(&mut self, Wake(i): Wake) -> Outcome {
        self.enter(i, State::Blocked)
    }
}
impl Handle<Block> for Run {
    fn send(&mut self, _: Block) -> Outcome {
        let i = self.current().ok_or(Error::Idle)?;
        self.q.remove(0, i);
        self.state[i] = State::Blocked;
        if let Some(next) = self.current() {
            self.state[next] = State::Running
        }
        Ok(self.current())
    }
}
