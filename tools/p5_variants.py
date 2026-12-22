"""Exercise the external module set without modifying default images."""

import csv, hashlib, io, json, os, shutil, subprocess as sp, sys
from pathlib import Path
from system_build import build, ARM, PC
from uart_trials import live
from board import irrigation
from ia32_abi import vector_count
from p1 import metrics, ELFFile

root = Path("results/architecture-p5")
roles = ("monitor", "actuator")


def capture(root=root):
    alt = root / "compact"
    for target, group, temp in [(ARM, "rust", "p5-arm"), (PC, "ia32", "p5-pc")]:
        dst = Path("target", temp)
        dst.mkdir(exist_ok=True)
        for role in roles:
            build(role, target, "compact", lint=True)
            image = build(role, target, "compact")
            shutil.copyfile(image, dst / (role + ".elf"))
        if target == ARM:
            result = live(["p5-arm"], include_gateway=False)["p5-arm"]
            irrigation("p5-arm")
        else:
            sp.run(
                [sys.executable, "tools/pc_test.py"],
                env=dict(os.environ, TT_EVENT_VARIANT="compact"),
                check=True,
            )
        (alt / group).mkdir(exist_ok=True, parents=True)
        for role in roles:
            for ext in [".elf", ".ram"] if target == ARM else [".elf"]:
                shutil.copyfile(dst / (role + ext), alt / group / (role + ext))
    (alt / "workload.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )


def compare(write, root=root):
    alt = root / "compact"
    rows = io.StringIO()
    writer = csv.writer(rows, lineterminator="\n")
    writer.writerow(["profile", "metric", "default_B", "compact_B", "delta_B"])
    hashes = {}
    for group in ("rust", "ia32"):
        for role in roles:
            relative = Path(group, role + ".elf")
            image = alt / relative
            default = root / "after" / relative
            a, b = metrics(default), metrics(image)
            assert image.read_bytes() != default.read_bytes()
            if group == "ia32":
                with image.open("rb") as f:
                    assert not vector_count(
                        ELFFile(f).get_section_by_name(".text").data()
                    )
            for k in a:
                writer.writerow(
                    [relative.with_suffix("").as_posix(), k, a[k], b[k], b[k] - a[k]]
                )
    work = json.loads((alt / "workload.json").read_bytes())
    assert work["monitor"] == 3 and work["actuator"]["cycles"] == 32
    for path in sorted(alt.glob("*/*")):
        hashes[path.relative_to(alt).as_posix()] = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
    assert hashes["rust/actuator.elf"] == work["actuator"]["sha256"]
    for name, data in [
        ("delta.csv", rows.getvalue()),
        ("images.json", json.dumps(hashes, indent=2) + "\n"),
    ]:
        if write:
            (alt / name).write_text(data, encoding="utf8", newline="\n")
        assert (alt / name).read_text() == data
    print("PASS compact ARM and IA-32 images, 14 paired metrics")


def main(root):
    if not __debug__ or sys.argv[1:] not in (["build"], ["capture"], ["check"]):
        raise SystemExit("use build, capture or check")
    if sys.argv[1] == "build":
        capture(root)
    else:
        compare(sys.argv[1] == "capture", root)


if __name__ == "__main__":
    main(root)
