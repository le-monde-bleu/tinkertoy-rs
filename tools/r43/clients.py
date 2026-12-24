"""Re-use the reviewed R38 driver, route all evidence to R43."""

import json, subprocess as sp, sys, tempfile
from pathlib import Path

sys.path[:0] = ["tools/r38", "target/r43/.emu"]
import external

external.W = Path("target/r43").resolve()
external.OUT = Path("results/foundation/r43")
external.OUT.mkdir(parents=True, exist_ok=True)
original = external.run


def boot(arch, elf):
    if arch == "ia32":
        return sp.check_output(
            ["node", Path("tools/r43/boot.mjs").resolve(), elf],
            cwd=external.W,
            timeout=45,
        )
    return original(arch, elf)


external.run = boot


def probe():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        sp.run(
            [
                "rustc",
                "--edition=2021",
                "--crate-type=rlib",
                "--crate-name=tt_foundation",
                "src/foundation/lib.rs",
                "--out-dir",
                d,
            ],
            check=True,
        )
        sp.run(
            [
                "rustc",
                "--edition=2021",
                "--crate-name=tinkertoy_rs",
                "--crate-type=rlib",
                "src/lib.rs",
                "--out-dir",
                d,
            ],
            check=True,
        )
        exe = d / "compare.exe"
        sp.run(
            [
                "rustc",
                "--edition=2021",
                "tools/r39/compare.rs",
                "--extern",
                f"tinkertoy_rs={d}/libtinkertoy_rs.rlib",
                "-o",
                exe,
            ],
            check=True,
        )
        (external.OUT / "offsets.csv").write_bytes(sp.check_output([exe]))
        cases = {
            "double release": ("p.release(g);p.release(g);", "E0382"),
            "forged": ("let _=g.slot;", "E0616"),
            "foreign": ("with_pool::<2,_>(&mut b, |mut q|q.release(g));", "E0521"),
            "borrowed": ("let r=p.bytes(&g);p.release(g);r[0]=1;", "E0499"),
            "copied": ("let _=g.clone();", "E0599"),
        }
        results = {}
        for name, (line, reason) in cases.items():
            source = d / "reject.rs"
            source.write_text(
                """#![forbid(unsafe_code)]
use tt_foundation::grant::*;
struct P;
impl Placement for P {fn suggest(_:View<'_>,n:usize)->Option<Candidate>{Some(Candidate{start:0,length:n})}}
fn main(){
 let mut a=[0;16];let mut b=[0;16];
 with_pool::<2,_>(&mut a,|mut p|{
 let g=p.allocate::<P>(8,1).unwrap();
 """
                + line
                + """
 });
}"""
            )
            r = sp.run(
                [
                    "rustc",
                    "--edition=2021",
                    "--emit=metadata",
                    "--error-format=json",
                    "--extern",
                    f"tt_foundation={d}/libtt_foundation.rlib",
                    source,
                    "--out-dir",
                    d,
                ],
                capture_output=True,
            )
            ids = [
                j["code"]["code"]
                for j in map(json.loads, r.stderr.splitlines())
                if j.get("code") and j["level"] == "error"
            ]
            assert r.returncode and set(ids) == {reason}, (name, ids, r.stderr[:320])
            results[name] = ids
        (external.OUT / "grant-rejections.json").write_text(
            json.dumps(results, indent=2) + "\n", newline="\n"
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    probe()
    external.main()

    import scenario_image, hashlib

    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        for arch in ("arm", "ia32"):
            elf = Path(tmp) / "scenario.elf"
            scenario_image.build(Path("tools/r43/scenario.rs"), arch, elf)
            data = boot(arch, elf)
            assert data == b"REUSE LIMIT\nLIFO\nDONE\n", data
            rows[arch] = dict(
                output=data.decode(),
                sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
            )
    (external.OUT / "scenario.json").write_text(
        json.dumps(rows, indent=2) + "\n", newline="\n"
    )
