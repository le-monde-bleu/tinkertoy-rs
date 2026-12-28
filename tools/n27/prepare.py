"""Relocate the frozen N26 suite into separate scratch and result directories."""

from pathlib import Path as P
import re, sys, subprocess as sp

assert __debug__
base = "18dc7bb011ae10a1e35b0047f3434d66aa1b7979"
sp.run([sys.executable, "-B", "tools/n26/prepare.py"], check=True)
out = P("results/open-assembly/n27")
for n in ("", "review", "full", "stations", "replay", "controls"):
    (out / n).mkdir(parents=True, exist_ok=True)
(out / ".gitattributes").write_bytes(b"* -text\n")
dest = P("target/n27run")
dest.mkdir(exist_ok=True)
for p in [
    *P("target/n26run").glob("*"),
    *(
        P("tools/n26") / k
        for k in ["alarm.py", "edge.py", "prune.py", "test.ps1", "privacy.py"]
    ),
]:
    if p.suffix not in [".py", ".ps1", ".json"]:
        continue
    s = p.read_text(encoding="utf8").replace(
        "780de0162e1f33b23951d9162620cd6756fdc580", base
    )
    s = re.sub(r"(?<![0-9])26(?![0-9])", "27", s)
    s = s.replace("tools/n27/probe", "tools/n26/probe")
    if p.name == "review.py":
        s = s.replace("n25/review", "n26/review")
    if p.name == "audit26.py":
        s = s.replace('"25"', '"26"').replace('root / "n25"', 'root / "n26"')
    (dest / p.name.replace("26", "27")).write_text(s, encoding="utf8", newline="\n")
assert base in (dest / "verify.py").read_text()
