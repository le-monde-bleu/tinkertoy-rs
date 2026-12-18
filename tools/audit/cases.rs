use tinkertoy_rs::{
    memory::*,
    overlay::FastList,
    scheduler::{Event::*, Multi},
};

fn main() {
    type S = Multi<2, 2, true>;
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
    let mut fifo = S::new(2);
    fifo.handle(Create(0, 0)).unwrap();
    println!("fifo={}", fifo.handle(Create(1, 0)).unwrap().unwrap());
    println!("align3={}", Constant::<3>::size(4).unwrap_or(0));
    println!("align8={}", Constant::<8>::size(9).unwrap());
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
}
