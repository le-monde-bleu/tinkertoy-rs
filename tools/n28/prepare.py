"""Build scratch regression drivers for the N28 worktree."""

from pathlib import Path as P
import sys, subprocess as sp, re

assert __debug__
base = "0b4f664ac7f96bed24e67236d6c36f290becb1a9"
sp.run([sys.executable, "-B", "tools/n27/prepare.py"], check=True)
out = P("results/open-assembly/n28")
for n in ("", "review", "full", "stations", "replay", "controls"):
    (out / n).mkdir(parents=True, exist_ok=True)
(out / ".gitattributes").write_bytes(b"* -text\n")
P("target/n28").mkdir(exist_ok=True)
dest = P("target/n28run")
dest.mkdir(exist_ok=True)
for p in [
    *P("target/n27run").glob("*"),
    *(P("tools/n27") / k for k in ("mixed.py", "trace.py", "test.ps1")),
]:
    if p.suffix not in (".json", ".ps1", ".py"):
        continue
    name = p.name if p.parent.name != "n27" else "new-" + p.name
    s = p.read_text(encoding="utf8")
    if name.startswith("new-"):
        s = (
            s.replace("target/n27", "target/n28")
            .replace("open-assembly/n27", "open-assembly/n28")
            .replace("mixed27-", "mixed28-")
            .replace("measured27-", "measured28-")
        )
    else:
        s = s.replace("18dc7bb011ae10a1e35b0047f3434d66aa1b7979", base)
        s = re.sub(r"(?<![0-9])27(?![0-9])", "28", s)
        if name == "review.py":
            s = s.replace("n26/review", "n27/review")
        if name == "audit27.py":
            s = s.replace('"26"', '"27"').replace('root / "n26"', 'root / "n27"')
        name = name.replace("27", "28")
    (dest / name).write_text(s, encoding="utf8", newline="\n")
assert base in (dest / "verify.py").read_text()
