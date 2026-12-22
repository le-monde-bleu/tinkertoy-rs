"""Build the actual Cargo dependency graph for freestanding rustc clients."""

from pathlib import Path
import json
import os
import subprocess


def library(flags, *, alloc=False, applications=False):
    """Return rustc linkage arguments, keeping the probe's target and codegen flags."""
    args = list(flags)
    cmd = ["cargo", "build", "--offline", "--locked", "--lib", "-p", "tinkertoy-rs"]
    names = ["tinkertoy_rs"]
    if applications:
        for package in [
            "tt-api",
            "tt-monitor",
            "tt-actuator",
            "tt-gateway",
            "tt-lifecycle",
        ]:
            cmd.extend(["-p", package])
            names.append(package.replace("-", "_"))
    out = Path("target/probe-libs")
    cmd += ["--target-dir", out]
    if "--target" in args:
        i = args.index("--target")
        target = args[i + 1]
        cmd += ["--target", target]
        out /= target
    if alloc:
        cmd += ["--features", "tinkertoy-rs/alloc"]
    # Cargo hashes the artifacts by features and rustflags. Use the exact
    # hashed rlib reported by this build, even for concurrent probe builds.
    cmd += ["--message-format=json-render-diagnostics"]
    codegen = [a for a in args if str(a).startswith(("-C", "--remap-path-prefix="))]
    if "-Cembed-bitcode=yes" not in codegen:
        codegen.append("-Cembed-bitcode=yes")
    env = dict(
        os.environ,
        CARGO_ENCODED_RUSTFLAGS="\x1f".join(codegen),
        CARGO_PROFILE_DEV_DEBUG="0",
        CARGO_PROFILE_DEV_INCREMENTAL="false",
    )
    if "-Copt-level=s" in codegen:
        env.update(
            CARGO_PROFILE_DEV_OPT_LEVEL="s",
            CARGO_PROFILE_DEV_DEBUG_ASSERTIONS="false",
            CARGO_PROFILE_DEV_OVERFLOW_CHECKS="false",
        )
    records = subprocess.check_output(cmd, env=env)
    artifacts = {}
    for line in records.splitlines():
        record = json.loads(line)
        if (
            record.get("reason") == "compiler-artifact"
            and record["target"]["name"] in names
        ):
            (lib,) = [f for f in record["filenames"] if f.endswith(".rlib")]
            artifacts[record["target"]["name"]] = lib
    link = ["-L", f"dependency={out/'debug/deps'}"]
    for name in names:
        link += ["--extern", f"{name}={artifacts[name]}"]
    return link
