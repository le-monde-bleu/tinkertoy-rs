#![forbid(unsafe_code)]
use contract_check::{policy, scope};
fn main() {
    let a: Vec<_> = std::env::args().collect();
    match a[1].as_str() {
        "seal" => println!("{}", scope(false)),
        "historical" => print!(
            "{}",
            policy::decide(&a[2], &a[3], &a[4].split(',').collect::<Vec<_>>(), true)
                .replace("matched N6", "matched R33")
        ),
        "impact" => {
            let parse = |s: &str| {
                s.split(',')
                    .filter(|x| !x.is_empty())
                    .map(|x| {
                        let (k, v) = x.split_once('=').unwrap();
                        (k.to_string(), v.to_string())
                    })
                    .collect()
            };
            for (u, deps, reason, key) in
                contract_check::impact::evaluate(&parse(&a[2]), &parse(&a[3]), &a[4], &parse(&a[5]))
            {
                println!("{u},{deps},{reason},{key}");
            }
        }
        _ => panic!("expected seal, historical or impact"),
    }
}
