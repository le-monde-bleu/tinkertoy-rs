use tinkertoy_rs::{
    schedule_profile,
    scheduler::{assembly::*, Multi},
};
#[cfg(missing)]
schedule_profile!(Config{Create=>Standard});
#[cfg(incompatible)]
schedule_profile!(Config{Tick=>Higher});
#[cfg(duplicate)]
schedule_profile!(Config{Tick=>Ignore,Tick=>Rotate});
#[cfg(not(any(missing, incompatible, duplicate)))]
schedule_profile!(Config{Tick=>Ignore});
fn main() {
    let mut app = Assembler::<_, Config>::new(Multi::<2, 2, true>::new(2));
    Handle::<Tick>::send(&mut app, Tick).unwrap();
    #[cfg(priority)]
    {
        use tinkertoy_rs::kernel::*;
        struct Plain;
        let _ = Kernel::<Plain, Highest, Preempt, 2>::new();
    }
    #[cfg(no_clock)]
    {
        use tinkertoy_rs::scheduler::RoundRobin;
        schedule_profile!(Timed{Tick=>Countdown<Standard>});
        let mut s = Assembler::<_, Timed>::new(Multi::<2, 2, true, _, _, usize, ()>::with_storage(
            (),
            RoundRobin,
            Fifo::<2>::default(),
        ));
        Handle::<Tick>::send(&mut s, Tick).unwrap();
    }
    #[cfg(no_rank)]
    {
        use tinkertoy_rs::scheduler::RoundRobin;
        let _ =
            Multi::<2, 2, true, _, _, (), ()>::with_storage((), RoundRobin, Fifo::<2>::default());
    }
    #[cfg(capacity)]
    {
        use tinkertoy_rs::scheduler::RoundRobin;
        let _ = Multi::<3, 2, true, _, _>::assemble(1, RoundRobin, Fifo::<2>::default());
    }
    #[cfg(dimensions)]
    {
        use tinkertoy_rs::{controller::Controller, memory::*};
        let _ = Controller::<_, Exact, 3, 2, true, _, ()>::assemble(
            Allocator::new(Fixed::<8>::new(3)),
            app,
        );
    }
}
