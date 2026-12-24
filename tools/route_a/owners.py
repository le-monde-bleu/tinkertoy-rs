"""R13 paired owner probes, diagnostic checks and host regression from repo root."""

import csv, json, re, subprocess as sp, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import stage as archive_stage
import os
from run import FLAGS, TOOLS, sections

OUT = Path("results/2026-12-21-owners")
TRANSFERS = "--r14" in sys.argv or "--r15" in sys.argv
if "--r14" in sys.argv:
    OUT = Path("results/2026-12-22-lifecycle")
if "--r15" in sys.argv:
    OUT = Path("results/2026-12-22-modules")
if os.getenv("ROUTE_R16"):
    OUT = archive_stage.OUT
TMP = Path("target/owner-probes")


def save(name, header, rows):
    with (OUT / name).open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header.split(","))
        writer.writerows(rows)


def probe():
    src = TOOLS / "owner_probe.rs"
    rows = []
    for name, flags in [("host", ["rustc", "--edition=2021", "-O"]), ("arm", FLAGS)]:
        lib = TMP / f"lib{name}.rlib"
        sp.run(
            flags
            + [
                "--crate-name=tinkertoy_rs",
                "--crate-type=rlib",
                "src/lib.rs",
                "-o",
                lib,
            ],
            check=True,
        )
        cmd = flags + [src, "--extern", f"tinkertoy_rs={lib}"]
        if name == "host":
            exe = TMP / "pairs.exe"
            sp.run(cmd + ["-o", exe], check=True)
            lines = sp.check_output([exe], text=True).splitlines()
            assert len(lines) == 2
            save(
                "pairs.csv",
                "schedule,words,steps,divergent",
                [s.split(",") for s in lines],
            )
            diagnostics(lib)
        else:
            for policy in ("fifo", "priority"):
                for mode in ("central", "domain"):
                    dest = TMP / f"{policy}-{mode}.elf"
                    sp.run(
                        cmd
                        + [
                            "--cfg",
                            mode,
                            "--cfg",
                            policy,
                            "-Clto",
                            "-Clink-arg=--entry=probe",
                            "-o",
                            dest,
                        ],
                        check=True,
                    )
                    rows.append([policy, mode, *sections(dest)])
    save("probe.csv", "schedule,implementation,flash_B,static_B,object_B", rows)
    print("paired manager PASS", rows, flush=True)


def diagnostics(lib):
    rows = []
    for module in ["identity", "runtime", "request"] + (
        ["transfer"] if TRANSFERS else []
    ):
        # The independent foundation also has a runtime. Probe the legacy API.
        paths = [p for p in Path("src").glob(f"*/{module}.rs") if p.parent.name != "foundation"]
        (source,) = paths
        text = source.read_text(encoding="utf8")
        for code, block in re.findall(
            r"```compile_fail,(E\d+)\n(.*?)\s*/// ```", text, re.S
        ):
            body = "\n".join(line.split("///", 1)[1] for line in block.splitlines())
            path = TMP / f"bad{len(rows)}.rs"
            path.write_text("fn main(){\n" + body + "\n}", encoding="utf8")
            p = sp.run(
                [
                    "rustc",
                    "--edition=2021",
                    "--emit=metadata",
                    "--error-format=json",
                    path,
                    "--extern",
                    f"tinkertoy_rs={lib}",
                    "--out-dir",
                    TMP,
                ],
                capture_output=True,
            )
            ids = [
                item["code"]["code"]
                for item in map(json.loads, p.stderr.splitlines())
                if item.get("code") and item["level"] == "error"
            ]
            assert p.returncode and ids == [code], (module, code, ids, p.stderr)
            span = next(
                span
                for item in map(json.loads, p.stderr.splitlines())
                if item.get("code") and item["level"] == "error"
                for span in item["spans"]
                if span["is_primary"]
            )
            rows.append(
                [
                    module,
                    path.read_text(encoding="utf8")
                    .splitlines()[span["line_start"] - 1]
                    .strip(),
                    code,
                    ids[0],
                ]
            )
    assert len(rows) == (7 if TRANSFERS else 5)
    save("negative.csv", "module,statement,expected,observed", rows)


