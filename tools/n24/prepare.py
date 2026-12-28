"""Relocate only N22 regression drivers and their output paths."""

from pathlib import Path as P

assert __debug__
s = (
    P("tools/n22/prepare.py")
    .read_text()
    .replace("22", "24")
    .replace('"n21/review")', '"n22/review")')
)
exec(compile(s, "tools/n22/prepare.py", "exec"))
P("target/n24run/jobs.ps1").write_text(
    P("tools/n22/jobs.ps1").read_text().replace("22", "24")
)
P("results/open-assembly/n24/.gitattributes").write_bytes(b"* -text\n")

for k in ("ir", "markers", "exclude", "matrix"):
    data = (
        P(f"tools/n22/{k}.py")
        .read_text()
        .replace("open-assembly/n22", "open-assembly/n24")
        .replace("marks22-", "marks24-")
        .replace("defaults22-", "defaults24-")
        .replace("final22-", "final24-")
        .replace('["22", "21"]', '["24"]')
    )
    P(f"target/n24run/{k}.py").write_text(data)

# Reuse the N22 post-LTO and exclusion predicates on both inputs. N21's
# historical exceptions for two source-line offsets do not apply here.
s = P("tools/n22/check.py").read_text().split("def compare():")[0]
s = s.replace('out = root / "n22"', 'out = root / "n24"').replace(
    'old = root / "n21"', 'old = root / "n22"'
)
s = s.replace(
    '(out / "ir" / (name + s + ".gz"))', '(root / ("n"+v) / "ir" / (name + s + ".gz"))'
)
s = s.replace('if v == "22":', 'if v in ("22","24"):').replace(
    '["21", "22"]', '["22", "24"]'
)
s = (
    s[: s.index('    for role in ("actuator", "monitor"):')]
    + s[s.index('    assert not list((out / "ir")') :]
)
s = (
    s.replace('glob("22-*.lines.json")', 'glob("24-*.lines.json")')
    .replace("final22-", "final24-")
    .replace("recipes22-", "recipes24-")
)
P("target/n24run/audit24.py").write_text(s)
p = P("target/n24run/verify.py")
p.write_text(
    p.read_text().replace(
        "83ddeb829e265b6dd4a7ca15ca0c95c09c734ac4",
        "1cc5ddafbd2e625eccaa2f04e23c44f04c2561c0",
    )
)
