"""Offline rustc probes. The same allocator client runs in Cargo and Miri."""
import json
from pathlib import Path
import shutil
import struct
import subprocess as sp
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from target_table import table_bytes

cases = {
    "forged": ("E0451", "private", "let _ = Block::<Fixed<32>> {owner:None, extent:Extent{start:0,len:32}};"),
    "twice": ("E0382", "moved", "let _ = a.free(b); let _ = a.free(b);"),
    "owner": ("E0505", "borrowed", "drop(a); drop(b);"),
}
types = ["Fixed<32>", "Fast<32>", "FreeList<2>", "Buddy<1>",
         "Allocator<Fixed<32>,Exact>", "Block<'static,Fixed<32>>"]
results = {"rustc": sp.check_output(["rustc", "-V"], text=True).strip(),
           "bytes": types, "negative": {}}
with tempfile.TemporaryDirectory(dir=Path.home(), prefix="tt-p6-") as tmp:
    root = Path(tmp)
    shutil.copy("modules/tests/allocator.rs", root)
    sizes = ", ".join(f"core::mem::size_of::<{t}>() as u32" for t in types)
    with (root / "allocator.rs").open("a", encoding="utf8") as client:
        client.write(f"\n#[used] pub static P6_LAYOUT:[u32;{len(types)}]=[{sizes}];\n")
    for target in ("host", "thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
        cc = ["rustc", "--edition=2021"]
        if target != "host":
            cc.extend(["--target", target])
        sp.run(cc + ["--crate-name", "tt_modules", "--crate-type=rlib",
                     Path("modules/src/lib.rs").resolve()], cwd=root, check=True)
        cc += ["--extern", "tt_modules=libtt_modules.rlib", "--crate-type=lib"]
        if target != "host":
            sp.run(cc + ["--emit=obj", "allocator.rs", "-o", "layout.o"], cwd=root, check=True)
            results[target] = struct.unpack(f"<{len(types)}I", table_bytes(root / "layout.o", b"P6_LAYOUT"))
            continue
        for name, (code, reason, body) in cases.items():
            src = """use tt_modules::memory::*;
fn probe() {
    let a = Allocator::<_,Exact>::new(Fixed::<32>::new(1));
    let b = a.allocate(32).unwrap();
""" + body + "}"
            p = sp.run(cc + ["--emit=metadata", "-"], cwd=root, input=src,
                       text=True, stderr=sp.PIPE)
            if not p.returncode or f"error[{code}]" not in p.stderr or reason not in p.stderr:
                raise RuntimeError(name + p.stderr)
            results["negative"][name] = code
print(json.dumps(results, indent=2))
