"""Build both legacy application sets under the SDK's Cargo profile."""

import io, os, sys, json, shutil, zipfile, tempfile, subprocess as sp
from pathlib import Path
from board17 import run
from develop17 import OUT, ROOT, ROLES, table

sys.path.insert(0, "sdk")
from compose import ROLES as ENTRY, TARGET
from interaction16 import recipe


def main():
    rows = []
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        work = Path(tmp).resolve()
        old = work / "base"
        sha = (OUT.parent / "baseline.txt").read_text().strip()
        data = sp.check_output(
            [
                "git",
                "archive",
                "--format=zip",
                sha,
                "Cargo.toml",
                "Cargo.lock",
                "src",
                "board.ld",
                *(
                    ["platforms", "apps"]
                    if os.getenv("ROUTE_R21")
                    else ["examples", "tools/route_a/interaction/client.rs"]
                ),
            ]
        )
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.extractall(old)
        link = work / "link.rs"
        link.write_text(recipe(("Ring", "Tagged", True, 2)))
        legacy = dict(
            monitor="examples/sensor.rs",
            actuator="examples/actuator.rs",
            gateway="examples/gateway.rs",
            sampler="tools/route_a/interaction/client.rs",
        )
        for version, root in [("sdk-cargo16", old), ("sdk-cargo17", ROOT)]:
            dest = Path("target") / version
            dest.mkdir(exist_ok=True)
            for task in ROLES:
                wd = work / version / task
                wd.mkdir(parents=True)
                (wd / "Cargo.toml").write_text(
                    f"""[package]
name = "iot-image"
version = "0.1.0"
edition = "2021"
[workspace]
[[bin]]
name = "iot-image"
path = {json.dumps((root/(legacy if root==old and not os.getenv("ROUTE_R21") else ENTRY)[task]).as_posix())}
[profile.release]
lto = true
codegen-units = 1
opt-level = "s"
panic = "abort"
[dependencies]
tinkertoy-rs = {{ path = {json.dumps(root.as_posix())} }}
""",
                    encoding="utf8",
                )
                flags = ["--cfg", "route_interaction"] if task == "sampler" else []
                sp.run(
                    [
                        "cargo",
                        "rustc",
                        "--offline",
                        "--target",
                        TARGET,
                        "--release",
                        "--bin",
                        "iot-image",
                        "--",
                        "-Aunexpected_cfgs",
                        *flags,
                        "-Clink-arg=-T" + str(root / "board.ld"),
                    ],
                    cwd=wd,
                    env=dict(
                        os.environ,
                        ASSEMBLY=str(link),
                        CARGO_TARGET_DIR=str(wd / "build"),
                    ),
                    check=True,
                )
                shutil.copyfile(
                    wd / "build" / TARGET / "release/iot-image",
                    dest / (("monitor" if task == "sampler" else task) + ".elf"),
                )
                rows.append(run(task, dest))
    table("cargo.csv", "build,task,flash,static_ram,msp,users,sha256", rows)


if __name__ == "__main__":
    main()
