"""Build frozen profiles outside the workspace without invoking downstream Cargo hooks."""

from pathlib import Path
import hashlib, json
import argparse, tomllib, os, subprocess as sp, tempfile

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "src/foundation"
TARGETS = {
    "arm": ("thumbv7m-none-eabi", "lm3s811", ROOT / "board.ld"),
    "ia32": ("i686-unknown-linux-gnu", "ia32", ROOT / "platforms/ia32/link.ld"),
}


def candidate(source, arch, model, timer, features):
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
        args.extend([f"--remap-path-prefix={ROOT}=/tt", "-Cdebuginfo=0"])
        profile = []
        if model == "events":
            profile.extend(["--cfg", 'feature="event-only"'])
        if timer:
            profile.extend(["--cfg", 'feature="timer"'])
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
                *profile,
                str(LIB / "lib.rs"),
            ]
        )
        if "first" in features:
            run(
                [
                    "--crate-type=rlib",
                    "--crate-name=tt_policies",
                    *dep,
                    str(ROOT / "sdk/policies/lib.rs"),
                ]
            )
            dep.extend(["--extern", "tt_policies=libtt_policies.rlib"])
        run(
            [
                "--crate-type=rlib",
                "--emit=link,dep-info",
                *[
                    arg
                    for feature in features
                    for arg in ("--cfg", f'feature="{feature}"')
                ],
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
        approved = json.loads(Path(__file__).with_name("kit-clients.json").read_bytes())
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
        return (d / "app.elf").read_bytes()


def config(folder):
    spec = tomllib.loads((folder / "system.toml").read_text(encoding="utf8"))
    if (
        set(spec) != {"model", "timer", "features"}
        or type(spec["timer"]) != bool
        or spec["model"] not in ("threads", "events")
    ):
        raise ValueError("fixed stack, entry and grant checks are mandatory")
    features = spec["features"]
    if (
        not isinstance(features, list)
        or len(features) != len(set(features))
        or set(features) - {"pool", "standard", "first"}
    ):
        raise ValueError("unsupported policy combination")
    if "first" in features and "pool" not in features:
        raise ValueError("placement requires pool")
    if spec["model"] == "events" and (features or spec["timer"]):
        raise ValueError("thread capability required")
    return spec


def export(dest):
    dest.mkdir(exist_ok=False)
    files = [
        "board.ld",
        "platforms/ia32/link.ld",
        "src/storage/placement.rs",
        "sdk/policies/Cargo.toml",
        "sdk/policies/lib.rs",
        "sdk/kit.py",
        "sdk/kit_check.py",
        "sdk/kit-clients.json",
        "sdk/kit-review.json",
    ]
    files.extend(
        str(p.relative_to(ROOT))
        for p in LIB.iterdir()
        if p.suffix in (".rs", ".s", ".toml")
    )
    for name in files:
        path = dest / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes((ROOT / name).read_bytes().replace(b"\r\n", b"\n"))


def main(argv):
    if len(argv) == 2 and argv[0] == "export":
        export(Path(argv[1]))
        return
    p = argparse.ArgumentParser()
    p.add_argument("package", type=Path)
    p.add_argument("--platform", choices=TARGETS, required=True)
    p.add_argument("-o", type=Path, required=True)
    a = p.parse_args(argv)
    from kit_check import admit

    spec = config(a.package)
    data = candidate(a.package / "src/lib.rs", a.platform, **spec)
    report = admit(data, a.platform, spec)
    with a.o.open("xb") as f:
        f.write(data)
    print(json.dumps(report))


if __name__ == "__main__":
    import sys

    main(sys.argv[1:])
