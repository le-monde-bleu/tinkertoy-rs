"""Reuse the N25 regression suite without changing historical inputs."""

from pathlib import Path as P

assert __debug__
s = (
    P("tools/n25/prepare.py")
    .read_text()
    .replace('"25"', '"26"')
    .replace("n25", "n26")
    .replace("audit25", "audit26")
)
s = s.replace(
    "ed21a8281f0ca8b8f3a095e47550387164c2c6be",
    "780de0162e1f33b23951d9162620cd6756fdc580",
)
s = s.replace('"n24/review")', '"n25/review")')
exec(compile(s, "tools/n25/prepare.py", "exec"))
d = P("target/n26run")
assert "780de0162e1f33b23951d9162620cd6756fdc580" in (d / "verify.py").read_text()
p = d / "audit26.py"
p.write_text(
    p.read_text().replace('"24"', '"25"').replace('root / "n24"', 'root / "n25"')
)
for name in (
    "inline.py",
    "more.py",
    "layout.py",
    "trace.py",
    "cut.py",
    "reject.py",
    "test.ps1",
):
    s = (
        (P("tools/n25") / name)
        .read_text()
        .replace("n25", "n26")
        .replace("25-", "26-")
        .replace("2026-", "2025-")
        .replace("tools/n26/probe", "tools/n25/probe")
        .replace("reject25", "reject26")
    )
    (d / ("p-" + name)).write_text(s)
