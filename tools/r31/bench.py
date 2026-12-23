"""Run all providers, with identical executable tests for the three selection rules."""

import io, csv, statistics, time, shutil, subprocess as sp, sys, tempfile, json
from pathlib import Path
from run31 import ROOT, copy
from model31 import ALL, MANUAL, DEPS, inputs, select


def build(work, case, mutation=None):
    dst = copy(work, case)
    lib = dst / "src/lib.rs"
    for name in ("src", "components/pool"):
        shutil.copytree(
            name,
            work / name,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target", "Cargo.lock"),
        )
    for rel, a, b in mutation or []:
        f = work / rel
        assert f.read_text().count(a) == 1
        f.write_text(f.read_text().replace(a, b))
    shutil.copyfile("Cargo.toml", work / "Cargo.toml")
    with (dst / "Cargo.toml").open("a") as file:
        file.write('\ntinkertoy-rs={path="../.."}\niot-pool={path="../pool"}\n')
    src = Path("tools/r31/oracle.rs").read_text()
    if case == "E":
        src = src.replace(
            "type Key = u16;", "type Key = tt_contracts::identity::Ticket;"
        )
        assert "[1, 2]" in src
        src = src.replace(
            "[1, 2]",
            """let mut d=tt_contracts::identity::Requests::<10>::new().unwrap();
        let a=d.begin().unwrap();
        assert!(d.cancel());
        [a,d.begin().unwrap()]""",
        )
    (dst / "src/main.rs").write_text(src)
    sp.run(["cargo", "build", "--offline", "--release"], cwd=dst, check=True)
    return (
        dst
        / "target/release"
        / ("tt-control.exe" if sys.platform == "win32" else "tt-control")
    )


def table(name, fields, lines):
    with (ROOT / name).open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields.split())
        w.writerows(lines)


def experiment(exe, case):
    records = []
    decisions = []
    for key in MANUAL:
        old = inputs(case, "00")
        new = inputs(case, key)
        for i in range(6):
            methods = ["full", "manual", "model"]
            for method in methods[i % 3 :] + methods[: i % 3]:
                start = time.perf_counter_ns()
                units = (
                    ALL
                    if method == "full"
                    else MANUAL[key] if method == "manual" else select(old, new)
                )
                cost = time.perf_counter_ns() - start
                if method == "model":
                    assert units == MANUAL[key]
                decisions.append((key, i, method, units, cost))
    # Every actual input is fully checked once before time collection.
    jobs = [("00", 0, "baseline", ALL, 0)] + decisions
    data = "".join(k + " " + " ".join(u) + "\n" for k, _, _, u, _ in jobs)
    lines = sp.check_output([exe], input=data, text=True).splitlines()
    for (k, i, method, u, cost), line in zip(jobs, lines, strict=True):
        key, count, ns = line.split()
        assert k == key
        records.append([case, k, i, method, "+".join(u), count, ns, cost])
    return records


if __name__ == "__main__":
    assert __debug__
    records = []
    for c in "QTEP":
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            records += experiment(build(Path(tmp), c), c)
        print("PASS", c, len(records), flush=True)
    table(
        "revalidation.csv",
        "case change round method units histories validation_ns selection_ns",
        records,
    )
    (ROOT / "dependencies.json").write_text(
        json.dumps(DEPS, indent=2) + "\n", newline="\n"
    )
    result = []
    for c in "QTEP":
        for k in MANUAL:
            for m in ("full", "manual", "model"):
                group = [
                    r
                    for r in records
                    if r[0] == c and r[1] == k and r[2] > 0 and r[3] == m
                ]
                assert len(group) == 5
                result.append(
                    [
                        c,
                        k,
                        m,
                        group[0][5],
                        statistics.median(int(r[6]) for r in group),
                        statistics.median(r[7] for r in group),
                    ]
                )
    table("cost.csv", "case change method histories median_ns median_select_ns", result)
