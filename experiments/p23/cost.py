"""Recompute both source trees. Reuse the P22 filters, categories and exact LCS."""

import sys, json, re, csv, tempfile, io, tarfile, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "experiments/p22-cost")
import count as c

out = P("experiments/p23/results")
base = "2c21c037f215369eeb0142276b185beb8dc5597b"
assert __debug__
metrics = {}
exec(
    "def stats("
    + P("experiments/p22/audit.py")
    .read_text()
    .split("def stats(")[1]
    .split("roles =")[0],
    globals(),
)
paths = ["modules/src", "composition/src", "foundation", "systems", "apps/actuator/src"]
current = {
    "monitor": {
        **c.events,
        "systems/monitor/src/main.rs": "M12-14,71-88 B15-17,90-90 S18-18 C41-42,47-47 I43-45,59-70 A48-54 D57-58",
    },
    "actuator": {
        **c.events,
        "systems/actuator/src/main.rs": "M13-15,47-47,77-90 B16-18,92-92 S19-19 C43-44,49-49 I45-46,51-61,74-76 A63-69 D72-73",
        "apps/actuator/src/lib.rs": "M12-18",
    },
    "gateway": {
        "systems/gateway/src/main.rs": "T10-13 M21-39 C41-42 B44-44,46-55,59-61,123-123 A45-45,56-58,63-63 D109-118,120-122 I119-119",
        "systems/gateway/src/lib.rs": "C4-5,7-8,15-15,20-20,22-22,24-24 S14-14,16-18,23-23 T21-21",
    },
}
previous = {
    **c.recipes,
    "gateway": {
        **c.recipes["gateway"],
        "systems/gateway/src/main.rs": "T10-13 M21-36,62-95 C38-39 B41-41,43-52,56-58,158-158 A42-42,53-55,60-60 D140-150,152-153,155-157 I151-151,154-154",
    },
}


def mode(old, f, n):
    if old:
        return c.gateway_only(f, n - int(f == "main.rs" and n >= 21))
    if f == "main.rs":
        if n in (10, 12, 23, 25, 31, 33, 35, 37):
            return "cfg"
        if n in (11, 13, 24, 32, 38):
            return "batch"
        if n in (26, 34, 36):
            return "word"
    if f == "lib.rs" and n == 21:
        return "word"
    return "common"


def audit(folder, old, writer):
    label = "before" if old else "after"
    roles = previous if old else current
    byrole = {}
    hashes = {}
    for role, spec in roles.items():
        rows = byrole[role] = {}
        for f, m in c.vi.audit(folder, spec, False)["files"].items():
            hashes[f] = m["sha256"]
            lines = (folder / f).read_text().splitlines()
            for n in m["substantive"]:
                code = c.tag(spec[f], n)
                selection = mode(old, P(f).name, n) if role == "gateway" else "common"
                text = lines[n - 1].split("//")[0].strip()
                assert not text.startswith(("use ", "pub use ", "mod "))
                rows[f, n] = (code, text, selection)
                writer.writerow(
                    [
                        label,
                        role,
                        f,
                        n,
                        c.vi.categories[c.vi.codes.index(code)],
                        selection,
                    ]
                )
    for path in ["batch", "word"]:
        byrole[path] = {
            k: v for k, v in byrole["gateway"].items() if v[2] in ("common", path)
        }
    totals = {k: len(v) for k, v in byrole.items()}
    edits = {
        a + "->" + b: c.delta(byrole[a], byrole[b])[0]
        for a, b in [
            ("monitor", "actuator"),
            ("monitor", "batch"),
            ("monitor", "word"),
            ("monitor", "gateway"),
            ("word", "batch"),
            ("word", "gateway"),
        ]
    }
    if old:
        prior = json.loads(P("experiments/p22-cost/summary.json").read_bytes())
        assert list(totals.values()) == [65, 70, 160, 124, 129]
        for k, v in edits.items():

            def prev(x):
                return "p22-" + x if x in roles else x

            assert prior["edits"]["->".join(map(prev, k.split("->")))] == v

    def stat(files):
        return stats(
            "\n".join(p.read_text(encoding="utf8") for p in sorted(set(files)))
        )

    system = folder / "systems"
    sources = [
        p
        for n in "monitor actuator gateway sampler pipeline lifecycle thermal edge".split()
        for p in (system / n / "src").glob("*.rs")
    ]
    sources.extend(
        p for p in (system / "shared").rglob("*.rs") if "tests" not in p.parts
    )
    framework = [
        p
        for name in paths[:3]
        for p in (folder / name).rglob("*")
        if p.suffix in (".rs", ".s") and p.name != "link.rs" and "tests" not in p.parts
    ]
    metrics[label] = dict(
        inputs=hashes,
        independent=totals,
        edits=edits,
        entry=stat([p for p in sources if p.name == "main.rs"]),
        systems=stat(sources),
        framework=stat(framework),
        combined=stat(framework + sources),
        foundation=stat([p for p in framework if "foundation" in p.parts]),
    )
    print(label, totals, edits)
    print({k: v for k, v in metrics[label].items() if "loc" in v})


with tempfile.TemporaryDirectory(dir=P.home(), prefix="tt23-cost-") as temp, (
    out / "lines.csv"
).open("w", newline="") as log:
    with tarfile.open(
        fileobj=io.BytesIO(sp.check_output(["git", "archive", base, *paths]))
    ) as ar:
        for f in ar:
            if f.isfile():
                p = P(temp) / f.name
                assert P(temp) in p.resolve().parents
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(ar.extractfile(f).read())
    wr = csv.writer(log, lineterminator="\n")
    wr.writerow(["version", "role", "file", "line", "category", "mode"])
    audit(P(temp), True, wr)
    audit(P("."), False, wr)
assert metrics["before"]["foundation"] == metrics["after"]["foundation"]
sp.run(["git", "diff", "--quiet", base, "--", "foundation", "apps"], check=True)
(out / "cost.json").write_text(
    json.dumps(
        dict(
            base=base,
            edit_columns=["shared", "retained", "added", "removed"],
            **metrics
        ),
        indent=2,
    )
    + "\n",
    newline="\n",
)
