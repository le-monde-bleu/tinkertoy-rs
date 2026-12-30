#[derive(Clone, Copy)]
struct State(Phase);
impl State {
    const EMPTY: Self = Self(Free);
    fn view(self) -> Phase {
        self.0
    }
    fn change(&mut self, next: Phase) {
        self.0 = next
    }
}
pub struct Full<'a, const S: usize, const N: usize, const LIMIT: u32> {
    pool: &'a Channel<S, N>,
    keys: [Option<Key<'a>>; S],
    next: [u32; S],
    state: [State; S],
    values: [[u8; N]; S],
    head: Option<Key<'a>>,
}
impl<'a, const S: usize, const N: usize, const LIMIT: u32> Full<'a, S, N, LIMIT> {
    pub fn attach(pool: &'a Channel<S, N>) -> Option<Self> {
        if pool.taken.swap(true, Acquire) {
            return None;
        }
        Some(Self {
            pool,
            keys: [None; S],
            state: [State::EMPTY; S],
            next: [0; S],
            values: [[0; N]; S],
            head: None,
        })
    }
    pub fn phase(&self, i: usize) -> Option<Phase> {
        Some(self.state.get(i)?.view())
    }
    pub fn notice(&self) -> Option<Key<'a>> {
        self.head
    }
    pub fn issue(&mut self, i: usize, client: u8) -> Result<Key<'a>, Error> {
        if self.phase(i) != Some(Free) {
            return Err(Error::Busy);
        }
        let k = self.next[i];
        if k / 4 >= LIMIT || k.checked_add(5).is_none() {
            return Err(Error::Exhausted);
        }
        let r = Key {
            word: &self.pool.cells[i].word,
            i,
            client,
            k,
        };
        self.next[i] = k + 4;
        self.state[i].change(Writing);
        self.keys[i] = Some(r);
        r.word.store(k + 1, Release);
        Ok(r)
    }
    fn valid(&self, r: Key, p: Phase) -> bool {
        self.keys.get(r.i) == Some(&Some(r)) && self.phase(r.i) == Some(p)
    }
    pub fn cancel(&mut self, r: Key, c: u8) -> bool {
        if c != r.client || !self.valid(r, Writing) {
            return false;
        }
        self.state[r.i].change(Cancelled);
        true
    }
    pub fn complete(&mut self, r: Key, tag: u32) -> bool {
        if tag != r.k || !self.valid(r, Writing) {
            return false;
        }
        let w = r.word.load(Acquire);
        if w != tag + 3 && w != tag + 4 {
            return false;
        }
        self.state[r.i].change(Filled);
        true
    }
    pub fn confirm_stopped(&mut self, r: Key) -> bool {
        let cancel = self.valid(r, Cancelled);
        if !cancel && !self.valid(r, Filled) {
            return false;
        }
        let w = r.word.load(Acquire);
        if w != r.k + 4 && !(cancel && w == u32::MAX) {
            return false;
        }
        if cancel {
            self.keys[r.i] = None;
            self.state[r.i].change(Free)
        } else {
            self.values[r.i] =
                core::array::from_fn(|j| self.pool.cells[r.i].bytes[j].load(Relaxed));
            self.state[r.i].change(Pending)
        }
        true
    }
    pub fn notify(&mut self, r: Key<'a>) -> bool {
        if self.head.is_some() || !self.valid(r, Pending) {
            return false;
        }
        self.head = Some(r);
        self.state[r.i].change(Notified);
        true
    }
    pub fn claim(&mut self, r: Key<'a>, c: u8) -> Option<Delivery<'a>> {
        if c != r.client || self.head != Some(r) || !self.valid(r, Notified) {
            return None;
        }
        self.state[r.i].change(Held);
        Some(Delivery(r))
    }
    pub fn commit(
        &mut self,
        d: Delivery<'a>,
        f: impl FnOnce(&[u8; N]) -> bool,
    ) -> Result<bool, Delivery<'a>> {
        let r = d.0;
        if self.head != Some(r) || !self.valid(r, Held) {
            return Err(d);
        }
        let ok = f(&self.values[r.i]);
        if ok {
            self.head = None;
            self.state[r.i].change(Committed)
        } else {
            self.state[r.i].change(Notified)
        }
        Ok(ok)
    }
    pub fn ack_pending(&self, r: Key) -> bool {
        self.valid(r, Committed)
    }
    pub fn ack(&mut self, r: Key, c: u8) -> bool {
        if c != r.client || !self.ack_pending(r) {
            return false;
        }
        self.state[r.i].change(Free);
        self.keys[r.i] = None;
        true
    }
}
