const COUNT: usize = 1;
struct Driver {
    frame: [u8; 4],
    pos: usize,
    word: u32,
}
impl Policy<COUNT> for Driver {
    const STACKS: [usize; 1] = [DEFAULT];
    const TIMER: bool = false;
    const RX: bool = true;
    const DIRECT: bool = true;
    fn boot() -> Self {
        Self {
            frame: [0; 4],
            pos: 0,
            word: 0,
        }
    }
    fn handle(&mut self, c: Context, t: Trap, _: u32) -> Action {
        match t {
            Trap::Receive => {
                while let Some(b) = (c.read)() {
                    self.frame[self.pos] = b;
                    self.pos += 1;
                    if self.pos == 4 {
                        self.pos = 0;
                        if self.word == 0 {
                            self.word = u32::from_le_bytes(self.frame).max(1);
                        }
                    }
                }
                Action::Run(0, 0)
            }
            Trap::Service(19) => Action::Run(0, core::mem::take(&mut self.word)),
            _ => Action::Run(0, u32::MAX),
        }
    }
    fn main(mut io: Device) -> ! {
        let mut storage = ();
        let mut app = mixed::start(&mut storage);
        #[cfg(feature = "log")]
        let mut buf = [0];
        #[cfg(feature = "log")]
        let mut journal = mixed::Journal::new(&mut buf);
        write(b"N27!");
        loop {
            let word = io.call(19, 0);
            if word != 0 {
                write(&app.command(
                    word.to_le_bytes(),
                    #[cfg(feature = "log")]
                    &mut journal,
                ));
            }
        }
    }
}
