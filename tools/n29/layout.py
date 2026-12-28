"""Matched tests for mutually exclusive ownership storage and fixed command loops."""

import relations as r
import sys

r.out = r.out.parent / "layout"
r.out.mkdir(exist_ok=True)
r.modes = ["reference", "packed", "unroll", "combined"]
original = r.change


def layout(mode, root):
    original("full", root)
    src = root / "tools/n27/client/src"
    if mode in ("packed", "combined"):
        r.put(src / "journal.rs", r.read("tools/n29/packed.rs"))
    if mode in ("unroll", "combined"):
        path = src / "lib.rs"
        s = r.splice(
            r.read(path),
            "                for (op, v)",
            "                self.sequence",
            """                assert!(self.control.command(1,k,0));
                assert!(self.control.command(2,k,y));
                assert!(self.control.command(3,k,0));
                assert!(self.control.command(4,k,0));
""",
        )
        r.put(path, s)


r.change = layout
if __name__ == "__main__":
    r.run(sys.argv[1], "l29-")
