"""Rebuild both SDKs in the same directory, using identical manifest bytes."""

import csv, io, shutil, subprocess as sp, sys, tempfile, zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from compare23 import ROOT, RUN, read, measure, sha

PIN = "ef645dff974a261ffebd4b4f73d7a93f4afbb088"
FILES = [
    "Cargo.toml",
    "Cargo.lock",
    "board.ld",
    "src",
    "sdk",
    "platforms",
    "components",
    "apps",
]
OUT = ROOT / "paired-ia32"


def cases():
    for r in read(RUN / "platforms/matrix.csv"):
        if r["arch"] == "ia32":
            yield r["case"], RUN / "platforms/ia32" / r["case"]
    for r in read(RUN / "model/summary.csv"):
        if r["arch"] == "ia32":
            yield "model-" + r["case"], RUN / "model" / r["case"] / "ia32"


def build(pair):
    case, folder = pair
    role = "lifecycle" if case.startswith("model-") else case.split("-")[0]
    with tempfile.TemporaryDirectory(dir="target") as d:
        base = Path(d).resolve()
        work = base / "source"
        for v in ["r21", "r23"]:
            if v == "r21":
                with zipfile.ZipFile(io.BytesIO(archive)) as z:
                    z.extractall(work)
            else:
                work.mkdir()
                for f in FILES:
                    if Path(f).is_dir():
                        shutil.copytree(
                            f,
                            work / f,
                            ignore=shutil.ignore_patterns("__pycache__", "target"),
                        )
                    else:
                        shutil.copyfile(f, work / f)
            app = work / "apps" / role
            shutil.copyfile(folder / "system.toml", app / "system.toml")
            dest = OUT / case / (v + ".elf")
            sp.run(
                [
                    sys.executable,
                    work / "sdk/compose.py",
                    "build",
                    app,
                    "--platform",
                    "ia32",
                    "-o",
                    dest,
                ],
                check=True,
            )
            shutil.rmtree(work)
    print("built", case, flush=True)


def main():
    global archive
    if "--check" not in sys.argv:
        archive = sp.check_output(["git", "archive", "--format=zip", PIN, *FILES])
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(build, cases()))
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(
        "case before_file after_file delta_file before_mem after_mem delta_mem r21_sha256 r23_sha256".split()
    )
    assert len(list(cases())) == 25
    for k, _ in cases():
        a, b = [OUT / k / (v + ".elf") for v in ("r21", "r23")]
        x, y = measure(a, "ia32"), measure(b, "ia32")
        w.writerow(
            [k, x[0], y[0], y[0] - x[0], x[1], y[1], y[1] - x[1], sha(a), sha(b)]
        )
    path = OUT / "delta.csv"
    if "--check" not in sys.argv:
        path.write_text(s.getvalue(), newline="\n")
    assert path.read_text() == s.getvalue()
    print("R23 paired IA-32 PASS")


if __name__ == "__main__":
    main()
