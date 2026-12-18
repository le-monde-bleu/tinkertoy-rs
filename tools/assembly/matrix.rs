use tinkertoy_rs::{
    schedule_profile,
    scheduler::{assembly::*, Multi, RoundRobin},
};
macro_rules! run{
    ($i:expr,$queue:expr,$create:ty,$wake:ty,$tick:ty)=>{{
        schedule_profile!(Config{
            Create=>$create,Wake=>$wake,Block=>Standard,Yield=>Standard,Tick=>$tick,Terminate=>Standard
        });
        let mut s=Assembler::<_,Config>::new($queue);
        assert_eq!(s.send(Create(0,1)),Ok(Some(0)));
        print!("{},",$i);
        let step=|r:Outcome|print!("{}",r.unwrap().unwrap());
        for (id,level) in [(1,3),(2,2),(3,0)]{step(s.send(Create(id,level)))}
        let saved=s.scheduler().current().unwrap();
        step(s.send(Block));
        step(s.send(Wake(saved)));
        for _ in 0..3{step(s.send(Tick))}
        step(s.send(Yield));
        let balances:[u16;4]=core::array::from_fn(|i|s.scheduler().remaining(i).unwrap());
        for _ in 0..3{step(s.send(Terminate))}
        assert_eq!(s.send(Terminate),Ok(None));
        print!(",");
        for left in balances{print!("{left}")}
        println!();
    }}
}
macro_rules! queues {
    ($i:expr,$c:ty,$w:ty,$t:ty) => {
        run!(
            $i,
            Multi::<4, 4, false, _, _>::assemble(2, RoundRobin, Fifo::<4>::default()),
            $c,
            $w,
            $t
        );
        run!($i + 1, Multi::<4, 4, false>::new(2), $c, $w, $t);
    };
}
macro_rules! group {
    ($i:expr,$t:ty) => {
        queues!($i, Keep, Keep, $t);
        queues!($i + 2, Higher, Keep, $t);
        queues!($i + 4, Keep, Balance, $t);
        queues!($i + 6, Higher, Balance, $t);
    };
}
fn main() {
    group!(0, Ignore);
    group!(8, Rotate);
    group!(16, Countdown<Standard>);
}
