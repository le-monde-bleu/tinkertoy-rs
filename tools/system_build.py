"""Build one independent image from a checkout or a reduced source tree."""

import os
from pathlib import Path
import subprocess as sp
from image_paths import remap

ARM = "thumbv7m-none-eabi"
PC = "i686-unknown-linux-gnu"


def build(
    role, target=ARM, features="", extra=(), link=None, lint=False, normalize=True
):
    manifest = Path("systems", role, "Cargo.toml")
    board = "pc" if target == PC else "lm3s811"
    script = link or Path("boards", board, "link.ld")
    cmd = [
        "cargo",
        "clippy" if lint else "rustc",
        "--manifest-path",
        manifest,
        "--target-dir",
        "target/systems",
        "--offline",
        "--locked",
        "--release",
        "--target",
        target,
        "--bin",
        role,
    ]
    if features:
        cmd += ["--features", features]
    env = os.environ.copy()
    if target == PC:
        flags = [
            "-Crelocation-model=static",
            "-Ctarget-feature=-sse,-sse2",
            "-Clinker=rust-lld",
            "-Clinker-flavor=ld.lld",
            *remap(),
        ]
        if normalize:
            # The PC composition uses relative #[path] modules. Retain distinct
            # logical panic locations without embedding repeated parent traversals.
            prefix = Path("../common/pc")
            paths = [(".", "pc"), ("../..", "systems"), ("../../..", ".")]
            extra = [
                *extra,
                *(
                    f"--remap-path-prefix={prefix / src}={label}"
                    for src, label in paths
                ),
            ]
        env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(flags)
    cmd += (
        ["--", "-D", "warnings"]
        if lint
        else ["--", "-C", f"link-arg=-T{script.resolve().as_posix()}", *extra]
    )
    sp.run(cmd, check=True, env=env)
    return Path("target/systems", target, "release", role)


if __name__ == "__main__":
    import argparse

    roles = ("monitor", "actuator", "gateway", "lifecycle")
    parser = argparse.ArgumentParser(description=__doc__)
    available = sorted(p.parent.name for p in Path("systems").glob("*/Cargo.toml"))
    parser.add_argument("role", nargs="?", choices=available)
    parser.add_argument("--arch", choices=("arm", "ia32"))
    parser.add_argument("--lint", action="store_true")
    parser.add_argument(
        "--compact", action="store_true", help="select the external event modules"
    )
    args = parser.parse_args()
    if args.compact and args.role not in ("monitor", "actuator"):
        parser.error("--compact requires monitor or actuator")
    targets = {"arm": ARM, "ia32": PC}
    for name in [args.role] if args.role else roles:
        for arch in [targets[args.arch]] if args.arch else targets.values():
            image = build(name, arch, "compact" if args.compact else "", lint=args.lint)
            if not args.lint:
                print(image, flush=True)
