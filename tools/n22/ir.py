"""Recover post-LTO IR only when its loadable sections match the actual test ELF."""

import sys, hashlib, json, gzip
from pathlib import Path as P

sys.path.insert(0, "tools/n10")
import external as ext
from boot import board

assert __debug__
a = sys.argv[1]
out = P("results/open-assembly/n22/ir")
out.mkdir(parents=True, exist_ok=True)


def sections(f):
    with f.open("rb") as b:
        return [
            (s.name, s["sh_addr"], s.data_size, s["sh_flags"], s.data())
            for s in board.ELFFile(b).iter_sections()
            if s["sh_flags"] & 2
        ]


for v in sys.argv[2:] or ["22", "21"]:
    w = P("target/defaults" + v + "-" + a).resolve()
    t = ext.targets[a]
    d = w / "cache" / t / "release"
    for f in sorted(w.glob("default-*.elf")):
        r = f.stem[8:]
        k = v + "-" + a + "-" + r
        rec = json.loads(
            next(
                P("results/open-assembly/n" + v + "/defaults-" + a).glob(r + "-*.json")
            ).read_bytes()
        )
        assert rec["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
        p = w / "source/examples/n15" / r
        ext.cargo(
            p,
            "rustc",
            "--release",
            "--frozen",
            "--target",
            t,
            "--",
            "--emit=llvm-ir,link",
            extra={"CARGO_TARGET_DIR": str(w / "cache")},
        )
        actual = sections(f)
        rebuilt = sections(d / "node")
        if actual != rebuilt:
            # N21's monitor/actuator were recorded before a cfg(thermal) edit
            # moved two panic locations. Never relax the N22 comparison.
            assert v == "21" and a == "ia32" and r in ["actuator", "monitor"], k
            moved = []
            for x, y in zip(actual, rebuilt, strict=True):
                if x == y:
                    continue
                assert x[:4] == y[:4] and x[0] == ".rodata", k
                for i, (b, c) in enumerate(zip(x[4], y[4], strict=True)):
                    if b == c:
                        continue
                    assert (b, c) in [(185, 187), (240, 252)], (k, i, b, c)
                    moved.append([i, b, c])
            assert [row[1:] for row in moved] == [[185, 187], [240, 252]]
            print("N21 location changes", r, moved, flush=True)
            (out / (k + ".lines.json")).write_text(
                json.dumps(moved) + "\n", newline="\n"
            )
        (ll,) = [
            p
            for p in (d / "deps").glob("node-*.ll")
            if p.with_suffix("").read_bytes() == (d / "node").read_bytes()
        ]
        print(k, ll.name, flush=True)
        for suffix, b in [("ll", ll.read_bytes()), ("elf", f.read_bytes())]:
            (out / (k + "." + suffix + ".gz")).write_bytes(gzip.compress(b, mtime=0))
