"""Trusted image builder: accepts a single Rust module, never a client manifest."""

from pathlib import Path
import hashlib, json
import argparse, os, subprocess as sp, tempfile, shutil

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "src/foundation"
TARGETS = {
    "arm": ("thumbv7m-none-eabi", "lm3s811", ROOT / "board.ld"),
    "ia32": ("i686-unknown-linux-gnu", "ia32", ROOT / "platforms/ia32/link.ld"),
}


def build(source, arch, dest):
    target, board, script = TARGETS[arch]
    if not source.is_file() or source.suffix != ".rs" or source.is_symlink():
        raise ValueError("expected a single Rust source file")
    # No Cargo invocation inside the client. No client linker script or dependency search path.
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(
            ("CARGO_", "RUSTFLAGS", "RUSTC_", "RUSTDOC", "RUSTUP_TOOLCHAIN")
        )
    }
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        version = sp.check_output(["rustc", "-Vv"], cwd=d, env=env, text=True)
        if (
            "commit-hash: f6e511eec7342f59a25f7c0534f1dbea00d01b14"
            not in version.splitlines()
        ):
            raise ValueError("use R37 rustc 1.82.0")
        body = source.read_bytes().replace(b"\r\n", b"\n")
        (d / "client.rs").write_bytes(body)
        (d / "shim.rs").write_text(
            """#![no_std]
#![no_main]
extern crate client;
#[no_mangle]
pub extern "Rust" fn tt_program()->tt_foundation::Program {client::program()}
"""
        )
        args = [
            "rustc",
            "--edition=2021",
            "--target",
            target,
            "-Copt-level=s",
            "-Cpanic=abort",
            "-Ccodegen-units=1",
            "-Crelocation-model=static",
        ]
        if LIB != ROOT / "src/foundation":
            args.append(f"--remap-path-prefix={LIB}={ROOT / 'src/foundation'}")
        extra = []
        if arch == "ia32":
            args += ["-Ctarget-feature=-sse,-sse2"]
            extra = ["-Clinker=rust-lld", "-Clinker-flavor=ld.lld"]
        dep = ["--extern", "tt_foundation=libtt_foundation.rlib"]

        def run(more):
            sp.run(args + more, check=True, cwd=d, env=env)

        run(
            [
                "--crate-type=rlib",
                "--crate-name=tt_foundation",
                "--cfg",
                f'feature="{board}"',
                str(LIB / "lib.rs"),
            ]
        )
        run(
            [
                "--crate-type=rlib",
                "--emit=link,dep-info",
                "--forbid=unsafe_code",
                "--forbid=unknown_lints",
                *dep,
                "client.rs",
            ]
        )
        # Reject additional modules/includes even when only core APIs are used.
        if (d / "client.d").read_text().splitlines()[0].split()[1:] != ["client.rs"]:
            raise ValueError("unexpected client source dependency")
        # Only reviewed sources may reach the linker, including native linkage metadata.
        approved = json.loads(Path(__file__).with_name("clients.json").read_bytes())
        if hashlib.sha256(body).hexdigest() not in approved.values():
            raise ValueError("client not reviewed for linking")
        run(
            [
                "--crate-type=bin",
                "-Ldependency=.",
                "-Clto=fat",
                *extra,
                "-Clink-arg=-T" + str(script),
                *dep,
                "--extern",
                "client=libclient.rlib",
                "shim.rs",
                "-o",
                "app.elf",
            ]
        )
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(d / "app.elf", dest)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("arch", choices=TARGETS)
    p.add_argument("client", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    build(args.client, args.arch, args.output)
