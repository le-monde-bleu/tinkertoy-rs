"""Size control only: retain N24 control flow and match N22 assertion text lengths via local aliases."""

from pathlib import Path as P
import sys, json

sys.path.insert(0, "tools/n10")
import external as ext
from boot import board, sha

assert __debug__
out = P("results/open-assembly/n24")
rows = {}
for arch, target in ext.targets.items():
    root = P("target/paired0024-" + arch).resolve()
    src = root / "source"
    p = src / "src/system/modules.rs"
    original = p.read_bytes()
    assert original == P("src/system/modules.rs").read_bytes()
    data = original.decode()
    parts = {}
    head, tail = data.rsplit("self.start().unwrap();", 1)
    assert tail.count("self.") == 5 and tail.count("sample") == 3
    data = (
        head
        + "let channel = self; channel.start().unwrap();"
        + tail.replace("self.", "channel.").replace("sample", "item")
    )
    try:
        p.write_bytes(data.encode())
        cache = root / "messages"
        ext.cargo(
            src / "examples/n15/pipeline",
            "build",
            "--release",
            "--frozen",
            "--target",
            target,
            extra={"CARGO_TARGET_DIR": str(cache)},
        )
        elf = cache / target / "release/node"
        assert b"assertion failed: channel.signal()" in elf.read_bytes()
        with elf.open("rb") as stream:
            parts = {
                s.name: s.data_size
                for s in board.ELFFile(stream).iter_sections()
                if s["sh_flags"] & 2
            }
        rows[arch] = dict(sha=sha(elf), sections=parts)
        print(arch, parts)
    finally:
        p.write_bytes(original)
(out / "messages.json").write_text(json.dumps(rows, indent=1) + "\n", newline="\n")
