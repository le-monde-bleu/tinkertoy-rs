//! In-band metadata variants. Links are little-endian byte offsets, never host pointers.
const END: u32 = u32::MAX;
fn word(data: &[u8], pos: usize) -> u32 {
    u32::from_le_bytes(data[pos..pos + 4].try_into().unwrap())
}
fn store(data: &mut [u8], pos: usize, value: u32) {
    data[pos..pos + 4].copy_from_slice(&value.to_le_bytes())
}
/// O(1) pop/push. Free blocks contain their own next link.
/// A mutable borrow of the arena prevents other safe code from writing links.
pub struct FastList<'a, const S: usize> {
    data: &'a mut [u8],
    head: u32,
    tail: u32,
}
#[derive(Debug)]
pub struct Token<'a, const S: usize> {
    index: u32,
    owner: usize,
    borrow: core::marker::PhantomData<&'a mut [u8]>,
}
impl<'a, const S: usize> FastList<'a, S> {
    pub fn new(data: &'a mut [u8]) -> Self {
        const {
            assert!(S >= 4);
        }
        Self::try_new(data).expect("invalid fixed pool")
    }
    pub fn try_new(data: &'a mut [u8]) -> Option<Self> {
        if S < 4 || data.len() >= END as usize || data.is_empty() || data.len() % S != 0 {
            return None;
        }
        let tail = (data.len() - S) as u32;
        let mut head = END;
        for i in (0..data.len() / S).rev() {
            store(data, i * S, head);
            head = (i * S) as u32
        }
        Some(Self { data, head, tail })
    }
    pub fn take(&mut self) -> Option<Token<'a, S>> {
        if self.head == END {
            return None;
        }
        let index = self.head;
        self.head = word(self.data, index as usize);
        if self.head == END {
            self.tail = END;
        }
        Some(Token {
            index,
            owner: self.data.as_ptr() as usize,
            borrow: core::marker::PhantomData,
        })
    }
    pub fn bytes(&mut self, t: &Token<'a, S>) -> Option<&mut [u8]> {
        if t.owner != self.data.as_ptr() as usize {
            return None;
        }
        self.data.get_mut(t.index as usize..t.index as usize + S)
    }
    pub fn release(&mut self, t: Token<'a, S>) -> Result<(), Token<'a, S>> {
        if self.bytes(&t).is_none() {
            return Err(t);
        }
        store(self.data, t.index as usize, END);
        if self.tail == END {
            self.head = t.index
        } else {
            store(self.data, self.tail as usize, t.index)
        }
        self.tail = t.index;
        Ok(())
    }
}
