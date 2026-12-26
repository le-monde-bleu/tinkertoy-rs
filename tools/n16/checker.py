"""Measure the compiled N14 build script separately from Cargo and linking."""

import json, os, sys, time, subprocess, tomllib, statistics
from receive import out, P, digest

assert __debug__
result = {}
for a, t in [("arm", "thumbv7m-none-eabi"), ("ia32", "i686-unknown-linux-gnu")]:
    root = P(sys.argv[1]).resolve() / "target/n14" / ("kit-" + a)
    level = root / "examples/n14/level"
    flags = tomllib.loads((level / ".cargo/config.toml").read_text())["target"][t][
        "rustflags"
    ]
    exe = sorted(
        (root / "target/build/release/build").glob(
            "tt-protection-*/build-script-open.exe"
        )
    )[0]
    dest = (P("target/n16/checker") / a).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("CARGO_FEATURE_")}
    env.update(
        CARGO_FEATURE_BOUND="1",
        TARGET=t,
        PROFILE="release",
        OPT_LEVEL="s",
        CARGO_ENCODED_RUSTFLAGS=chr(31).join(flags),
        OUT_DIR=str(dest),
    )
    for mode in ("full", "auto"):
        samples = []
        for i in range(11):
            start = time.perf_counter_ns()
            subprocess.run(
                [exe],
                cwd=level / "binding",
                env={**env, "CARGO_FEATURE_" + mode.upper(): "1"},
                stdout=subprocess.DEVNULL,
                check=True,
            )
            samples.append(time.perf_counter_ns() - start)
            decision = (dest / "decision.txt").read_text().strip()
            assert (
                "ready=" + ("omit:reviewed" if mode == "auto" else "keep:explicit")
            ) in decision
        print(a, mode, statistics.median(samples[1:]) / 1e6)
        result[a + "/" + mode] = dict(
            decision=decision, ns=samples, binary=digest(exe.read_bytes())
        )
(out / "checker.json").write_text(json.dumps(result, indent=2) + "\n", newline="\n")
