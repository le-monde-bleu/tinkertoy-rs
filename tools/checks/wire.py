"""Compare all one-byte mutations of the reference frame, including partial writes."""

import subprocess as sp
import tempfile
from pathlib import Path
from run import snapshot

driver = r"""
mod old;
mod new;
fn main() {
    let original=*b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\x01\x00\x00\x00";
    let mut cases=0;
    let mut good=0;
    for i in 0..32 {
        for value in 0..=255 {
            let mut frame=original;
            frame[i]=value;
            for length in 0..=64 {
                let mut a=[0xa5u8;64];
                let mut b=a;
                let expected=old::translate(&frame,&mut a[..length]);
                let got=new::translate(&frame,&mut b[..length]);
                assert_eq!(got,expected,"index={i} byte={value} capacity={length}");
                assert_eq!(a,b,"index={i} byte={value} capacity={length}");
                cases+=1;
                good+=usize::from(got.is_some());
            }
        }
    }
    assert!(good>0 && good<cases);
    println!("{} cases, {good} accepted, {} rejected",cases,cases-good);
}
"""

with tempfile.TemporaryDirectory(dir="target") as path:
    root = Path(path)
    (root / "old.rs").write_bytes(snapshot()["src/wire.rs"])
    (root / "new.rs").write_bytes(Path("components/services/src/wire.rs").read_bytes())
    (root / "main.rs").write_text(driver)
    for fmt in (False, True):
        exe = root / "diff.exe"
        cmd = [
            "rustc",
            "--edition=2021",
            "-O",
            "-Adead_code",
            root / "main.rs",
            "-o",
            exe,
        ]
        if fmt:
            cmd += ["--cfg", 'feature="fmt-http"']
        sp.run(cmd, check=True)
        print("fmt-http" if fmt else "bytes", flush=True)
        sp.run([exe], check=True)
