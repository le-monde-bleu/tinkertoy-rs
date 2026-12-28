"""Generate isolated regression drivers from the pinned N24 harness."""

from pathlib import Path as P

assert __debug__
s = P("tools/n24/prepare.py").read_text().replace("24", "25")
s = s.replace(
    "1cc5ddafbd2e625eccaa2f04e23c44f04c2561c0",
    "ed21a8281f0ca8b8f3a095e47550387164c2c6be",
)
s = s.replace('"n22/review")', '"n24/review")')
exec(compile(s, "tools/n24/prepare.py", "exec"))
d = P("target/n25run")
p = d / "audit25.py"
p.write_text(
    p.read_text().replace('"22"', '"24"').replace('root / "n22"', 'root / "n24"')
)
for name in ("probe.ps1", "downstream.py"):
    src = (
        (P("tools/n24") / name)
        .read_text()
        .replace("24", "25")
        .replace("tools/n25/", "tools/n24/")
    )
    (d / name).write_text(src)
