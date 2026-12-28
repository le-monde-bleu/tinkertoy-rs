//! Q+ from the supplied fifth-round Q/8. Keep its four source snapshots intact.
#![forbid(unsafe_code)]
#![cfg(test)]
#![allow(unused_variables)]
include!("base.rs");
include!("gate.rs");
include!("epoch.rs");
include!("app.rs");

#[test]
fn stale(){
 let (mut a,mut b,mut c,mut d)=([0;32],[0;32],[0;32],[0;32]);
 let mut old=App::new([&mut a,&mut b]);
 let mut current=App::new([&mut c,&mut d]);
 for s in [&mut old,&mut current]{
  assert_eq!(s.step(0,1,0),1);
  assert_eq!(s.step(0,2,81),1);
 }
 let w=old.writes[0].take().unwrap();
 let done=current.pool.put(w.stop()).unwrap_err();
 assert!(old.pool.put(done).is_ok());
 assert_eq!(old.step(0,5,0),1);
 current.inject(0,old.last.unwrap());
 assert_eq!(current.step(0,4,0),1);
 assert_eq!(current.step(0,6,0),0);
 assert_eq!(current.step(0,5,0),1);
 assert_eq!(current.step(0,6,0),81);
 assert_eq!(current.step(0,8,0),1);
 let first=current.attempt.unwrap();
 assert_eq!(current.ack(first,false),0);
 assert_eq!(current.step(0,8,0),1);
 assert_eq!(current.ack(first,true),0);
 assert_eq!(current.step(0,7,1),81);
 assert_eq!(current.step(0,6,0),0);
}
#[test]
fn cancel(){
 let (mut x,mut y)=([0;32],[0;32]);
 let mut q=App::new([&mut x,&mut y]);
 for (op,r) in [(1,1),(3,1),(1,0),(2,1),(4,1),(6,0),(1,1),(2,1),(5,1),(6,0),(4,1),(6,7)]{
  assert_eq!(q.step(0,op,7),r);
 }
}
#[cfg(not(miri))]
#[test]
fn stress(){
 let (mut x,mut y)=([0;32],[0;32]);
 let mut q=App::new([&mut x,&mut y]);
 let data=include_bytes!("../../../n27/probe/events.bin");
 assert_eq!(data.len(),200000);
 for (i,row) in data.chunks_exact(4).enumerate(){
  assert_eq!(q.step(row[0] as usize,row[1],row[2]),row[3],"step {}",i+1);
 }
}
