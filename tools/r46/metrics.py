"""Paired size, trace and conservative source accounting. No historic output writes."""

from pathlib import Path
import csv, json, statistics as st, random, zipfile, struct, hashlib, math
from collections import defaultdict
from locations import write

B = Path("results/foundation")
O = B / "r46"


def read(p):
    return list(csv.DictReader(p.read_text(encoding="utf8").splitlines()))


def load(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def dump(name, data):
    (O / name).write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


def scope(w):
    names = {
        "platforms/arm/board/machine.rs",
        "platforms/ia32/pc.rs",
        "platforms/ia32/machine.rs",
        "platforms/shared/arena.rs",
    }
    support = {
        "src/tasks/task.rs",
        "src/system/runtime.rs",
        "src/storage/heap.rs",
        "src/storage/memory.rs",
        "platforms/shared/buddy.rs",
        "src/system/port.rs",
    }
    extra = {
        "src/tasks/controller.rs",
        "platforms/shared/lifecycle.rs",
        "platforms/arm/lifecycle.rs",
        "platforms/ia32/app_lifecycle.rs",
    }
    records = []
    totals = []
    old = w / "target/r44/target/compare46/old"
    for version, base, file in [
        ("r36", old, B / "r37/inventory.csv"),
        ("r46", w, w / B / "r44/inventory.csv"),
    ]:
        files = read(file)
        for r in files:
            p = r["path"]
            lines = (base / p).read_text(encoding="utf8").splitlines()
            comments = (
                ("//", "/*", "*/", "@", ";") if p.endswith(".s") else ("//", "/*", "*/")
            )
            assert sum(
                bool(l.strip()) and not l.lstrip().startswith(comments) for l in lines
            ) == int(r["code"]), p
            foundation = p.startswith("src/foundation/")
            machine = (
                p in names
                or p.endswith(".s")
                or (foundation and p.endswith(("arm.rs", "runtime.rs", "pc_io.rs")))
            )
            expanded = foundation or machine or p in support
            r["groups"] = {
                "all": True,
                "machine": machine,
                "foundation": foundation,
                "expanded": expanded,
                "expanded_with_stacks": expanded or p in extra,
                "assembly": p.endswith(".s"),
            }
            records.append(
                [
                    version,
                    p,
                    r["code"],
                    " ".join(k for k, v in r["groups"].items() if v),
                ]
            )
        for group in files[0]["groups"]:
            subset = [r for r in files if r["groups"][group]]
            totals.append(
                [
                    version,
                    group,
                    len(subset),
                    *[
                        sum(int(r[k]) for r in subset)
                        for k in ["code", "blocks", "block_lines", "broad_lines"]
                    ],
                ]
            )
    write(
        O,
        "scope.csv",
        "version scope files code blocks block_lines broad_lines",
        totals,
    )
    write(O, "membership.csv", "version path code scopes", records)


def displacements(w):
    z = w / "target/r44"
    d = z / "target/compare46"
    r = z / "results/paper/r35/regression"
    a, stacks = load(d / "before.json")
    out = []
    active = []
    for x, y, h in zip(
        a,
        [v for v in read(r / "images.csv") if v["stage"] == "after"],
        read(B / "r38/images.csv"),
        strict=True,
    ):
        assert x[:2] == [y["arch"], y["role"]] == [h["arch"], h["role"]]
        row = x[:2]
        for l, k in zip(x[2:5], ["file_B", "static_or_loaded_B", "stacks_B"]):
            assert str(l) == h["r37_" + k]
            value = y[k]
            assert (l == "") == (value == "")
            row.extend([l, value, int(value) - l if value else ""])
        out.append([*row, x[-1], y["sha256"]])
    write(
        O,
        "paired.csv",
        "arch role r36_file r46_file delta_file r36_ram_or_load r46_ram_or_load delta_ram_or_load r36_reserved r46_reserved delta_reserved r36_sha256 r46_sha256",
        out,
    )
    for x, y in zip(
        stacks,
        [v for v in read(r / "active.csv") if v["stage"] == "after"],
        strict=True,
    ):
        assert x[0] == y["role"]
        arow = [x[0]]
        for l, k in zip(x[1:], ["active_kernel_B", "sum_user_peaks_B", "joint_B"]):
            arow.extend([l, y[k], int(y[k]) - l])
        active.append(arow)
    write(
        O,
        "active.csv",
        "role r36_kernel r46_kernel delta_kernel r36_users r46_users delta_users r36_joint r46_joint delta_joint",
        active,
    )
    traps = []
    fmt = struct.Struct("<Q6I")
    for v, f in [("r36", d / "before.zip"), ("r46", r / "after.zip")]:
        with zipfile.ZipFile(f) as archive:
            for role, *_ in active:
                meta = json.loads(archive.read(role + "/meta.json"))
                raw = archive.read(role + "/changes.bin")
                assert int.from_bytes(raw[-8:], "little") == meta["instructions"]
                durations = defaultdict(list)
                prev = None
                for seq, *_, exc in fmt.iter_unpack(raw[:-8]):
                    if exc != prev:
                        if prev:
                            durations[prev].append(seq - start)
                        start = seq
                        prev = exc
                for exc, series in durations.items():
                    traps.append(
                        [
                            v,
                            role,
                            exc,
                            len(series),
                            min(series),
                            st.median(series),
                            tail(series),
                            max(series),
                            sum(series),
                        ]
                    )
    write(
        O,
        "exceptions.csv",
        "version role vector complete_intervals min median p95 max total",
        traps,
    )


def tail(a):
    return sorted(a)[math.ceil(len(a) * 0.95) - 1]


def stats(data):
    rng = random.Random(46)
    ci = sorted(st.median(rng.choices(data, k=len(data))) for i in range(10000))
    return [st.median(data), tail(data), ci[249], ci[9749]]


def batches(w):
    summary = []
    samples = []
    base = read(O / "paired.csv")
    for role in ("monitor", "actuator", "gateway"):
        pair = next(x for x in base if x["arch"] == "arm" and x["role"] == role)
        raw = read(w / f"target/r44/target/compare46/{role}.csv")
        assert len(raw) == 62, (role, len(raw))
        cells = {}
        for row in raw:
            b = int(row["batch"])
            v = row["version"]
            assert row["hash"] == pair[v + "_sha256"] and int(row["order"]) == (
                int(v == "r46") ^ (b % 2)
            )
            cells[b, v] = row
            samples.append(list(row.values()))
        for k in ["instructions", "kernel", "users", "joint"]:
            a, c = [[int(cells[b, v][k]) for b in range(1, 31)] for v in ["r36", "r46"]]
            delta = [y - x for x, y in zip(a, c)]
            summary.append(
                [
                    role,
                    k,
                    30,
                    *stats(a),
                    *stats(c),
                    *stats(delta),
                    round(st.median([(y / x - 1) * 100 for x, y in zip(a, c)]), 3),
                ]
            )
    write(O, "batches.csv", " ".join(raw[0]), samples)
    write(
        O,
        "statistics.csv",
        "role metric pairs "
        + " ".join(
            v + "_" + k
            for v in ("r36", "r46", "delta")
            for k in ("median", "p95", "lo", "hi")
        )
        + " paired_median_pct",
        summary,
    )


if __name__ == "__main__":
    import sys

    w = Path(sys.argv[1])
    scope(w)
    displacements(w)
    if "--all" in sys.argv:
        batches(w)
