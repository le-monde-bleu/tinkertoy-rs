"""Approximate linked source coverage from an optimized fat-LTO companion build."""

from collections import Counter, defaultdict
import json, re, os, csv
from pathlib import Path


def write(out, name, header, rows):
    with (out / name).open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)


def parse(file):
    lines = file.read_text(encoding="utf8").splitlines()
    md = {k: v for k, v in re.findall(r"^!(\d+) = (.*)$", "\n".join(lines), re.M)}

    def field(body, key):
        m = re.search(r"\b" + key + r": !?(\d+)", body)
        return m[1] if m else None

    def point(k):
        loc = md.get(k, "")
        number = int(field(loc, "line") or 0)
        if not number:
            return None
        seen = set()
        while k and k not in seen:
            seen.add(k)
            obj = md.get(k, "")
            match = re.search(r'DIFile\(filename: "([^"]+)"', obj)
            if match:
                name = match[1].replace("\\\\", "/").split("/@/")[0]
                if name.startswith("/tt/"):
                    name = os.path.normpath(name[4:]).replace("\\", "/")
                if "foundation/" in name:
                    owner = "foundation"
                elif name == "client.rs":
                    owner = "client"
                elif name == "shim.rs":
                    owner = "shim"
                elif name.endswith("placement.rs") or "policies/" in name:
                    owner = "policy"
                else:
                    owner = "external"
                return owner, name, number
            k = field(obj, "file") or field(obj, "scope")

    hits = defaultdict(Counter)
    unknown = inside = funcs = instructions = 0
    for line in lines:
        if line.startswith("define "):
            funcs += 1
            inside = True
        if line == "}":
            inside = False
        if not inside or not re.match(r"^  (?:%[^ ]+ = |[a-z])", line):
            continue
        if "@llvm.dbg." in line or line.lstrip().startswith("#dbg"):
            continue
        instructions += 1
        dbg = re.search(r"!dbg !(\d+)", line)
        key = dbg[1] if dbg else None
        loc = point(key)
        if loc:
            hits[loc]["inline" if field(md[key], "inlinedAt") else "direct"] += 1
        else:
            unknown += 1
        seen = set()
        while key and key not in seen:
            seen.add(key)
            key = field(md[key], "inlinedAt")
            pos = point(key)
            if pos:
                hits[pos]["callsite"] += 1
    assert instructions == unknown + sum(
        x["direct"] + x["inline"] for x in hits.values()
    )
    return funcs, instructions, unknown, hits


def collect(root, out):
    counts = []
    details = []
    commands = {}
    for p in sorted((root / "target/ir46").glob("*.ll")):
        info = json.loads(p.with_suffix(".json").read_bytes())
        arch, name = info["arch"], info["case"]
        commands[p.stem] = info
        funcs, n, unknown, hits = parse(p)
        by = Counter(x[0] for x in hits)
        assert by["foundation"] and by["client"]
        counts.append(
            [
                arch,
                name,
                int(info["same_load"]),
                funcs,
                n,
                unknown,
                sum(by.values()),
                *[
                    by[a]
                    for a in ["foundation", "client", "policy", "shim", "external"]
                ],
            ]
        )
        for (owner, path, line), c in sorted(hits.items()):
            assert ":" not in path
            details.append(
                [arch, name, owner, path, line, c["direct"], c["inline"], c["callsite"]]
            )
    assert len(counts) == 12
    write(
        out,
        "lcs.csv",
        "arch case same_load functions ir_lines unknown source_lines foundation client policy shim external",
        counts,
    )
    write(
        out,
        "locations.csv",
        "arch case owner path line direct inline callsite",
        details,
    )
    (out / "ir.json").write_text(json.dumps(commands, indent=2) + "\n", newline="\n")


if __name__ == "__main__":
    import sys

    out = Path("results/foundation/r46")
    out.mkdir(exist_ok=True, parents=True)
    collect(Path(sys.argv[1]), out)
