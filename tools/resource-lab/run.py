"""Run from repo root with python -B. Use a fresh output directory per run."""

from pathlib import Path as P
import sys, os, subprocess as sp, json, itertools
from oracle import commands, reference

sys.path.insert(0, "tools/n12")
import observe as obs

assert __debug__
lab = P("tools/resource-lab")
out = P(sys.argv[1])
out.mkdir(parents=True, exist_ok=False)
obs.out = out
tmp = P("target/reslab")
tmp.mkdir(exist_ok=True, parents=True)
env = dict(os.environ, CARGO_TARGET_DIR=str(tmp.resolve()), CARGO_INCREMENTAL="0")


def run(arch, mode, group):
    features = group + ("," + mode if mode != "full" else "")
    target = obs.targets[arch]
    key = group + "-" + mode
    dest = P("target/n12-" + arch + "-reslab-" + key)
    assert not dest.exists(), dest
    sp.run(
        [
            "cargo",
            "build",
            "--quiet",
            "--frozen",
            "--release",
            "--target",
            target,
            "--features",
            features,
        ],
        cwd=lab,
        env=env,
        check=True,
    )
    src = tmp / target / "release/resource-lab"
    data = (
        commands
        if mode != "small"
        else bytes.fromhex("00 08 01 11 18 18 02 10 21 51 91 ff")
    )
    history = [["", "73"]] + [
        [bytes([b]).hex(), bytes([r]).hex()]
        for b, r in zip(data, reference(data, mode == "small"))
    ]
    obs.history = lambda *_: history
    result = obs.run(arch, "reslab-" + key, src, False, False)
    assert result["history"] == history
    (out / (arch + "-" + key + ".json")).write_text(
        json.dumps(result, indent=1) + "\n", newline="\n"
    )
    print(arch, key, result["sizes"], result.get("active", {}).get("user"), flush=True)


if __name__ == "__main__":
    for arch, mode, group in itertools.product(
        ["arm", "ia32"], ["full", "swap", "small"], "abcd"
    ):
        run(arch, mode, group)
