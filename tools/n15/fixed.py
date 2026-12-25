"""Replay in a disposable checkout using the original absolute Cargo kit path."""

from pathlib import Path
import sys

path = Path("tools/n14/board.py")
sys.path.insert(0, str(path.parent))
kit = (Path(sys.argv.pop()) / "target/n14").resolve(strict=True)
assert (
    path.read_bytes() == (kit.parent.parent / path).read_bytes()
    or path.read_text() == (kit.parent.parent / path).read_text()
)
anchor = 'root = P("target/n14") /'
source = path.read_text()
assert source.count(anchor) == 1 and sys.argv[2] == "run"
exec(compile(source.replace(anchor, f"root = P({str(kit)!r}) /"), str(path), "exec"))
