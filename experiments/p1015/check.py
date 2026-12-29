"""Clean P10.13 + only edited production files. Run from repository root."""

import sys

sys.path[:0] = ["experiments/p1012", "experiments/phase1"]
import check as bench
import run
from check import P, read, sp, shutil, tempfile, env

run.pin = "5a6c8c7e7ce31b2c6b75919f4ffa6acd8ee90f7d"
base = read(P("experiments/p1013/results/unified.json"))
dest = P(sys.argv[1])
dest.mkdir(exist_ok=True, parents=True)
if not __debug__:
    raise SystemExit("assertions required")


def stage(w):
    run.prepare(w)
    for d in ["modules/src", "systems/irrigation/src", "composition/src"]:
        shutil.copytree(d, w / d, dirs_exist_ok=True)
    shutil.copy("modules/tests/dispatcher.rs", w / "modules/tests/dispatcher.rs")
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            run.pin,
            "--",
            "foundation",
            "apps",
            "Cargo.toml",
            "Cargo.lock",
        ],
        check=True,
    )
    with (dest / "host.txt").open("w") as f:
        sp.run(
            ["cargo", "test", "--workspace", "--tests", "--frozen"],
            cwd=w,
            env=env,
            stdout=f,
            check=True,
        )


def exercise(w):
    bench.baseline = stage
    bench.run(w, dest, "recipe")
    data = read(dest / "recipe.json")
    for v in data["images"]:
        x = next(
            x
            for x in base["images"]
            if (v["target"], v["role"]) == (x["target"], x["role"])
        )
        assert all(
            v[k] == x[k]
            for k in ["tx", "fragments", "normalized", "rx", "bss", "stack", "code"]
        )
        print(
            v["role"],
            v["target"],
            v["code"] - x["code"],
            v["sha256"] == x["sha256"],
            flush=True,
        )
    print(data["core"], data["wiring"])


with tempfile.TemporaryDirectory(dir=P.home(), prefix="act-") as tmp:
    exercise(P(tmp) / "clean")
