"""Read an isolated R44 replay. Never write to the baseline in the live worktree."""

from index import B, O, rows, table, sha, Path, re
import hashlib, json, sys, shutil, subprocess as sp


def load(p):
    return json.loads(p.read_bytes())


def put(p, v):
    p.write_text(json.dumps(v, indent=2) + "\n", newline="\n")


def copy(p):
    shutil.copyfile(p, O / p.name)


def paired(W):
    for r in rows(B / "scope.csv"):
        if r["version"] == "r44":
            assert r in rows(W / "scope.csv")
    assert rows(B / "inventory.csv") == rows(W / "inventory.csv")
    tcb = []
    for a, b in zip(rows(B / "scope.csv"), rows(W / "scope.csv"), strict=True):
        if a["version"] == "r44":
            tcb.append(
                [
                    a["scope"],
                    a["files"],
                    a["code"],
                    b["code"],
                    int(b["code"]) - int(a["code"]),
                    b["blocks"],
                    b["block_lines"],
                ]
            )
    table(O / "tcb.csv", "scope files r44 r45 delta unsafe_blocks block_lines", tcb)
    costs = []
    keys = []
    for (
        suite
    ) in "images active cost matrix model applications samples selector-cost pio external probe-arm probe-policies probe-uniform".split():
        control = suite in ("matrix", "model", "applications")
        measured = (
            rows(Path("target") / ("prefix45-" + suite + ".csv")) if control else None
        )
        a, b = [rows(d / (suite + ".csv")) for d in (B, W)]
        if control:
            assert len(measured) == len(a)
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            metrics = [k[6:] for k in x if k.startswith("delta_")]
            prefix = "r44_" if metrics else ""
            if not metrics:
                metrics = [
                    k
                    for k in (
                        "initialized",
                        "writable",
                        "slots",
                        "static_or_loaded",
                        "msp",
                        "task",
                    )
                    if k in x
                ]
            ids = [
                k
                for k in x
                if not k.startswith(("delta_", "r44_", "r43_"))
                and k not in metrics + ["elf", "sha256"]
            ]
            assert all(x[k] == y[k] for k in ids)
            key = "/".join(x[k] for k in ids)
            hashes = [r.get(prefix + "sha256", r.get("elf", "")) for r in (x, y)]
            if control:
                c = measured[i]
                assert (c["case"], c["arch"], c["baseline"]) == (
                    x.get("case", x.get("role")),
                    x["arch"],
                    hashes[0],
                )
            keys.append([suite, key, *hashes, c["rebuilt"] if control else ""])
            for j, m in enumerate(metrics):
                v, z = x[prefix + m], y[prefix + m]
                assert bool(v) == bool(z)
                if not v:
                    continue
                h = c[("file", "ram")[j]] if control and j < 2 else ""
                costs.append(
                    [
                        suite,
                        key,
                        m,
                        v,
                        z,
                        int(z) - int(v),
                        h,
                        int(h) - int(v) if h else "",
                    ]
                )
    table(
        O / "cost.csv",
        "suite key metric r44 isolated delta canonical canonical_delta",
        costs,
    )
    table(O / "images.csv", "suite key r44 isolated canonical", keys)


def thermal(T):
    attempts = []
    for name in ("applications", "thermal2", "thermal3", "burst", "trace"):
        data = (T / (name + ".log")).read_text(encoding="utf8", errors="replace")
        count = len(re.findall(r"^\d+ 5$", data, re.M))
        status = "timeout" if "TimeoutError" in data else "pass"
        assert status == "timeout" or count == 20
        attempts.append([name, count, status])
    table(O / "burst.csv", "attempt completed_boots result", attempts)
    last = data.split("warning:")[-1].split("Traceback")[0]
    assert "pl011_read_fifo" in last
    (O / "fifo.txt").write_text(last, newline="\n")
    for mode in ("idle", "paced"):
        report = load(T / (mode + ".json"))
        assert report["counts"] == [5] * 20
        assert (
            report["sha256"]
            == hashlib.sha256(
                (T / "r44/target/thermal44-arm/monitor.elf").read_bytes()
            ).hexdigest()
        )
        wire = "".join(x for x, _ in report["frames"])
        sent = "".join(re.findall("char 0x(..)", last))
        assert wire.startswith(sent) and len(sent) > 0
        assert last.count("pl011_read_fifo") <= len(sent) // 2
        copy(T / (mode + ".json"))


def capture(root):
    assert root != Path.cwd()
    T = root / "target"
    W = root / B
    Z = T / "r44"
    R = Z / "results/paper/r35/regression"
    assert (
        sp.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        == "a5240ab563e0588f8b96c1c0efcb0948c80279d5"
    )
    for r in rows(B / "inputs.csv"):
        assert sha(Z / r["path"]) == sha(Path(r["path"])) == r["lf_sha256"]
    assert load(Z / "target/pins36.json") == load(B / "pins.json")
    commands = []
    for f in sorted(R.glob("*-run.csv")):
        for i, r in enumerate(rows(f)):
            commands.append([f.name[:-8], str(i + 1), r["command"], r["exit"]])
    assert commands == [list(r.values()) for r in rows(B / "commands.csv")]
    table(O / "commands.csv", "group step command exit", commands)
    for name in ("samples", "frames", "grants", "client-tests"):
        code = T / (name + ".exit")
        if code.exists():
            assert code.read_text().strip() == "0"
    canonical = (T / "canonical.log").read_text(encoding="utf8", errors="replace")
    for name in "loaded clients policy prologue guards selector_cost pio".split():
        assert name + " PASS" in canonical
    for (
        name
    ) in "certificates.json selection.json samples.csv loaded.json grant-rejections.json context-rejections.json prologue.json scenario.json".split():
        assert sha(B / name) == sha(W / name), name
        assert (W / name).stat().st_mtime > (T / "prep.log").stat().st_ctime
    for (
        name
    ) in "frames.json applications.csv applications.json interrupts.json downstream.json".split():
        assert (W / name).stat().st_mtime > (T / "prep.log").stat().st_ctime
        copy(W / name)
    thermal(T)
    sp.run(
        [
            sys.executable,
            "-B",
            "-c",
            "import sys;sys.path.insert(0,'tools/r44');import collect,verify44; collect.inventory();collect.costs();verify44.verify_certificates()",
        ],
        cwd=root,
        check=True,
    )
    sp.run(
        [
            sys.executable,
            "-B",
            "-c",
            "import sys;sys.path.insert(0,'tools/r44');import collect;collect.suites()",
        ],
        cwd=root,
        check=True,
    )
    tests = []
    for d in sorted((B / "miri").glob("*.txt")):

        def names(p):
            return sorted(re.findall(r"^test (\S+) \.\.\. ", p.read_text(), re.M))

        assert names(d) == names(W / "miri" / d.name)
        tests.extend([d.stem, name] for name in names(d))
    assert len(tests) == 86
    table(O / "miri.csv", "suite test", tests)
    paired(W)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    capture(Path(sys.argv[1]).resolve())
