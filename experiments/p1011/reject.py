"""Mutate the installed policy in isolated, real release builds."""

import os, shutil, subprocess as sp, tempfile
from pathlib import Path as P

with tempfile.TemporaryDirectory(prefix="tt-entry-", dir=P.home()) as tmp:
    w = P(tmp)
    for d in (
        ".cargo",
        "foundation",
        "composition",
        "modules",
        "systems/smoke",
        "systems/irrigation",
        "apps/actuator",
        "apps/monitor",
        "apps/gateway",
    ):
        shutil.copytree(d, w / d, ignore=shutil.ignore_patterns("target"))
    for f in ("Cargo.toml", "Cargo.lock"):
        shutil.copy(f, w)
    p = w / "systems/smoke/src/main.rs"
    src = p.read_text()
    other = (
        "mod another {use super::*;\n"
        + src[src.index("struct Driver;") :]
        .replace("crate::Driver", "crate::another::Driver")
        .replace("DEFAULT];", "DEFAULT*2];")
        + "\n}"
    )
    for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
        for mutation, diagnostic in [
            ("fn private(){let _=tt_startup::Machine::<Driver,1,0>::BYTES;}", "E0433"),
            ("#[used] static BAD:fn()=tt_startup::bind::<Driver,1,1,0>;", "E0080"),
            (other, "multiple installed drivers"),
        ]:
            p.write_text(src + "\n" + mutation, encoding="utf8")
            r = sp.run(
                [
                    "cargo",
                    "build",
                    "--release",
                    "--target",
                    target,
                    "--frozen",
                    "-p",
                    "tt-smoke",
                    "--features",
                    "boot",
                    "--bin",
                    "p2",
                ],
                cwd=w,
                env=dict(os.environ, CARGO_INCREMENTAL="0"),
                capture_output=True,
            )
            assert r.returncode and diagnostic.encode() in r.stderr, r.stderr.decode(
                errors="replace"
            )[-1600:]
            print(target, diagnostic, "rejected")
