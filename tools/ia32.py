"""Run a Multiboot protected-mode switch test using v86."""

import sys, hashlib, subprocess as sp, urllib.request, os
from pathlib import Path
from workspace import library
from ia32_abi import check

out = Path("target/ia32")
out.mkdir(exist_ok=True, parents=True)
if not (out / "node_modules/v86/build/v86.wasm").is_file():
    sp.run(
        [
            "npm.cmd" if os.name == "nt" else "npm",
            "install",
            "--prefix",
            out,
            "--ignore-scripts",
            "--no-audit",
            "--no-fund",
            "v86@0.5.494",
        ],
        check=True,
    )
rom = out / "seabios.bin"
if not rom.is_file():
    urllib.request.urlretrieve(
        "https://raw.githubusercontent.com/copy/v86/3d290f2/bios/seabios.bin", rom
    )
if (
    hashlib.sha256(rom.read_bytes()).hexdigest()
    != "73e3f359102e3a9982c35fce98eb7cd08f18303ac7f1ba6ebfbe6cdc1c244d98"
):
    raise ValueError("unexpected BIOS hash")
flags = [
    "rustc",
    "--target",
    "i686-unknown-linux-gnu",
    "--edition=2021",
    "-Cpanic=abort",
    "-Crelocation-model=static",
    "-Copt-level=s",
    "-Ctarget-feature=-sse,-sse2",
]
if "--original-paths" not in sys.argv:
    from image_paths import remap

    flags += remap()
# Precompiled core can contain SIMD even when all local crates disable it.
# Whole-program optimization removes unused formatting paths in these images.
final = flags + ["-Clto=fat", "-Ccodegen-units=1"]
static_link = library(flags, applications=True)
for name in ["kernel", "monitor", "actuator", "gateway", "lifecycle"]:
    opts = ["ia32/kernel.rs"] if name == "kernel" else ["ia32/apps.rs", "--cfg", name]
    sp.run(
        final
        + opts
        + static_link
        + [
            "-Clinker=rust-lld",
            "-Clinker-flavor=ld.lld",
            "-Clink-arg=-Tboards/pc/link.ld",
            "-o",
            out / (name + ".elf"),
        ],
        check=True,
    )
# Keep alloc out of the static reference images. Compile both the library
# and the clients without SSE because the interrupt frames save only GPRs.
dynamic_link = library(flags, alloc=True, applications=True)
for name in ["dynamic", "retained"]:
    sp.run(
        final
        + ["ia32/apps.rs", "--cfg", "lifecycle", "--cfg", "dynamic"]
        + (["--cfg", "retained"] if name == "retained" else [])
        + dynamic_link
        + [
            "-Clinker=rust-lld",
            "-Clinker-flavor=ld.lld",
            "-Clink-arg=-Tboards/pc/link.ld",
            "-o",
            out / (name + ".elf"),
        ],
        check=True,
    )
check(out)
if "--build" not in sys.argv:
    sp.run(["node", "ia32/policies.mjs"], check=True, timeout=100)
    sp.run(["node", "ia32/test.mjs"], check=True, timeout=40)
    sp.run([sys.executable, "tools/pc_test.py"], check=True, timeout=120)
