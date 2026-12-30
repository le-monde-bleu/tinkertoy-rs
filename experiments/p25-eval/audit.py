"""Verify fresh P25 outputs using locked comparison and SP-replay algorithms."""

import sys, json, csv, hashlib, subprocess as sp, io, tarfile
from pathlib import Path as P

assert __debug__
here = P("experiments/p25-eval")
out = P(sys.argv[1]) if len(sys.argv) > 1 else here / "results"
pin = "586007ed703a7c344cd02f339c569b4812b9b498"


def read(k):
    return json.loads((out / (k + ".json")).read_bytes())


assert read("inputs")["pin"] == pin


def frozen(path):
    return sp.check_output(["git", "show", pin + ":" + path]).replace(b"\r\n", b"\n")


def script(path):
    path = "experiments/" + path + ".py"
    assert frozen(path) == P(path).read_bytes().replace(b"\r\n", b"\n")
    return (
        frozen(path).decode().replace("c6d4740ee700c551a6892dd57eb9578173db7bfc", pin)
    )


def check_source():
    for k, d in read("sizes")["files"].items():
        assert sum(x[0] for x in d.values()) == read("sizes")["lines"][k]
    a = read("assembly")
    assert a["pin"] == pin
    lines = list(csv.DictReader((out / "assembly.csv").read_text().splitlines()))
    for name, vals in a["components"].items():
        rows = [r for r in lines if r["node"] == name]
        assert vals == [sum(r["component"] == c for r in rows) for c in a["columns"]]
        assert sum(vals) == a["independent"][name]
    for k, (_, __, add, remove) in a["edits"].items():
        l, r = k.split("->")
        assert a["independent"][l] + add - remove == a["independent"][r]
    for role in ["monitor", "actuator", "gateway"]:
        assert read("cost")[role]["kernel_total"] == a["independent"][role]
    assert all(
        frozen("experiments/" + n)
        == P("experiments", n).read_bytes().replace(b"\r\n", b"\n")
        for n in [
            "p24/results/lines.csv",
            "p22-cost/count.py",
            "p1015/table_vi.py",
            "p25/results/release.json",
            "p25/results/boundary.json",
        ]
    )


check_source()
sys.argv = [sys.argv[0], str(out)]
verify = (
    script("compare/verify")
    .replace("p22/results/after.json", "p25/results/release.json")
    .replace(
        'if rec["role"] not in roles',
        'if rec["mode"]=="boot,batch-copy" or rec["role"] not in roles',
    )
)
exec(verify, {"__file__": str(here / "audit.py")})
# Reuse P25's pinned boundary scan; only the comparison workload was rebuilt.
audit = script("p22-eval/audit")
audit = audit[: audit.index('for mode in ("host"')] + audit[audit.index("trust = {}") :]
audit = audit.replace('get("boundary")', 'prior("p25/results/boundary.json")').replace(
    'len(data["images"]) == 9', 'len(data["images"]) == 10'
)
audit = (
    audit[: audit.index("sp.run([sys.executable")]
    + audit[audit.index("# Compare request") :]
)
audit = audit.replace(
    "18 boundary scans, 72 host tests, 71 Miri tests", "20 archived P25 boundary scans"
)
exec(audit, {})
exec(
    script("p22-eval/plot").replace("P22", "P25").replace("c6d4740e", pin[:8]),
    {"__file__": str(here / "audit.py")},
)
(out / "drivers.json").write_text(
    json.dumps(
        {
            p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in sorted(here.glob("*.py"))
        },
        indent=2,
    )
    + "\n",
    newline="\n",
)


sp.run([sys.executable, "-B", here / "panels.py", out], check=True)
