"""Stage the P22 release sources and existing comparison adapters in a fresh directory."""

import sys, subprocess as sp, tarfile, io, shutil, json
from pathlib import Path as P

sys.path.insert(0, "experiments/phase1")
import run as r

if not __debug__:
    raise RuntimeError
pin = "c6d4740ee700c551a6892dd57eb9578173db7bfc"
w = P(sys.argv[1]).resolve()
out = w / "out"


def call(path, *args):
    sp.run([sys.executable, "-B", path, *args], check=True, env=r.env)


def text(path):
    return P(path).read_text(encoding="utf8")


if "stage" in sys.argv:
    w.mkdir(exist_ok=True)
    assert not list(w.iterdir())
    data = sp.check_output(
        [
            "git",
            "archive",
            pin,
            *".cargo Cargo.toml Cargo.lock foundation modules composition apps systems experiments/machine.mjs experiments/p1/baseline.json experiments/p9/check.mjs experiments/p10/results/report.json results/2026-12-18-acceptance/accept-apps".split(),
            *[
                "results/2026-12-18/cpp-" + n + ".elf"
                for n in ("monitor", "actuator", "gateway")
            ],
        ]
    )
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for f in tar:
            if f.isfile():
                p = w / f.name
                assert w in p.resolve().parents
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(tar.extractfile(f).read())
    out.mkdir()
    r.write(
        out / "inputs.json",
        dict(
            pin=pin,
            archive=r.hashlib.sha256(data).hexdigest(),
            rustc=sp.check_output(["rustc", "-Vv"]).decode(),
            board="lm3s6965evb",
        ),
    )
    node = w / "experiments/p9/check.mjs"
    node.write_text(text(node).replace("lm3s811evb", "lm3s6965evb"))
    shutil.copytree("experiments/rtos", w / "rtos")
    # Share protocol constants and serialization, without linking the P22 kernel receiver.
    wire = text(w / "systems/shared/wire/src/lib.rs").split("#[derive(Default)]")[0]
    (w / "rtos/protocol.rs").write_text(wire, encoding="utf8")
if "ports" in sys.argv:
    call("experiments/compare/build.py", w, "ports")
if "cpp" in sys.argv:
    call("experiments/p10/cpp.py", w)
if "rust" in sys.argv:
    for batch in [False, True]:
        roles = "monitor,actuator,gateway" if batch else "gateway"
        rows = json.loads(
            sp.check_output(
                ["node", "experiments/p9/check.mjs", r.deps],
                cwd=w,
                env=dict(
                    r.env, GATEWAY_BATCH=str(int(batch)), P9_ONLY="arm,p9,cpp," + roles
                ),
            )
        )
        assert len(rows["results"]) == (6 if batch else 2)
        r.write(out / ("p9.json" if batch else "word.json"), rows)
        if not batch:
            shutil.copyfile(
                w / "target/thumbv7m-none-eabi/release/gateway", w / "word.elf"
            )
