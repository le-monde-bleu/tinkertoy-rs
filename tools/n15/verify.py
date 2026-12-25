"""Read-only N15 audit. --record writes derived tables and the final file index."""

from pathlib import Path as P
import csv, hashlib, sys, json, re, gzip, io

sys.path[:0] = ["tools/n5", "tools/n12", "tools/n10"]
import run5
import n5.verify as n5
import observe as obs
from pairs import summary

assert __debug__
root = P("results/open-assembly/n15")
record = "--record" in sys.argv


def load(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(p, data):
    if record:
        p.write_bytes(data)
    assert p.read_bytes() == data, p


def save(p, v):
    check(root / p, (json.dumps(v, indent=2, sort_keys=True) + "\n").encode())


def baseline(d):
    r, k, a = d["role"], d["key"], d["arch"]
    if r in ("sampler", "edge"):
        return old[5]["native/" + k]
    if r == "lifecycle":
        return old[4][k]
    if r in ("gateway", "thermal"):
        return old[7][a + "/" + k]
    return old[3][k]


def compare(d, v):
    x = d["frames"]
    r, a = d["role"], d["arch"]
    if r == "edge":
        t = traces[v["trace_id"]]
        c = v["config"]
        actual = [[f["path"], f["tx"], f["rx"]] for f in x]

        # Reconstruct the relocated base from the first origin, then validate
        # all frame words against the original ABI oracle at that base.
        def origin(log):
            return next(
                int.from_bytes(bytes.fromhex(z[8:]), "little")
                for _, _, z in log
                if len(z) == 16 and int(z[6:8], 16) >= 80
            )

        base = v["base"] + origin(actual) - origin(t)
        assert base == d.get("base", base)
        assert n5.semantic(c, t, a, v["base"]) == n5.semantic(c, actual, a, base)
    elif r == "sampler":
        assert x == traces[v["trace_id"]]
    else:
        t = v.get("frames", v.get("trace"))
        if r in ("monitor", "actuator", "thermal") or r == "pipeline" and a == "arm":
            # exercise_role/thermal checked the startup address against the ELF.
            assert x[0][0] == t[0][0] and x[0][1][:8] == t[0][1][:8]
            x, t = x[1:], t[1:]
        assert x == t, (a, r, d["key"])


old = {i: load(P(f"results/native/n{i}/images.json")) for i in (3, 4, 5, 7)}
traces = load(P("results/native/n5/uart.json"))
rows = list(csv.DictReader(P("results/native/n7/coverage.csv").open()))
assert len(rows) == len({(t["arch"], t["role"], t["case"]) for t in rows}) == 238
table = io.StringIO()
writer = csv.writer(table, lineterminator="\n")
writer.writerow(
    [
        "arch",
        "role",
        "case",
        "key",
        "result",
        "default",
        "file",
        "static_or_loaded",
        "msp",
        "task",
        "d_file_N8",
        "d_ram_N8",
        "d_msp_N8",
        "d_task_N8",
    ]
)
defaults = {}
counts = {}
for row in rows:
    a, r, k = row["arch"], row["role"], row["case"]
    d = load(root / a / f"{r}-{k}.json")
    assert all(d[f] == row[f] for f in row)
    if row["result"] != "plan":
        assert (
            "overlapping clients require wire tags" in d["diagnostic"]
            and "frames" not in d
        )
        writer.writerow([a, r, k, row["key"], "reject"] + [""] * 9)
        continue
    v = baseline(d)
    compare(d, v)
    assert d["diagnostic"] is None
    counts[a] = counts.get(a, 0) + 1
    default = not d["features"] and (r != "lifecycle" or k == "default")
    if default:
        c = load(root / a / ("control-" + r + ".json"))
        compare(dict(d, frames=c["frames"]), v)
        defaults[a + "/" + r] = dict(before=c["sizes"], after=d["sizes"], case=k)
    delta = [
        x - y if isinstance(y, int) else ""
        for x, y in zip(d["sizes"], v["sizes"], strict=True)
    ]
    writer.writerow([a, r, k, row["key"], "boot", int(default), *d["sizes"], *delta])
assert counts == {"arm": 111, "ia32": 111} and len(defaults) == 16
check(root / "coverage.csv", table.getvalue().encode())
save("defaults.json", defaults)
print("238 candidates: 222 boots, 16 rejections, 16 equal-path controls")
for a in ("arm", "ia32"):
    base = root / ("external-" + a)
    assert load(base / "package.json") == load(root / "external-arm/package.json")
    neg = load(base / "negative.json")
    assert (
        "Dma" in neg["dma"]
        and "missing peer" in neg["bad-switch"]
        and "conflicting execution" in neg["held,event"]
    )
    for mode in ("direct", "event", "held", "meter", "alarm", "fifo"):
        for flags in (
            [""]
            if mode in ("alarm", "fifo")
            else ["", "queue", "pool", "queue-pool"]
            + (["stats"] if mode == "held" else [])
        ):
            key = (
                flags
                if mode == "direct" and flags
                else "-".join(filter(None, [mode, flags]))
            )
            d = load(base / (key + ".json"))
            assert d["mode"] == mode and d["features"].replace(",", "-") == (
                "" if key == "direct" else key
            )
            if mode == "meter":
                assert d["frames"] == [["", "99"]]
            elif mode in ("alarm", "fifo"):
                rx = [
                    v
                    for _, v in old[7][
                        a + "/" + ("urgent" if mode == "alarm" else "fifo-plain")
                    ]["trace"][1:]
                ]
                assert d["frames"] == [["", "77"]] + [[v[8:10], v] for v in rx]
            else:
                frames = [["", "7303"], ["ff", "ff"]]
                for i, (v, b) in enumerate(
                    zip([29, 28, 30, 29, 31, 29], [161, 160, 160, 161, 160, 161]), 1
                ):
                    frames.append(
                        [
                            bytes([v]).hex(),
                            bytes(
                                [b, i, i + 3] + ([i] if flags == "stats" else [])
                            ).hex(),
                        ]
                    )
                assert d["frames"] == frames, key
                if a == "arm":
                    raw = gzip.decompress((base / (key + ".gz")).read_bytes())
                    assert d["meta"]["sha256"] == d["sha256"]
                    assert obs.ar.replay(d["meta"], raw) == d["active"]
                    assert (
                        obs.sequence(d["meta"], raw)
                        == d["switches"]
                        == [0] + ([] if mode == "event" else [1, 0] * 6)
                    )
            if a == "ia32":
                assert bytes(x["byte"] for x in d["observations"]) == bytes.fromhex(
                    "".join(y for _, y in d["frames"])
                )
print("38 external boots, 6 compile rejections, 13 activity traces")


from audit import audit

audit(root, save, sha, obs, summary)
files = {
    f.relative_to(root).as_posix(): sha(f)
    for f in root.rglob("*")
    if f.is_file() and f != root / "manifest.json"
}
sources = {
    p.as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    for base in ("tools/n15", "examples/n15")
    for p in P(base).rglob("*")
    if p.is_file()
    and "target" not in p.parts
    and "__pycache__" not in p.parts
    and p.suffix in (".py", ".ps1", ".rs", ".toml", ".lock")
}
save("manifest.json", dict(sources=sources, files=files))
