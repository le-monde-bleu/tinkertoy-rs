struct Gate<K> {
    key: Option<K>,
    seen: bool,
    returned: bool,
}
impl<K: Copy + Eq> Gate<K> {
    fn open(&mut self, k: K) {
        self.key = Some(k);
        self.seen = false;
        self.returned = false
    }
    fn notify(&mut self, k: K) {
        if self.key == Some(k) {
            self.seen = true
        }
    }
    fn ready(&self) -> bool {
        self.key.is_some() && self.seen && self.returned
    }
}
