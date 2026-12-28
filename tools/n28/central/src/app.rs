type B = [u8; 32];
const N: usize = 2;
type Key = (u32, u32);
struct App<'a> {
    pool: Pool<'a>,
    writes: [Option<Lease<'a>>; N],
    drop_it: [bool; N],
    g: [Gate<Key>; N],
    last: Option<Key>,
    frame: Option<B>,
    tx: u32,
    attempt: Option<Key>,
    tx_domain: u32,
}
impl<'a> App<'a> {
    fn new(b: [&'a mut B; N]) -> Self {
        Self {
            pool: Pool {
                slots: b.map(Some),
                active: [None; N],
                owner: domain(),
                last: 0,
            },
            writes: [const { None }; N],
            drop_it: [false; N],
            g: core::array::from_fn(|_| Gate {
                key: None,
                seen: false,
                returned: false,
            }),
            last: None,
            frame: None,
            tx: 0,
            attempt: None,
            tx_domain: domain(),
        }
    }
    fn inject(&mut self, i: usize, key: Key) {
        self.g[i].notify(key);
    }
    fn ack(&mut self, t: Key, ok: bool) -> u8 {
        if self.attempt != Some(t) {
            return 0;
        }
        self.attempt = None;
        if ok {
            self.frame.take().unwrap()[0]
        } else {
            0
        }
    }
    fn step(&mut self, i: usize, op: u8, x: u8) -> u8 {
        match op {
            1 => {
                if self.g[i].key.is_some() {
                    return 0;
                }
                let Some(w) = self.pool.take(i) else { return 0 };
                self.g[i].open((w.key.0, w.key.2));
                self.drop_it[i] = false;
                self.writes[i] = Some(w);
                1
            }
            2 => {
                let Some(w) = self.writes[i].as_mut() else {
                    return 0;
                };
                w.data.fill(x);
                1
            }
            3 => {
                if self.drop_it[i] || self.writes[i].is_none() && self.g[i].key.is_none() {
                    return 0;
                }
                self.drop_it[i] = true;
                if self.g[i].returned {
                    self.g[i].key = None;
                }
                1
            }
            4 => {
                let Some(w) = self.writes[i].take() else {
                    return 0;
                };
                let b = self.pool.put(w.stop()).ok().unwrap();
                self.g[i].returned = true;
                if self.drop_it[i] {
                    self.g[i].key = None;
                }
                1
            }
            5 => {
                let Some(key) = self.g[i].key else { return 0 };
                self.g[i].notify(key);
                self.last = Some(key);
                1
            }
            6 => {
                if self.frame.is_some() {
                    return 0;
                }
                if !self.g[i].ready() {
                    return 0;
                }
                self.g[i].key = None;
                let b = *self.pool.slots[i].as_deref().unwrap();
                self.frame = Some(b);
                b[0]
            }
            7 => {
                let Some(t) = self.attempt else { return 0 };
                self.ack(t, x != 0)
            }
            8 => {
                if self.frame.is_none() || self.attempt.is_some() {
                    return 0;
                }
                self.tx = self.tx.checked_add(1).unwrap();
                self.attempt = Some((self.tx_domain, self.tx));
                1
            }
            _ => 0,
        }
    }
}
