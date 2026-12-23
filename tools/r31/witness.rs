#![forbid(unsafe_code)]
use tt_contracts::request::Ring;
use tt_control::WithQueue;
fn main() {
    for ops in ["16341255347", "161234", "1234587", "1234577"] {
        let mut buf = [[0]; 2];
        let mut x = WithQueue::<2, Ring<u16>>::new(&mut buf);
        let mut id = 1;
        let mut values = Vec::new();
        for (i, b) in ops.bytes().enumerate() {
            let op = b - b'0';
            if op == 1 && i > 0 {
                id = 2;
            }
            let request = if (ops == "16341255347" && i == 6) || (ops == "161234" && i >= 3) {
                1
            } else {
                id
            };
            values.push(if op >= 7 {
                x.try_consume(request, |_| (op == 7).then_some(()))
                    .map_or(0, |r| r.0)
            } else {
                x.command(op, request, if op == 2 { 79 } else { 0 }) as u8
            });
        }
        println!("{:?}", values);
    }
}
