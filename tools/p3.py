"""P2/P3 measurements with identical IA-32 flags. Keep the P2 archive read-only."""

from pathlib import Path
import json
import shutil
import subprocess as sp
import sys
import p1
import p2
from ia32_abi import check

BASE = "4472a4dc5c0f346b370779cc369096288bbf60bc"
OUT = Path("results/architecture-p3")


def acceptance(write, out=OUT, phase="P3", controls=None):
    dest = out / "acceptance"
    control_dir = controls or dest / "ports"
    if write:
        for group in ["matched", "accept-apps", "results-corrected", "ports"]:
            (dest / group).mkdir(parents=True, exist_ok=True)
            for f in (Path("target") / group).glob("*"):
                if f.suffix in (".json", ".csv"):
                    shutil.copyfile(f, dest / group / f.name)
        for system in ("freertos", "zephyr"):
            for name in p1.ROLES:
                built = Path("target") / system / (name + ".elf")
                reference = control_dir / (system + "-" + name + ".elf")
                if controls is None:
                    shutil.copyfile(built, reference)
                else:
                    assert built.read_bytes() == reference.read_bytes(), built

    def data(path):
        return json.loads((dest / path).read_bytes())

    ports = data("ports/summary.json")
    for system in ("ia32", "freertos", "zephyr"):
        for name in p1.ROLES:
            image = (
                out / "after/ia32" / (name + ".elf")
                if system == "ia32"
                else control_dir / (system + "-" + name + ".elf")
            )
            assert p1.digest(image.read_bytes()) == ports[system][name]["sha256"], image
    for name in p1.ROLES:
        digest = p1.digest((out / "after/rust" / (name + ".elf")).read_bytes())
        assert digest == data("accept-apps/apps.json")["rust"][name]["sha256"], name
    workload = data("accept-apps/workload.json")
    for group in ["cpp-uart", "rust"]:
        w = workload[group]
        assert (w["monitor"], w["actuator"]["cycles"], w["gateway"]) == (3, 32, 1000)
    for group in ["ports", "results-corrected"]:
        assert len((dest / group / "rtt.csv").read_text().splitlines()) == 1001
    print(phase, "PASS: 9 port hashes, 3 application hashes and paired workloads")


def run(write):
    p2.run(False)
    old = p2.OUT / "after"
    if write:
        pinned = sp.check_output(
            ["git", "show", BASE + ":results/architecture-p2/images.json"]
        )
        assert json.loads(pinned) == json.loads((p2.OUT / "images.json").read_bytes())
        p1.capture(OUT, BASE, True)
    env, prev = [
        json.loads((folder / "environment.json").read_bytes())
        for folder in (OUT, p2.OUT)
    ]
    for field in ("rustc", "cargo"):
        assert env[field] == prev[field], field
    p1.compare(write, OUT, BASE, old, ("p2_B", "p3_B"))
    check(OUT / "after/ia32")
    acceptance(write)
    for image in (OUT / "after").rglob("*.elf"):
        with image.open("rb") as f:
            elf = p1.ELFFile(f)
            symbols = {
                s.name
                for s in elf.get_section_by_name(".symtab").iter_symbols()
                if s["st_shndx"] != "SHN_UNDEF"
            }
            required = (
                {"_start", "setup", "route", "vectors"}
                if image.parent.name == "ia32"
                else {"reset", "boot", "switch", "handle"}
            )
            assert required <= symbols, (image, required - symbols)
    print("P3 PASS: image entry points, pinned P2 baseline, toolchain, heaps and sizes")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["capture"], ["check"]):
        raise SystemExit("use capture or check without -O")
    run(sys.argv[1] == "capture")
