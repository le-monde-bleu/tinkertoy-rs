use tt_contracts::transfer::{Channel, Phase, Tagged};
fn main() {
    let (mut x, mut y) = ([11], [22]);
    let mut a = Channel::<Tagged>::new(&mut x).unwrap();
    let mut b = Channel::<Tagged>::new(&mut y).unwrap();
    let mut first = a.submit().unwrap();
    first.bytes()[0] = 11;
    let _second = b.submit().unwrap();
    let foreign = b.give_back(first.stop()).is_ok();
    b.advance_device();
    let delivery = b.poll();
    let mut z = [33];
    let mut c = Channel::<Tagged>::new(&mut z).unwrap();
    let mut live = c.submit().unwrap();
    assert!(c.cancel());
    live.bytes()[0] = 44;
    let early = c.phase() == Phase::Free && !c.returned();
    let recovered = c.give_back(live.stop()).is_ok() && c.phase() == Phase::Free;
    println!("{foreign},{delivery:?},{early},{recovered}");
}
