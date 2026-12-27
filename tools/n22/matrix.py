"""Counterfactual rebuilds of all 222 successful application configurations.
Use the test scratch copy, keep the measured binaries and production sources intact.
"""

from exclude import P, sp, json, sys, ext, modules, unit, digest, root
from collections import defaultdict

assert __debug__


def selected(a, r, opts):
    m = modules(r, a)
    if r == "pipeline":
        for flag, old, new in [
            ("dynamic", "fixed", "controller memory task attributes"),
            ("dense", "table", "events"),
            ("multi", "scan", "scheduler assembly"),
            ("slots", "pool", ""),
            ("shift", "fifo", ""),
        ]:
            if flag in opts:
                m.remove(old)
                m.update(new.split())
    if r in ("monitor", "actuator") and "fixed" in opts:
        m.discard("events")
    if r == "lifecycle" and "bounded-sparse" in opts:
        m.add("bounded")
    if r in ("sampler", "edge") and "external" in opts:
        m.discard("modules")
    return m


def run(a):
    w = P("target/final22-" + a).resolve()
    src = w / "source"
    sites = json.loads((root / "markers" / a / "sites.json").read_bytes())["sites"]
    files = sorted(
        {
            s.split(":")[0]
            for s in sites.values()
            if s.startswith(("src/", "components/"))
        }
    )
    groups = defaultdict(list)
    for p in sorted((root / a).glob("*.json")):
        rec = json.loads(p.read_bytes())
        if rec.get("no_heap"):
            excluded = tuple(
                f
                for f in files
                if unit(f) not in selected(a, rec["role"], rec["features"])
            )
            groups[excluded].append((p.stem, rec))
    exe = P("tools/n22/probe/target/debug/n22-probe.exe").resolve()
    offsets = defaultdict(list)
    for line in sp.check_output([exe, *files], cwd=src, text=True).splitlines():
        if line.startswith("@"):
            path = line[1:]
            continue
        row, col, kind, _ = line.split()
        if kind == "body":
            offsets[path].append((int(row) - 1, int(col)))
    clean = {p: P(p).read_bytes() for p in files}
    recipes = {
        l.split("|")[0]: l.split("|")[2]
        for l in P("tools/n4/recipes.txt").read_text().splitlines()
    }
    config = src / "systems/lifecycle/src/system.rs"
    saved = config.read_bytes()
    target = ext.targets[a]
    assert src.is_dir() and all((src / p).read_bytes() == b for p, b in clean.items())
    results = {}
    log = root / ("exclusion-" + a + ".json")
    if "--resume" in sys.argv:
        results = json.loads(log.read_bytes())
    for excluded, items in groups.items():
        if all(k in results for k, _ in items):
            continue
        try:
            for p in excluded:
                lines = clean[p].decode().splitlines(keepends=True)
                for i, j in sorted(offsets[p], reverse=True):
                    assert lines[i][j] == "{"
                    lines[i] = (
                        lines[i][: j + 1]
                        + " core::hint::black_box(733000733u32); "
                        + lines[i][j + 1 :]
                    )
                (src / p).write_bytes("".join(lines).encode())
            for k, rec in items:
                if k in results:
                    continue
                r = rec["role"]
                if r == "lifecycle":
                    config.write_text(recipes[rec["case"]] + "\n", newline="\n")
                flags = rec["features"]
                opts = ["--features", ",".join(flags)] if flags else []
                ext.cargo(
                    src / "examples/n15" / r,
                    "build",
                    "--release",
                    "--frozen",
                    "--target",
                    target,
                    *opts,
                    extra={"CARGO_TARGET_DIR": str(w / "cache")}
                )
                after = digest(w / "cache" / target / "release/node")
                before = digest(w / (k + ".elf"))
                diff = [s for s in before if before[s] != after.get(s)]
                print(a, k, diff, flush=True)
                assert before == after, k
                results[k] = dict(excluded=excluded, loaded=after)
                log.write_text(
                    json.dumps(results, indent=1, sort_keys=True) + "\n", newline="\n"
                )
        finally:
            config.write_bytes(saved)
            for p in excluded:
                (src / p).write_bytes(clean[p])
    assert len(results) == 111


if __name__ == "__main__":
    run(sys.argv[1])
