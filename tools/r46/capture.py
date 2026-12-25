"""Collect clean runs into a separate archive. Execute in the review checkout."""

from pathlib import Path
import sys, subprocess as sp, shutil, csv, hashlib, re
from metrics import B, O, read, sha, load, dump, write, scope, displacements, batches
from locations import collect
from legacy import REV


def cells(w):
    current = w / B / "r44"
    downstream = load(current / "downstream.json")
    approvals = load(w / "sdk/kit-review.json")
    assert len(approvals) == 12 and len(downstream["denied"]) == 12
    assert all(sha(w / f) == h for f, h in downstream["sdk"].items())
    configs = {k: [target, flags] for k, target, flags in downstream["cargo_checks"]}
    lines = {r["package"]: r for r in read(current / "lines.csv")}
    report = {}
    sources = {}
    for p in lines:
        pkg = w / "downstream" / p
        sources[p] = {
            n: (pkg / n).read_text(encoding="utf8")
            for n in ("Cargo.toml", "system.toml", "src/lib.rs")
        }
        assert "#![forbid(unsafe_code)]" in sources[p]["src/lib.rs"]
        assert sum(
            bool(l.strip()) and not l.lstrip().startswith("//")
            for l in sources[p]["src/lib.rs"].splitlines()
        ) == int(lines[p]["rust"])
    expected = {r["arch"] + "-" + r["case"]: r for r in read(B / "r44/samples.csv")}
    for r in read(current / "samples.csv"):
        name, arch = r["case"], r["arch"]
        key = arch + "-" + name
        assert r == expected[key]
        client = name if name in lines else "custom"
        image = downstream["images"][key]
        c = image["certificate"]
        target, flags = configs[key]
        feat = [v for v in flags if not v.startswith("tt-foundation/")]
        cfg = sources[client]["system.toml"].replace(
            "[]", __import__("json").dumps(feat)
        )
        assert c["sha256"] == r["sha256"] and approvals[r["sha256"]]["arch"] == arch
        assert len(c["indirect"]) == 3 and all(
            a["margin"] == a["capacity"] - a["required"] >= 0 for a in c["areas"]
        )
        symbols = image["symbols"]
        assert all(any(tag in s for s in symbols) for tag in ["TT_WINDOW", "tt_check"])
        assert not any(
            tag in s
            for s in symbols
            for tag in ["kmalloc", "__rust_alloc", "tinkertoy_rs"]
        )
        assert " ".join(image["trace"].split()) == r["trace"] and int(
            lines[client]["rust"]
        ) <= int(lines[client]["limit"])
        pkg = "downstream/" + client
        report[key] = dict(
            package=client,
            arch=arch,
            config=cfg,
            lines=lines[client],
            source_sha256=sha(w / pkg / "src/lib.rs"),
            independent_check=f"cargo check --offline --target {target} --features "
            + ",".join(flags),
            build=f"python -B sdk/kit.py {pkg} --platform {arch} -o {pkg}/{key}.elf",
            deadline="240 polls x 50 ms" if arch == "arm" else "25 s guest, 45 s host",
            expected=expected[key]["trace"],
            actual=image["trace"],
            sha256=r["sha256"],
            initialized=int(r["initialized"]),
            writable=int(r["writable"]),
            reserved=int(r["slots"]),
            areas=c["areas"],
            indirect=c["indirect"],
            graph_nodes=len(c["graph"]),
            functionality=True,
            admission=True,
            line_limit=True,
        )
    assert len(report) == 12
    dump("packages.json", sources)
    dump("clients.json", report)
    dump(
        "rejections.json",
        {
            k: load(current / (k + ".json"))
            for k in ("context-rejections", "grant-rejections", "rejections")
        }
        | {"sdk": downstream["denied"]},
    )
    dump("sdk.json", downstream["sdk"])
    for fn in (
        "loaded.json",
        "certificates.json",
        "selection.json",
        "pio.csv",
        "prologue.json",
        "samples.csv",
        "lines.csv",
    ):
        assert sha(current / fn) == sha(B / "r44" / fn), fn


