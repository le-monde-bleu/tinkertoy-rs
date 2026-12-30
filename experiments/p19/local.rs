// Separate owner-local records. Phase is reconstructed only for the model oracle.
#[derive(Default, Clone, Copy)]
struct Waiting<'a> {
    key: Option<Key<'a>>,
    next: u32,
    reply: Option<bool>,
}
impl Waiting<'_> {
    fn resolve(&mut self, key: Key, ok: bool) -> bool {
        if self.key != Some(key) || self.reply.is_some() {
            return false;
        }
        self.reply = Some(ok);
        true
    }
}
struct Mail<'a> {
    head: Option<Key<'a>>,
    held: bool,
}
pub struct Full<'a, const S: usize, const N: usize, const LIMIT: u32> {
    pool: &'a Channel<S, N>,
    requests: [Waiting<'a>; S],
    pending: [Option<[u8; N]>; S],
    mail: Mail<'a>,
    receipts: [Option<Key<'a>>; S],
}
impl<'a, const S: usize, const N: usize, const LIMIT: u32> Full<'a, S, N, LIMIT> {
    pub fn attach(pool: &'a Channel<S, N>) -> Option<Self> {
        if pool.taken.swap(true, Acquire) {
            return None;
        }
        Some(Self {
            pool,
            requests: [Waiting::default(); S],
            pending: [None; S],
            mail: Mail {
                head: None,
                held: false,
            },
            receipts: [None; S],
        })
    }
    pub fn phase(&self, i: usize) -> Option<Phase> {
        let req = self.requests.get(i)?;
        Some(if req.key.is_none() {
            Free
        } else if self.receipts[i].is_some() {
            Committed
        } else if req.reply == Some(false) {
            Cancelled
        } else if req.reply.is_none() {
            Writing
        } else if self.pending[i].is_none() {
            Filled
        } else if self.mail.head != req.key {
            Pending
        } else if self.mail.held {
            Held
        } else {
            Notified
        })
    }
    pub fn notice(&self) -> Option<Key<'a>> {
        self.mail.head
    }
    pub fn issue(&mut self, i: usize, client: u8) -> Result<Key<'a>, Error> {
        let q = self.requests.get_mut(i).ok_or(Error::Busy)?;
        if q.key.is_some() {
            return Err(Error::Busy);
        }
        let k = q.next;
        if k / 4 >= LIMIT || k.checked_add(5).is_none() {
            return Err(Error::Exhausted);
        }
        let r = Key {
            word: &self.pool.cells[i].word,
            i,
            client,
            k,
        };
        q.next += 4;
        q.key = Some(r);
        q.reply = None;
        r.word.store(k + 1, Release);
        Ok(r)
    }
    pub fn cancel(&mut self, r: Key, c: u8) -> bool {
        c == r.client
            && self
                .requests
                .get_mut(r.i)
                .is_some_and(|q| q.resolve(r, false))
    }
    pub fn complete(&mut self, r: Key, tag: u32) -> bool {
        let Some(q) = self.requests.get_mut(r.i) else {
            return false;
        };
        if tag != r.k || q.key != Some(r) {
            return false;
        }
        let v = r.word.load(Acquire);
        (v == tag + 3 || v == tag + 4) && q.resolve(r, true)
    }
    pub fn confirm_stopped(&mut self, r: Key) -> bool {
        let Some(q) = self.requests.get_mut(r.i) else {
            return false;
        };
        if q.key != Some(r) || self.pending[r.i].is_some() || self.receipts[r.i].is_some() {
            return false;
        }
        let w = r.word.load(Acquire);
        match q.reply {
            Some(false) if w == u32::MAX || w == r.k + 4 => q.key = None,
            Some(true) if w == r.k + 4 => {
                self.pending[r.i] = Some(core::array::from_fn(|j| {
                    self.pool.cells[r.i].bytes[j].load(Relaxed)
                }))
            }
            _ => return false,
        }
        true
    }
    pub fn notify(&mut self, r: Key<'a>) -> bool {
        if self.mail.head.is_some()
            || !self.requests.get(r.i).is_some_and(|q| q.key == Some(r))
            || self.pending[r.i].is_none()
        {
            return false;
        }
        self.mail.head = Some(r);
        true
    }
    pub fn claim(&mut self, r: Key<'a>, c: u8) -> Option<Delivery<'a>> {
        if self.mail.head != Some(r) || self.mail.held || c != r.client {
            return None;
        }
        self.mail.held = true;
        Some(Delivery(r))
    }
    pub fn commit(
        &mut self,
        d: Delivery<'a>,
        f: impl FnOnce(&[u8; N]) -> bool,
    ) -> Result<bool, Delivery<'a>> {
        let r = d.0;
        if self.mail.head != Some(r) || !self.mail.held {
            return Err(d);
        }
        let ok = f(self.pending[r.i].as_ref().unwrap());
        self.mail.held = false;
        if ok {
            self.receipts[r.i] = self.mail.head.take();
            self.pending[r.i] = None
        }
        Ok(ok)
    }
    pub fn ack_pending(&self, r: Key) -> bool {
        self.receipts.get(r.i) == Some(&Some(r))
    }
    pub fn ack(&mut self, r: Key, c: u8) -> bool {
        if c != r.client || !self.ack_pending(r) {
            return false;
        }
        self.receipts[r.i] = None;
        self.requests[r.i].key = None;
        true
    }
}
