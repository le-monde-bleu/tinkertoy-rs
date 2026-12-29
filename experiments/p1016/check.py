"""Clean P10.15 + only edited production files. Run from repository root."""

import sys

sys.path[:0] = ["experiments/p1012", "experiments/phase1"]
import check as bench
import run
from check import P, read, sp, shutil, tempfile, env

run.pin = "23af5d1700d8c06254e45e6592e3ad62cd34ea30"
base = read(P("experiments/p1015/results/recipe.json"))
dest = P(sys.argv[1])
dest.mkdir(exist_ok=True, parents=True)
if not __debug__:
    raise SystemExit("assertions required")


def stage(w, tests=True):
    run.prepare(w)
    for d in ["modules/src", "systems/irrigation/src", "composition/src"]:
        shutil.copytree(d, w / d, dirs_exist_ok=True)
    for path in [
        "Cargo.lock",
        "composition/Cargo.toml",
        "systems/irrigation/Cargo.toml",
        "experiments/machine.mjs",
        "composition/tests/machine.rs",
        "modules/tests/frames.rs",
    ]:
        shutil.copyfile(path, w / path)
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
        ],
        check=True,
    )
    if not tests:
        return
    with (dest / "host.txt").open("w") as f:
        sp.run(
            [
                "cargo",
                "test",
                "--workspace",
                "--features",
                "tt-composition/machine",
                "--tests",
                "--frozen",
            ],
            cwd=w,
            env=env,
            stdout=f,
            check=True,
        )


def exercise(w):
    bench.old = base["images"]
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
            v[k] == x[k] for k in ["tx", "fragments", "normalized", "bss", "stack"]
        )
        print(
            v["role"],
            v["target"],
            v["code"] - x["code"],
            v["sha256"] == x["sha256"],
            flush=True,
        )
    print(data["core"], data["wiring"])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=P.home(), prefix="act-") as tmp:
        w = P(tmp) / "clean"
        if "--probe" in sys.argv:
            from recipe_probes import probe

            stage(w, False)
            probe(w, dest, base)
        else:
            exercise(w)
            p = dest / "host.txt"
            p.write_text(p.read_text().rstrip() + "\n", newline="\n")
