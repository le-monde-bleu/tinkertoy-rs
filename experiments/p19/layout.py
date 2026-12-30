"""Target-side Rust layout without adding probes to the measured images."""

from common import *
import re

types = {
    "pool": "pool::Pool<(),3,32>",
    "writer": "Option<pool::Writer<'static,(),32>>",
    "ticket": "pool::Ticket<'static,(),32>",
    "receiver": "pool::Receiver<'static,(),32>",
    "request": "Request<'static>",
    "full": "Full<'static,2,2>",
    "auto": "Full<'static,2,2,{u32::MAX},InSlot>",
    "control": "compare::Full<'static,2,2,{u32::MAX}>",
    "ctrlpipe": "compare::Channel<2,2>",
}
src = """#![no_std]
#![forbid(unsafe_code)]
use tt_modules::services::{full::*,pool};
mod compare;
""" + "\n".join(
    f"#[used] pub static LAYOUT_{name}: [u8;core::mem::size_of::<{ty}>()]=[0;core::mem::size_of::<{ty}>()];"
    for name, ty in types.items()
)
result = {}
with tempfile.TemporaryDirectory(prefix="tt-p19-layout-", dir=P.home()) as tmp:
    w = P(tmp)
    (w / "probe.rs").write_text(src)
    for target in [arm, "i686-unknown-linux-gnu"]:
        rust = [
            "rustc",
            "--edition=2021",
            "--crate-type=lib",
            "--target",
            target,
            "-Cpanic=abort",
            "-Awarnings",
        ]
        sp.run(
            [*rust, "--crate-name", "tt_modules", P("modules/src/lib.rs").resolve()],
            cwd=w,
            check=True,
        )
        for mode in ("central", "local"):
            (w / "compare.rs").write_text(
                P("experiments/p19/compare.rs").read_text()
                + P("experiments/p19/" + mode + ".rs").read_text()
            )
            sp.run(
                [
                    *rust,
                    "--extern",
                    "tt_modules=libtt_modules.rlib",
                    "--emit=obj",
                    "-o",
                    "probe.o",
                    "probe.rs",
                ],
                cwd=w,
                check=True,
            )
            with (w / "probe.o").open("rb") as f:
                symbols = ELFFile(f).get_section_by_name(".symtab")
                sizes = {
                    re.search("LAYOUT_([a-z]+)", s.name)[1]: s["st_size"]
                    for s in symbols.iter_symbols()
                    if "LAYOUT_" in s.name and s["st_size"]
                }
                assert sizes.keys() == types.keys(), sizes
                result[target + "-" + mode] = sizes
r.write(dest / "layout.json", result)
