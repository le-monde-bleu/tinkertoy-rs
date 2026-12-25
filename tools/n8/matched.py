"""Same-host control using the same Cargo defaults in the detached checkout."""

from replay import C, D, save, describe, measure, sha
from pathlib import Path as P
import subprocess as sp, os
from measure import layout

out = P("target/n8/matched").resolve()
out.mkdir(parents=True, exist_ok=True)
os.environ["CARGO_TARGET_DIR"] = str(out)
data = {}
for a, t in [("arm", "thumbv7m-none-eabi"), ("ia32", "i686-unknown-linux-gnu")]:
    for r in "edge lifecycle pipeline monitor actuator gateway sampler thermal".split():
        sp.run(
            ["cargo", "build", "--release", "--frozen", "--target", t],
            cwd=C / "systems" / r,
            check=True,
        )
        p = out / t / "release" / r
        data[a + "/" + r] = dict(
            describe(p, a),
            sizes=layout(p)[:2] if a == "arm" else measure(p, a),
            sha256=sha(p),
        )
        save(D / "windows-default.json", data)
