struct Pool<'a> {
    slots: [Option<&'a mut B>; N],
    active: [Option<u32>; N],
    last: u32,
    owner: u32,
}
struct Lease<'a> {
    key: (u32, usize, u32),
    data: &'a mut B,
}
struct Done<'a>(Lease<'a>);
impl<'a> Lease<'a> {
    fn stop(self) -> Done<'a> {
        Done(self)
    }
}
impl<'a> Pool<'a> {
    fn take(&mut self, i: usize) -> Option<Lease<'a>> {
        let id = self.last.checked_add(1)?;
        let data = self.slots[i].take()?;
        self.last = id;
        self.active[i] = Some(id);
        data.fill(0);
        Some(Lease {
            key: (self.owner, i, id),
            data,
        })
    }
    fn put(&mut self, d: Done<'a>) -> Result<B, Done<'a>> {
        let (o, i, n) = d.0.key;
        if o != self.owner || self.active[i] != Some(n) || self.slots[i].is_some() {
            return Err(d);
        }
        self.active[i] = None;
        let b = *d.0.data;
        self.slots[i] = Some(d.0.data);
        Ok(b)
    }
}
