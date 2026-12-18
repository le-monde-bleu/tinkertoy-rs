"""Windows process cycles and Rust Instant elapsed time on identical fixed batches."""

import subprocess as sp, ctypes as c, tempfile, csv
from pathlib import Path
from cost import REVS, OUT
from isolate import changes

DRIVER = r"""
#![forbid(unsafe_code)]
mod wire;
mod kernel;
use std::{hint::black_box as bb, time::Instant, io::{self,BufRead}};
use kernel::{Kernel,Fifo,Cooperative};
fn main(){
    let original=*b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\x01\x00\x00\x00";
    let mut out=[0u8;64];
    let mut k=Kernel::<u8,Fifo,Cooperative,4>::new();
    for n in 0..5 { k.post(n).unwrap(); }
    assert!(k.post(6).is_err());
    println!("ready");
    for line in io::stdin().lock().lines(){
        let cmd=line.unwrap();
        let mut sum=0u64;
        let now=Instant::now();
        if cmd=="gateway" {
            for _ in 0..1000000 {
                let len=wire::translate(bb(&original),bb(&mut out)).unwrap();
                sum+=bb(&out)[len-1] as u64+len as u64;
            }
        } else {
            for n in 0..10000000 {
                let q=bb(&mut k);
                let v=q.leave().unwrap();
                assert_eq!(v,(n%5) as u8);
                q.post(v).unwrap();
                sum+=v as u64;
            }
        }
        println!("{} {}", now.elapsed().as_nanos(),sum);
    }
}
"""


def cycles(p):
    result = c.c_uint64()
    if not c.windll.kernel32.QueryProcessCycleTime(
        c.c_void_p(int(p._handle)), c.byref(result)
    ):
        raise c.WinError()
    return result.value


def main():
    with tempfile.TemporaryDirectory(dir="target") as d:
        root = Path(d)
        (root / "main.rs").write_text(DRIVER)
        stages = ["R0", "R9", "utf8", "bounds"]
        for tag in stages:
            for module in ["wire", "kernel"]:
                text = sp.check_output(
                    [
                        "git",
                        "show",
                        REVS.get(tag, REVS["R9"]) + ":src/" + module + ".rs",
                    ]
                ).decode()
                if tag in changes and changes[tag][1] == module:
                    _, _, old, new = changes[tag]
                    assert text.count(old) == 1
                    text = text.replace(old, new)
                (root / (module + ".rs")).write_text(text, encoding="utf8")
            sp.run(
                [
                    "rustc",
                    "--edition=2021",
                    "-Adead_code",
                    "-Copt-level=s",
                    "-Clto",
                    "-Cpanic=abort",
                    "-Ccodegen-units=1",
                    root / "main.rs",
                    "-o",
                    root / (tag + ".exe"),
                ],
                check=True,
            )
        ps = {}
        rows = []
        try:
            for tag in stages:
                p = ps[tag] = sp.Popen(
                    [root / (tag + ".exe")], stdin=sp.PIPE, stdout=sp.PIPE, text=True
                )
                assert p.stdout.readline().strip() == "ready"
            for role, extra, n in [
                ("gateway", "utf8", 1000000),
                ("queue", "bounds", 10000000),
            ]:
                sums = set()
                for i in range(13):
                    order = ["R0", "R9", extra]
                    order = order[i % 3 :] + order[: i % 3]
                    if i % 2:
                        order.reverse()
                    for stage in order:
                        p = ps[stage]
                        before = cycles(p)
                        p.stdin.write(role + "\n")
                        p.stdin.flush()
                        line = p.stdout.readline()
                        count = cycles(p) - before
                        elapsed, checksum = map(int, line.split())
                        sums.add(checksum)
                        assert len(sums) == 1 and count > 0
                        rows.append(
                            dict(
                                role=role,
                                pair=i,
                                stage=stage,
                                n=n,
                                cycles=count,
                                ns=elapsed,
                                checksum=checksum,
                            )
                        )
        finally:
            for p in ps.values():
                p.stdin.close()
                assert p.wait() == 0
        with (OUT / "host.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys())
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
