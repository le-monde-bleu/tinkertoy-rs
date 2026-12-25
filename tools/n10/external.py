"""Test-only fixture installer. Final packages use cargo build --frozen directly."""

from boot import P, run, sha, json, os, shutil
import subprocess as sp, tempfile

assert __debug__
root = P.cwd()
out = root / "results/open-assembly/n10"
out.mkdir(parents=True, exist_ok=True)
src = root / "examples/n10/water"
targets = {"arm": "thumbv7m-none-eabi", "ia32": "i686-unknown-linux-gnu"}
rust = P(sp.check_output(["rustc", "--print", "sysroot"], text=True).strip()) / "bin"
env = dict(
    os.environ,
    CARGO_NET_OFFLINE="true",
    CARGO_INCREMENTAL="0",
    PATH=str(rust) + os.pathsep + os.environ["SystemRoot"] + "/System32",
    RUSTC=str(rust / "rustc.exe"),
)
for k in [
    "RUSTFLAGS",
    "CARGO_ENCODED_RUSTFLAGS",
    "RUSTC_WRAPPER",
    "RUSTC_WORKSPACE_WRAPPER",
    "CARGO_BUILD_RUSTFLAGS",
]:
    env.pop(k, None)
assert not any(
    shutil.which(n, path=env["PATH"]) for n in ("py", "python", "python3", "pypy")
)


def save(name, items):
    (out / name).write_text(
        json.dumps(items, sort_keys=True, indent=2) + "\n", newline="\n"
    )


def inventory(kit):
    return {
        p.relative_to(kit).as_posix(): sha(p) for p in kit.rglob("*") if p.is_file()
    }


def install(kit):
    for item in [
        "src",
        "assembly",
        "Cargo.toml",
        "board.ld",
        "platforms/arm/board/machine.rs",
        "platforms/arm/board/switch.s",
        "platforms/ia32/machine.rs",
        "platforms/ia32/pc.rs",
        "platforms/ia32/link.ld",
        "platforms/ia32/boot.s",
    ]:
        for p in [P(item)] if P(item).is_file() else P(item).rglob("*"):
            if (
                "target" not in p.parts
                and p.is_file()
                and p.suffix in [".toml", ".rs", ".ld", ".s"]
            ):
                (kit / p).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(p, kit / p)


def cargo(p, *args, reason=None, extra=None):
    r = sp.run(
        [rust / "cargo.exe", *args],
        env=env | {"CARGO_HOME": str(p / "cargo-home")} | (extra or {}),
        cwd=p,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        text=True,
        errors="replace",
    )
    if not (
        r.returncode == 0 if not reason else r.returncode == 101 and reason in r.stdout
    ):
        raise RuntimeError((p, args, reason, r.stdout[-1500:]))
    if reason:
        return next(l.strip() for l in r.stdout.splitlines() if reason in l)


def package(p, kit, name):
    p.mkdir(parents=True)
    for path in [
        "Cargo.toml",
        "application/Cargo.toml",
        ".cargo/config.toml",
        "application/src/lib.rs",
    ]:
        dest = p / path
        dest.parent.mkdir(exist_ok=True, parents=True)
        data = (src / path).read_text()
        if path.endswith("Cargo.toml"):
            token = "../../../.." if path.startswith("application") else "../../.."
            data = (
                data.replace(
                    token, os.path.relpath(kit, dest.parent).replace("\\", "/")
                )
                .replace("reservoir", name)
                .replace("water-controller", name + "-logic")
            )
        dest.write_text(data)
    cargo(p, "generate-lockfile", "--offline")


def test():
    records = {}
    rejects = {}
    with tempfile.TemporaryDirectory(prefix="tt boot ", dir=P.home()) as directory:
        base = P(directory)
        kit = base / "kit"
        install(kit)
        before = inventory(kit)
        save("kit.json", before)
        for path in ["near", "space here/other/nested"]:
            for name in ["cistern", "delta-node"]:
                p = base / path / name
                package(p, kit, name)
                for a, t in targets.items():
                    key = f"{path}/{name}/{a}"
                    cargo(p, "build", "--release", "--frozen", "--target", t)
                    records[key] = run(
                        a,
                        p / "target" / t / "release/water",
                        name + "-" + path.split("/")[0],
                    )
                    print(key, records[key]["sizes"], flush=True)
                    save("external.json", records)
        lib = p / "application/src/lib.rs"
        initial = lib.read_text()
        for a, t in targets.items():
            opts = ["build", "--release", "--frozen", "--target", t]
            for case, code, reason in [
                (
                    "entry",
                    initial.replace(
                        "pub struct System;", "pub struct System; pub struct System;"
                    ),
                    "E0428",
                ),
                (
                    "duplicate",
                    initial.replace(
                        "for n in 1..=3 {", "let _taken = port; for n in 1..=3 {"
                    ),
                    "E0382",
                ),
                ("missing", "#![no_std]\npub struct System;", "E0599"),
            ]:
                lib.write_text(code)
                rejects[a + "-" + case] = cargo(p, *opts, reason=reason)
            lib.write_text(initial)
            rejects[a + "-flags"] = cargo(
                p,
                *opts,
                reason="invalid board flags",
                extra={"RUSTFLAGS": "--cfg=bad_board"},
            )
            cargo(p, *opts)
        rejects["unsupported"] = cargo(
            p, "build", "--release", "--frozen", reason="unsupported startup target"
        )
        assert before == inventory(kit)
        save("rejects.json", rejects)


if __name__ == "__main__":
    test()