def host():
    rows = []

    def run_test(pair):
        name, exe = pair
        output = sp.check_output([exe], text=True)
        return stats(name, output)

    def stats(name, output):
        result = re.search(
            r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;", output
        )
        assert result, output
        return [label, name, int(result[1])]

    for label, opts in [
        ("default", []),
        ("fmt-http", ["--features", "fmt-http"]),
        ("all", ["--all-features"]),
    ]:
        cmd = ["cargo", "test", "--offline", *opts]
        output = sp.check_output(
            cmd + ["--lib", "--tests", "--no-run", "--message-format=json"]
        )
        binaries = {}
        for rec in map(json.loads, output.splitlines()):
            if rec.get("executable") and rec["profile"]["test"]:
                binaries[rec["target"]["name"]] = rec["executable"]
        assert set(binaries) == {f.stem for f in Path("tests").glob("*.rs")} | {
            "tinkertoy_rs"
        }
        with ThreadPoolExecutor(5) as pool:
            rows.extend(pool.map(run_test, sorted(binaries.items())))
        rows.append(stats("doc", sp.check_output(cmd + ["--doc"], text=True)))
        print(label, sum(r[2] for r in rows if r[0] == label), "PASS", flush=True)
    save("host.csv", "configuration,suite,passed", rows)


def compare():
    """Compare behavior without assuming cross-version binary identity."""
    prior = OUT.parent / (
        "2026-12-22-lifecycle"
        if "--r15" in sys.argv
        else "2026-12-21-owners" if TRANSFERS else "2026-12-21-machine"
    )

    if os.getenv("ROUTE_R16"):
        prior = archive_stage.PRIOR

    def rows(base, name):
        with (base / name).open(encoding="utf8") as fp:
            return list(csv.DictReader(fp))

    for filename in ["images.csv", "active.csv"]:

        def metrics(base, stage):
            return [
                {k: v for k, v in row.items() if k not in ("stage", "sha256")}
                for row in rows(base, filename)
                if row["stage"] == stage
            ]

        assert metrics(prior, "after") == metrics(OUT, "before"), filename

    delta = []
    for filename, flash, ram, obj, count in [
        ("identity/arm.csv", "flash_sections_B", "static_ram_B", "object_B", 20),
        (
            "routing/uniform.csv",
            "uniform_flash_B",
            "uniform_static_B",
            "uniform_object_B",
            4,
        ),
        ("routing/policies.csv", "flash_B", "static_B", "object_B", 22),
    ]:
        left, right = rows(prior, filename), rows(OUT, filename)
        assert len(left) == len(right) == count
        for a, b in zip(left, right, strict=True):
            for field in a:
                if field == ram and a[flash] and (
                    filename == "identity/arm.csv"
                    or a["wire"].split(">")[0] in ("timer", "adc", "raw")
                ):
                    assert int(b[field]) == int(a[field]) + 4  # stacks::DOMAINS
                elif field == "static_B" and os.getenv("ROUTE_R33") and archive_stage.irq_event_ram(a):
                    assert int(b[field]) == int(a[field]) + archive_stage.irq_event_ram(a)
                elif field == "static_B" and not os.getenv("ROUTE_R33") and archive_stage.expected_event_ram(a):
                    assert int(b[field]) == int(a[field]) + archive_stage.expected_event_ram(a)
                elif field not in (flash, obj, "sha256"):
                    assert a[field] == b[field], (filename, field, a, b)
            if not a[flash]:
                assert a == b and a["comparison"] == "rejected"
                continue
            assert int(b[flash]) > 0 and int(b[ram]) >= 0
            assert bool(a[obj]) == bool(b[obj])
            label = b.get("wire") or "/".join(b[f] for f in ("rule", "queue", "source"))
            delta.append(
                [
                    filename,
                    label,
                    a[flash],
                    b[flash],
                    int(b[flash]) - int(a[flash]),
                    b[ram],
                    a[obj],
                    b[obj],
                    int(b[obj]) - int(a[obj]) if b[obj] else "",
                ]
            )
    save(
        "component-delta.csv",
        "probe,configuration,before_flash_B,after_flash_B,delta_flash_B,static_B,before_object_B,after_object_B,delta_object_B",
        delta,
    )
    assert len(rows(OUT, "negative.csv")) == (7 if TRANSFERS else 5)
    assert all(r["expected"] == r["observed"] for r in rows(OUT, "negative.csv"))
    assert len(rows(OUT, "pairs.csv")) == 2
    assert all(int(r["divergent"]) == 0 for r in rows(OUT, "pairs.csv"))
    assert len(rows(OUT, "probe.csv")) == 4
    print("baseline and component comparison PASS", len(delta))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    OUT.mkdir(exist_ok=True, parents=True)
    TMP.mkdir(exist_ok=True, parents=True)
    {"host": host, "probe": probe, "compare": compare}[sys.argv[1]]()