def verify_inputs(w):
    t = w / "target"
    z = t / "r44"
    assert (
        sp.check_output(["git", "rev-parse", "HEAD"], cwd=w, text=True).strip() == REV
    )
    for r in read(B / "r44/inputs.csv") + read(B / "r44/driver.csv"):
        p = r["path"]
        assert sha(w / p) == sha(Path(p)) == r["lf_sha256"], p
        if p.startswith(
            ("src/", "platforms/", "apps/", "components/", "tools/", "sdk/")
        ):
            assert sha(z / p) == sha(w / p), p
    assert load(z / "target/pins36.json") == load(B / "r44/pins.json")
    for item in (
        "verify36",
        "baseline46",
        "metadata46",
        "idle",
        "applications",
        "legacy",
        "samples",
        "client-tests",
        "host45",
        "grants",
        "ir",
        "monitor",
        "gateway",
        "actuator",
    ):
        assert (t / (item + ".exit")).read_text().strip() == "0", item
    assert any(
        p.exists() and p.read_text().strip() == "0"
        for p in (t / "frames.exit", t / "replay-frames.exit")
    )
    for f in ("operations.csv", "summary.csv", "exhaustion.csv"):
        assert sha(z / "target/compare46/old/results/foundation/r37" / f) == sha(
            B / "r37" / f
        )
    for f in (
        "public-host.txt",
        "private-host.txt",
        "public-miri.txt",
        "private-miri.txt",
        "states.csv",
    ):
        assert sha(w / B / "r45" / f) == sha(B / "r45" / f)
    assert "Four charts PASS" in (t / "verify36.log").read_text()
    shutil.copyfile(t / "verify36.log", O / "historical.txt")
    for fn in (
        "frames.json",
        "interrupts.json",
        "applications.json",
        "applications.csv",
    ):
        shutil.copyfile(w / B / "r44" / fn, O / fn)
    idle = load(t / "idle.json")
    assert (
        idle["counts"] == [5] * 20
        and idle["frames"] == load(O / "applications.json")["thermal-arm"]
    )
    assert idle["sha256"] == next(
        x["sha256"]
        for x in read(O / "applications.csv")
        if x["arch"] == "arm" and x["role"] == "thermal"
    )
    dump("thermal.json", idle)
    for f in (
        "samples.csv",
        "certificates.json",
        "frames.json",
        "interrupts.json",
        "applications.json",
        "downstream.json",
    ):
        assert (w / B / "r44" / f).stat().st_mtime > (t / "prep.log").stat().st_ctime
    dump(
        "inputs.json",
        dict(
            revision=REV,
            pins=load(B / "r44/pins.json"),
            inputs=sha(B / "r44/inputs.csv"),
            drivers=sha(B / "r44/driver.csv"),
            r45=sha(B / "r45/manifest.json"),
            miri=(z / "results/paper/r35/miri/version.txt").read_text().strip(),
        ),
    )


def regression(w):
    r = w / "target/r44/results/paper/r35/regression"
    commands = []
    for f in sorted(r.glob("*-run.csv")):
        for i, v in enumerate(read(f), 1):
            commands.append([f.name[:-8], str(i), v["command"], v["exit"]])
    assert commands == [list(x.values()) for x in read(B / "r45/commands.csv")]
    write(O, "commands.csv", "group step command exit", commands)
    sp.run(
        [
            sys.executable,
            "-B",
            "-c",
            "import sys;sys.path.insert(0,'tools/r44');import collect,verify44;collect.inventory();collect.costs();collect.suites();verify44.verify_certificates()",
        ],
        cwd=w,
        check=True,
    )
    latest = w / B / "r44"
    names = []
    for f in sorted((latest / "miri").glob("*.txt")):
        names.extend(
            [
                [f.stem, x]
                for x in sorted(re.findall(r"^test (\S+) \.\.\. ", f.read_text(), re.M))
            ]
        )
    assert names == [list(x.values()) for x in read(B / "r45/miri.csv")]
    for group in ("public", "private"):
        tests = (w / B / f"r45/{group}-miri.txt").read_text().splitlines()
        names.extend([[group, x] for x in tests if not x.startswith("tests::")])
    assert len(names) == 94
    write(O, "miri.csv", "suite test", names)
    assert read(latest / "scope.csv") == read(B / "r44/scope.csv")
    deviations = []
    for f in (
        "model",
        "matrix",
        "images",
        "active",
        "cost",
        "probe-arm",
        "probe-policies",
        "probe-uniform",
        "selector-cost",
    ):
        a, b = [read(folder / (f + ".csv")) for folder in (latest, B / "r44")]
        for x, y in zip(a, b, strict=True):
            for k, v in y.items():
                if x[k] == v or k.endswith("sha256") or k.startswith("delta_"):
                    continue
                assert f in ("model", "matrix") and k in (
                    "r44_file_B",
                    "r44_static_or_loaded_B",
                    "r44_flash_or_filesz",
                    "r44_static_ram_or_memsz",
                ), (f, k, x, y)
                deviations.append(
                    [f, x["case"], x["arch"], k[4:], v, x[k], int(x[k]) - int(v)]
                )
    write(O, "deviations.csv", "suite case arch metric r45 r46 delta", deviations)
    variants = []
    for case in ("gateway", "heap", "buddy_heap", "bitmap_heap", "retain"):
        for mode in ("stable", "identity", "fixed"):
            p = w / f"target/{mode}-{case}.csv"
            assert p.with_suffix(".exit").read_text().strip() == "0"
            variants.extend([mode, *row.values()] for row in read(p))
    write(
        O,
        "stable.csv",
        "mode case arch path file_bytes filesz memsz elf_sha256 load_sha256",
        variants,
    )
    for fn in ["model/summary.csv", "platforms/matrix.csv", "pairs18/cost.csv"]:
        shutil.copyfile(r / fn, O / Path(fn).name)
    assert read(latest / "images.csv") == read(B / "r44/images.csv")
    assert read(latest / "cost.csv") == read(B / "r44/cost.csv")


def main(w):
    if not __debug__ or w == Path.cwd():
        raise RuntimeError("independent checkout required")
    O.mkdir(parents=True, exist_ok=True)
    verify_inputs(w)
    matrix = []
    for role in ("pipeline", "lifecycle"):
        for arch in ("arm", "ia32"):
            matrix.extend(
                load(w / f"target/r44/target/cross46-{role}-{arch}/observations.json")
            )
    assert len(matrix) == 16
    dump("cross.json", matrix)
    cells(w)
    regression(w)
    scope(w)
    displacements(w)
    batches(w)
    collect(w, O)
    from figure import figure

    (O / "arm.svg").write_text(figure(), encoding="utf8", newline="\n")
    print("R46 collection PASS")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
