"""A downstream queue outside the framework. Both targets must call its push and pop."""

import json, tempfile, sys, subprocess as sp
from pathlib import Path
from platform20 import capture, OUT, plan
from board import message
from measure import BASE, layout

QUEUE = """#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::request::Queue;
pub struct Circular<T:Copy,const N:usize>([Option<T>;N]);
impl<T:Copy,const N:usize> Default for Circular<T,N>{
 fn default()->Self{Self([None;N])}
}
impl<T:Copy,const N:usize> Queue<T> for Circular<T,N>{
 fn push(&mut self,value:T)->bool{
  if let Some(slot)=self.0.iter_mut().find(|v|v.is_none()){*slot=Some(value);true}else{false}
 }
 fn pop(&mut self)->Option<T>{
  let result=self.0.first_mut()?.take();self.0.rotate_left(1);result
 }
}
"""


def verify():
    for arch in ["arm", "ia32"]:
        base = OUT / arch / "pipeline-custom"
        data = json.loads((base / "frames.json").read_bytes())
        expected = [["", "2a"]]
        if arch == "arm":
            expected.insert(
                0, ["", message(0, BASE + layout(base / "monitor.elf")[3][0][0]).hex()]
            )
        assert data == expected
    assert json.loads((OUT / "extension.json").read_bytes()) == {
        "source": QUEUE,
        "invalid": ["backend selection", "E0277"],
    }


def run():
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        root = Path(tmp).resolve()
        pkg = root / "experiment"
        backend = root / "custom"
        sdk = [sys.executable, "sdk/compose.py"]
        sp.run(sdk + ["new", "pipeline", pkg], check=True)
        # The Queue trait belongs to the pipeline API, not the narrow Pool package.
        sp.run(sdk + ["new", "pipeline", backend], check=True)
        (backend / "system.toml").unlink()
        source = backend / "src/lib.rs"
        source.write_text(QUEUE)
        config = pkg / "system.toml"
        regular = config.read_text()
        config.write_text(regular + '\n[backends]\nqueue = "../custom"\n')
        for arch in ["arm", "ia32"]:
            assert plan(pkg, arch)["dependencies"]["fifo"] == str(backend)
            capture(arch, "pipeline-custom", pkg)
        source.write_text(QUEUE.split("impl<T:Copy,const N:usize> Queue")[0])
        result = sp.run(
            sdk + ["build", pkg, "-o", root / "bad.elf"], capture_output=True
        )
        assert (
            result.returncode
            and b"E0277" in result.stderr
            and b"Circular" in result.stderr
        ), result.stderr
        config.write_text(config.read_text().replace("circular", "shift"))
        result = sp.run(sdk + ["check", pkg], capture_output=True)
        assert result.returncode and b"backend selection" in result.stderr
        (OUT / "extension.json").write_text(
            json.dumps(dict(source=QUEUE, invalid=["backend selection", "E0277"]))
            + "\n"
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if "--check" not in sys.argv:
        run()
    verify()
    print("Custom queue PASS")
