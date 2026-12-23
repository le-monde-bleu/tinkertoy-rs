"""R24 full capture (--all), index after grouped capture (--record), or read-only replay."""

import csv, io, json, subprocess as sp, sys
from pathlib import Path
import run23
from compare23 import measure, sha, read
from downstream23 import stack, message, reference, ROLES

ROOT = Path("results/paper/r24")
PREV = ROOT.parent / "r23"
REG = ROOT / "regression"
RECORD = len(sys.argv) > 1


def archive(path, text):
    if RECORD:
        path.write_text(text, newline="\n")
    assert path.read_text() == text, path


def compare():
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    fields = ["file", "static_or_loaded", "msp", "task"]
    w.writerow(
        ["suite", "case", "arch"]
        + [f"{x}_{k}" for x in fields for k in ("before", "after", "delta")]
    )

    def pair(suite, name, arch, old, new):
        values = []
        for x, y in zip(old, new, strict=True):
            assert (x == "") == (y == "")
            values.extend([x, y, y - x if x != "" else ""])
        w.writerow([suite, name, arch, *values])

    for suite, table in [("platforms", "matrix.csv"), ("model", "summary.csv")]:
        for r in read(REG / suite / table):
            arch, name = r["arch"], r["case"]
            suffix = (
                Path("model", name, arch, "lifecycle.elf")
                if suite == "model"
                else Path("platforms", arch, name, "monitor.elf")
            )
            a, b = [p / "regression" / suffix for p in (PREV, ROOT)]
            assert sha(b) == r["sha256"]
            assert (
                a.with_name("system.toml").read_text()
                == b.with_name("system.toml").read_text()
            )
            if suite == "model":
                assert (
                    a.with_name("trace.json").read_text()
                    == b.with_name("trace.json").read_text()
                )
            else:
                x, y = [
                    json.loads(i.with_name("frames.json").read_bytes()) for i in [a, b]
                ]
                offset = int(
                    not (
                        name.startswith("gateway")
                        or (arch == "ia32" and name.startswith("pipeline"))
                    )
                )
                assert x[offset:] == y[offset:]
            pair(suite, name, arch, measure(a, arch), measure(b, arch))
    for arch in ("arm", "ia32"):
        for name in ROLES:
            a, b = [
                p / "downstream" / arch / name / "monitor.elf" for p in (PREV, ROOT)
            ]
            rx = message(15 if name == "thermal" else 0, stack(b, arch))
            assert json.loads(b.with_name("frames.json").read_bytes()) == [
                ["", rx.hex()]
            ] + reference(name, arch)
            pair("downstream", name, arch, measure(a, arch), measure(b, arch))
        for clients in (1, 2):
            a, b = [
                ROOT / "edge" / arch / f"{clients}-{mode}" / "monitor.elf"
                for mode in ("cooperative", "preempt")
            ]
            pair(
                "coop-to-preempt",
                str(clients),
                arch,
                measure(a, arch),
                measure(b, arch),
            )
        for mode in ("cooperative", "preempt"):
            a, b = [
                ROOT / "edge" / arch / f"{n}-{mode}" / "monitor.elf" for n in (1, 2)
            ]
            pair("one-to-two", mode, arch, measure(a, arch), measure(b, arch))
    assert len(out.getvalue().splitlines()) == 63
    archive(ROOT / "comparison.csv", out.getvalue())


def main():
    if not __debug__ or sys.argv[1:] not in ([], ["--record"], ["--all"]):
        sys.exit("python tools/paper/run24.py [--all | --record]")

    def py(tool, *args):
        sp.run([sys.executable, "tools/" + tool + ".py", *args], check=True)

    if "--all" in sys.argv:
        for opts in [("--uart",), ("--uart", "--resume-idle"), ("--eval",)]:
            py("cpp", *opts)
        py("route_a/regress15", "--r24")
        for mode in ["--all-features", "--no-default-features"]:
            sp.run(["cargo", "test", "--offline", "--locked", mode], check=True)
        py("paper/clients24")
        py("paper/edge24")
        py("paper/layout24")
    files = list(REG.glob("*-run.csv"))
    codes = [r["exit"] for f in files for r in read(f)]
    assert len(files) == 18 and codes == ["0"] * 59
    assert "3 passed" in (ROOT / "sessions.txt").read_text()
    assert json.loads((ROOT / "downstream/isolation.json").read_bytes()) == json.loads(
        (PREV / "downstream/isolation.json").read_bytes()
    )
    py("paper/edge24", "--check")
    py("paper/layout24", "--check")
    compare()
    run23.ROOT = ROOT
    run23.DIGEST = ROOT / "sha256.json"
    data = run23.manifest()
    archive(run23.DIGEST, json.dumps(data, sort_keys=True, indent=2) + "\n")
    print("R24 PASS", len(data), "files, 59 commands, 62 comparisons")


if __name__ == "__main__":
    main()
