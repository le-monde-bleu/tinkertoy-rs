"""Strict live UART comparison. Build both patched C++ variants and Rust first."""

import json, sys, shutil, subprocess
from pathlib import Path

sys.path.insert(0, "tools")
from measure import layout, report, ELFFile
from uart_trials import live

out = Path("target/accept-apps")
out.mkdir(exist_ok=True)
# Re-link with the same 1 KiB MSP budget as C++. On this board the only
# difference is a link assertion. Require identical bytes before reusing ELFs.
link = Path("boards/lm3s811/link.ld").read_text()
assert link.count("0x20001800") == 1
script = out / "one-k.ld"
script.write_text(
    link.replace("0x20001800", "0x20001C00").replace("reserve 2K", "reserve 1K")
)
for example in ("sensor", "actuator", "gateway"):
    role = "monitor" if example == "sensor" else example
    subprocess.run(
        [
            "cargo",
            "rustc",
            "--release",
            "--target",
            "thumbv7m-none-eabi",
            "--example",
            example,
            "--",
            "-C",
            f"link-arg=-T{script.as_posix()}",
        ],
        check=True,
    )
    built = Path("target/thumbv7m-none-eabi/release/examples", example)
    assert built.read_bytes() == Path("target/rust", role + ".elf").read_bytes()
runs = live()
data = {}
for version, result in runs.items():
    data[version] = {}
    assert (result["monitor"], result["actuator"]["cycles"], result["gateway"]) == (
        3,
        32,
        1000,
    )
    for role in ("monitor", "actuator", "gateway"):
        variant = result["actuator"]["variant"] if role == "actuator" else version
        root = Path("target") / variant
        image = root / (role + ".elf")
        _, _, kernel, users = layout(image)
        m = report(image)
        with image.open("rb") as f:
            section = ELFFile(f).get_section_by_name(".data")
            m["flash"] += section.data_size if section else 0
        assert all(end - start == 1024 for start, end in users)
        assert all(b[0] - a[0] == 1040 for a, b in zip(users, users[1:]))
        assert len(users) == (4 if role == "gateway" else 1)
        assert 0 < m["kernel"] < 1024 <= kernel[1] - kernel[0]
        raw = image.with_suffix(".ram").read_bytes()
        assert len(raw[kernel[1] - 1024 : kernel[1]].lstrip(b"\xa5")) == m["kernel"]
        assert all(0 < x < 1024 for x in m["users"])
        m.update(
            variant=variant,
            msp_default=kernel[1] - kernel[0],
            msp_budget=1024,
            stack_pool=1040 * len(users),
        )
        data[version][role] = m
        for ext in (".elf", ".ram"):
            shutil.copyfile(image.with_suffix(ext), out / (variant + "-" + role + ext))
    shutil.copyfile(
        Path("target", version) / "times.json", out / (version + "-times.json")
    )
(out / "workload.json").write_text(json.dumps(runs, indent=2) + "\n")
(out / "apps.json").write_text(json.dumps(data, indent=2) + "\n")
print(data)
