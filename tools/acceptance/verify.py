"""Read-only acceptance checks. Run from the repository root."""

from pathlib import Path
import json, sys, hashlib, subprocess, zipfile, io

sys.path.insert(0, "tools")
from measure import report, ELFFile, layout

root = Path("results/2026-12-18-acceptance")


def read(p):
    return json.loads((root / p).read_text())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


for key, expected in read("matched/metrics.json").items():
    folder = root / "matched"
    image = folder / (key + ".elf")
    assert digest(image) == expected["sha256"]
    with image.open("rb") as f:
        elf = ELFFile(f)
        assert elf.get_section_by_name(".bss").data_size == expected["static_ram"]
        assert (
            sum(
                s.data_size
                for s in elf.iter_sections()
                if s["sh_flags"] & 2 and s["sh_addr"] < 65536
            )
            == expected["flash"]
        )
    assert len(expected["msp"]) == 3
    for i, peak in enumerate(expected["msp"], 1):
        raw = (folder / f"{key}-{i}.ram").read_bytes()
        assert len(raw) == 8192 and peak == len(raw[-2048:].lstrip(b"\xa5"))
    assert raw == image.with_suffix(".ram").read_bytes()
    assert len(read(f"matched/events{key[-1]}.json")) == expected["steps"]

for system, roles in read("accept-apps/apps.json").items():
    assert len(read(f"accept-apps/{system}-times.json")) == 1000
    for role, expected in roles.items():
        image = root / "accept-apps" / (expected["variant"] + "-" + role + ".elf")
        observed = report(image)
        with image.open("rb") as f:
            data = ELFFile(f).get_section_by_name(".data")
            observed["flash"] += data.data_size if data else 0
        assert all(expected[k] == v for k, v in observed.items()), image
        _, _, kernel, users = layout(image)
        assert expected["stack_pool"] == len(users) * 1040
        assert expected["msp_default"] == kernel[1] - kernel[0]
        assert observed["kernel"] < expected["msp_budget"] == 1024
# Link the unmodified C++ images from the UART experiment to the three SP traces.
traces = read("active-final/summary.json")
with zipfile.ZipFile(root / "final-eight/uart.zip") as z:
    for role, systems in traces.items():
        for version in ("cpp", "rust"):
            raw = z.read(f"{version}-{role}.elf")
            assert all(
                m["sha256"] == hashlib.sha256(raw).hexdigest() for m in systems[version]
            )
            sections = [
                s for s in ELFFile(io.BytesIO(raw)).iter_sections() if s["sh_flags"] & 2
            ]
            flash = sum(
                s.data_size
                for s in sections
                if s["sh_addr"] < 65536 or s.name == ".data"
            )
            ram = sum(
                s.data_size
                for s in sections
                if s["sh_addr"] >= 0x20000000 and s.name != ".stacks"
            )
            print(role, version, flash, ram)
print("PASS matched images and application snapshots", flush=True)
for script, folder in [
    ("active_report", "active-final"),
    ("water_report", "water-archive"),
    ("stack_trials", "final-seven"),
    ("uart_trials", "final-eight"),
]:
    subprocess.run(
        [sys.executable, "tools/" + script + ".py", "--out", root / folder], check=True
    )
