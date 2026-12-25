"""Counterfactual measurement only: N3 generic binding with N2 ARM callbacks."""

import os, subprocess, shutil, json, hashlib, tempfile
from pathlib import Path

root = Path.cwd()
sysroot = Path(
    subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip()
)
with tempfile.TemporaryDirectory(dir="systems") as tmp:
    for rel in [
        "Cargo.lock",
        "Cargo.toml",
        ".cargo/config.toml",
        "src/main.rs",
        "src/system.rs",
        "src/arm.rs",
    ]:
        dest = Path(tmp) / rel
        dest.parent.mkdir(exist_ok=True)
        src = Path("systems/pipeline") / rel
        if rel == "src/arm.rs":
            dest.write_bytes(
                subprocess.check_output(["git", "show", "f979888:" + src.as_posix()])
            )
        else:
            shutil.copyfile(src, dest)
    for arch, target in [
        ("arm", "thumbv7m-none-eabi"),
        ("ia32", "i686-unknown-linux-gnu"),
    ]:
        out = root / "target/n3" / ("bridge-" + arch)
        out.mkdir(parents=True, exist_ok=True)
        env = dict(
            os.environ,
            PATH=os.pathsep.join(
                [str(sysroot / "bin"), os.environ["SystemRoot"] + "/System32"]
            ),
            CARGO_TARGET_DIR=str(out / "out"),
            CARGO_HOME=str(out / "home"),
        )
        for key in [
            "RUSTFLAGS",
            "ASSEMBLY",
            "CARGO_ENCODED_RUSTFLAGS",
            "RUSTC_WRAPPER",
            "RUSTC_WORKSPACE_WRAPPER",
        ]:
            env.pop(key, None)
        subprocess.run(
            ["cargo", "build", "--release", "--frozen", "--target", target],
            cwd=tmp,
            env=env,
            check=True,
        )
        elf = out / "0.elf"
        shutil.copyfile(out / "out" / target / "release/pipeline", elf)
        (out / "records.json").write_text(
            json.dumps(
                [
                    dict(
                        case=0,
                        features=[],
                        sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
                    )
                ]
            )
        )
