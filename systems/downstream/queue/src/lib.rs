#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::request::Queue;

/// Two bounded FIFO slots. A refused push leaves both slots intact.
pub struct Pair<T>(Option<T>, Option<T>);

impl<T> Default for Pair<T> {
    fn default() -> Self {
        Self(None, None)
    }
}

impl<T: Copy> Queue<T> for Pair<T> {
    fn push(&mut self, value: T) -> bool {
        if self.0.is_none() {
            self.0 = Some(value);
        } else if self.1.is_none() {
            self.1 = Some(value);
        } else {
            return false;
        }
        true
    }
    fn pop(&mut self) -> Option<T> {
        core::mem::replace(&mut self.0, self.1.take())
    }
}

#[test]
fn order_and_refusal() {
    let mut q = Pair::default();
    assert_eq!(q.pop(), None);
    assert!(q.push(1) && q.push(2));
    assert!(!q.push(3));
    assert_eq!(q.pop(), Some(1));
    assert!(q.push(4));
    assert_eq!(q.pop(), Some(2));
    assert_eq!(q.pop(), Some(4));
    assert_eq!(q.pop(), None);
}
