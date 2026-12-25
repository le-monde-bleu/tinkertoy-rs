"""Single local cold/warm observation. Do not compare these to straced Linux times."""

import subprocess as sp, time, os, sys, json
from pathlib import Path as P

base = P("../tinkertoy-rs-n8test")
native = P("../tinkertoy-rs-n8work")
out = P("target/n8/host").resolve()
out.mkdir(parents=True)
times = {}


def bench(key, cwd, args):
    start = time.perf_counter_ns()
    sp.run(args, check=True, cwd=cwd, stdout=sp.DEVNULL)
    times[key] = (time.perf_counter_ns() - start) / 1e6


for a, triple in [("arm", "thumbv7m-none-eabi"), ("ia32", "i686-unknown-linux-gnu")]:
    sdk = "import sys;sys.path.insert(0,'sdk');import compose;from pathlib import Path as P;"
    for phase in ["cold", "warm"]:
        tag = a + "-" + phase
        os.environ.pop("CARGO_TARGET_DIR", None)
        for op, expr in [
            ("plan", f"checked_plan(P('apps/edge'),'{a}',mode='full')"),
            (
                "sdk",
                f"build(P('apps/edge'),P('target/n8-{a}/monitor.elf'),'{a}',mode='full')",
            ),
        ]:
            bench(
                tag + "-" + op,
                base,
                [sys.executable, "-B", "-c", sdk + "compose." + expr],
            )
        bench(
            tag + "-seal",
            native,
            [
                str(
                    (
                        native / "host/contract-check/target/debug/contract-check.exe"
                    ).resolve()
                ),
                "seal",
            ],
        )
        for name in ["edge", "checked-edge"]:
            os.environ["CARGO_TARGET_DIR"] = str(out / a / name)
            bench(
                tag + "-" + name,
                native / "systems" / name,
                ["cargo", "build", "--release", "--frozen", "--target", triple]
                + (["--features", "full"] if name != "edge" else []),
            )
        P("results/native/n8/host-ms.json").write_text(
            json.dumps(times, indent=2) + "\n", newline="\n"
        )
