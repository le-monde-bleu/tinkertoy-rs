use tinkertoy_rs::{
    memory::*,
    overlay::FastList,
    scheduler::{Event::*, Multi},
};

fn main() {
    type S = Multi<2, 2, true>;
    let mut timer = S::new(2);
    timer.handle(Create(0, 0)).unwrap();
    timer.handle(Create(1, 0)).unwrap();
    println!("tick_first={}", u8::from(timer.handle(Tick) == Ok(Some(0))));
    println!("tick_left={}", timer.remaining(0).unwrap());
    println!(
        "tick_switch={}",
        u8::from(timer.handle(Tick) == Ok(Some(1)))
    );
    println!("tick_recharge={}", timer.remaining(0).unwrap());
    let mut lower = S::new(2);
    lower.handle(Create(0, 1)).unwrap();
    lower.handle(Create(1, 0)).unwrap();
    println!(
        "self_lower_equal={}",
        lower.handle(SelfPriority(0)).unwrap().unwrap()
    );
    let mut wake = S::new(2);
    wake.handle(Create(1, 0)).unwrap();
    wake.handle(Block).unwrap();
    let mut idle = Multi::<2, 2, true>::new(2);
    idle.handle(Create(1, 0)).unwrap();
    idle.handle(Block).unwrap();
    wake.handle(Create(0, 0)).unwrap();
    println!("wake_equal={}", wake.handle(Wake(1)).unwrap().unwrap());
    println!("wake_idle={}", idle.handle(Wake(1)).unwrap().unwrap());
    let mut group = Multi::<3, 1, true>::new(1);
    for event in [Create(1, 0), Block, Create(2, 0), Block, Create(0, 0)] {
        group.handle(event).unwrap();
    }
    println!("group_first={}", group.wake_many(&[1, 2]).unwrap().unwrap());
    println!("group_second={}", group.handle(Terminate).unwrap().unwrap());
    println!("group_third={}", group.handle(Terminate).unwrap().unwrap());
    let mut fifo = S::new(2);
    fifo.handle(Create(0, 0)).unwrap();
    println!("fifo={}", fifo.handle(Create(1, 0)).unwrap().unwrap());
    println!("align3={}", Constant::<3>::size(4).unwrap_or(0));
    println!("align8={}", Constant::<8>::size(9).unwrap());
    let mut wide = Fixed::<8, 3>::new(65);
    let mut blocks: Vec<_> = core::iter::from_fn(|| wide.take(8)).collect();
    println!("capacity={}", blocks.len());
    wide.put(blocks.swap_remove(33)).unwrap();
    println!(
        "reuse33={}",
        u8::from(wide.take(8).unwrap().offset() == 33 * 8)
    );
    let mut pool = Allocator::<_, Exact>::new(Fixed::<8>::new(4));
    println!("small={}", u8::from(pool.allocate(4).is_some()));
    println!("exact={}", u8::from(pool.allocate(8).is_some()));
    let mut data = [0; 48];
    let mut fast = FastList::<16>::new(&mut data);
    let a = fast.take().unwrap();
    let ptr = fast.bytes(&a).unwrap().as_ptr();
    let _b = fast.take().unwrap();
    fast.release(a).unwrap();
    let c = fast.take().unwrap();
    println!(
        "fast_reuse={}",
        u8::from(ptr == fast.bytes(&c).unwrap().as_ptr())
    );

    use tinkertoy_rs::print::*;
    struct Arg(Option<u32>);
    impl Arguments for Arg {
        fn word(&mut self) -> Option<u32> {
            self.0.take()
        }
        fn string(&self, _: u32, _: Option<usize>) -> Option<&[u8]> {
            None
        }
    }
    let mut embedded = [0u8; 4];
    let count = snprintf(&mut embedded, b"A%cB", &mut Arg(Some(0))).unwrap();
    print!("embedded={count}:");
    for b in embedded {
        print!("{b:02x}")
    }
    println!();
    for n in [0, 1, 4, 7, 8] {
        let mut out = [b'!'; 8];
        let len = snprintf(&mut out[..n], b"%+06d", &mut Arg(Some((-123i32) as u32))).unwrap();
        print!("buf{n}={len}:");
        for b in out {
            print!("{b:02x}")
        }
        println!();
    }
}
