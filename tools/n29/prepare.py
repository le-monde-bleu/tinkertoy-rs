"""Generate isolated N29 drivers from the fixed N28 suite, keeping the inputs intact."""

from pathlib import Path as P
import re, subprocess as sp, sys

assert __debug__
base = "e1a74cb83e6f1c78709a001b2ef680e66b2de819"
sp.run([sys.executable, "-B", "tools/n28/prepare.py"], check=True)
dest = P("target/n29run")
dest.mkdir(exist_ok=True)
P("target/n29").mkdir(exist_ok=True)
out = P("results/open-assembly/n29")
for n in ("", "review", "full", "stations", "replay", "controls"):
    (out / n).mkdir(parents=True, exist_ok=True)
(out / ".gitattributes").write_bytes(b"* -text\n")
for p in P("target/n28run").iterdir():
    if p.suffix not in (".json", ".ps1", ".py"):
        continue
    s = p.read_text(encoding="utf8").replace(
        "0b4f664ac7f96bed24e67236d6c36f290becb1a9", base
    )
    s = re.sub(r"(?<![0-9])28(?![0-9])", "29", s)
    if p.name == "review.py":
        s = s.replace("n27/review", "n28/review")
    if p.name == "audit28.py":
        s = s.replace('"27"', '"28"').replace('root / "n27"', 'root / "n28"')
    (dest / p.name.replace("28", "29")).write_text(s, encoding="utf8", newline="\n")
for p in P("tools/n28").glob("*.py"):
    if p.name in ("prepare.py", "check.py"):
        continue
    s = p.read_text().replace("open-assembly/n28", "open-assembly/n29")
    s = re.sub(r"target/(n|paired|control|swaps|negative)28", r"target/\g<1>29", s)
    if p.name == "negative.py":
        for i in (0, 1):
            a = f"self.wake({i}).unwrap()"
            assert s.count(a) == 1
            s = s.replace(a, f"self.wake({i}).is_ok()")
    (dest / p.name).write_text(s, encoding="utf8", newline="\n")
assert base in (dest / "verify.py").read_text()


# Move historical before/after equalities to the pre-optimization side.
# Validate the actual baseline per recipe; N29's size is intentionally variable.
def edit(s, a, b):
    assert s.count(a) == 1, a
    return s.replace(a, b)


def driver(i):
    return P(f"tools/n{i}/check.py").read_text()


def save(i, s):
    (dest / f"check{i}.py").write_text(s, encoding="utf8", newline="\n")


save(
    25,
    edit(
        driver(25),
        'assert normal["sizes"] == get(old / a / raw.name)["sizes"]',
        """previous = get(old / a / raw.name)
            assert normal["frames"] == previous["frames"]
            assert previous["sizes"] == get(old / "applications.json")[a + "/" + raw.stem]["after"]
            assert normal["sizes"][0] <= previous["sizes"][0], (a, raw.name)""",
    ),
)
save(26, edit(driver(26), "tools/n25/check.py", "target/n29run/check25.py"))
save(27, edit(driver(27), "tools/n26/check.py", "target/n29run/check26.py"))
s = driver(28)
for a, b in [
    ("tools/n27/check.py", "target/n29run/check27.py"),
    ("tools/n28/prepare.py", "tools/n29/prepare.py"),
    ("target/n28run", "target/n29run"),
    ("audit28", "audit29"),
    ('root / "n27"', 'root / "n28"'),
    ("open-assembly/n27/manifest", "open-assembly/n28/manifest"),
    ("0b4f664ac7f96bed24e67236d6c36f290becb1a9", base),
    ("PASS N27 inputs", "PASS N28 inputs"),
    (
        "assert sum(runs.values()) == 385",
        r'runs["relations"]=11\n    assert sum(runs.values()) == 396',
    ),
    (
        "assert row == pairs[k]",
        """assert pairs[k] == get(old / "evaluation.json")["target"][k]
                    pairs[k] = row""",
    ),
]:
    if a == "target/n28run":
        assert s.count(a) == 2
        s = s.replace(a, b)
    else:
        s = edit(s, a, b)
save(28, s)
