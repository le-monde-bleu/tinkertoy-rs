"""P1: capture or replay the paired main/workspace footprint comparison."""

import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import zipfile
from measure import ELFFile, report

BASE = "ad77ef9d2fe47e25de93db5ba83b12c7c1a23e56"
OLD = Path("target/p1-base")
OUT = Path("results/architecture-p1")
LIFE = ["full", "trim", "fifo", "flat", "dynamic", "retained"]
ROLES = ["monitor", "actuator", "gateway"]
PC = ["kernel", *ROLES, "lifecycle", "dynamic", "retained"]
BEFORE = "results/2026-12-19-checks/arm"
AFTER = OUT / "after/lifecycle"


def run(command, cwd):
    print(command, flush=True)
    sp.run([sys.executable, *command.split()], cwd=cwd, check=True)


def baseline_pc():
    # Run the archived driver with only the same path normalization as P1.
    source = (OLD / "tools/ia32.py").read_text(encoding="utf8")
    marker = '"-Copt-level=s",'
    assert source.count(marker) == 1
    source = "from image_paths import remap\n" + source.replace(
        marker, marker + " *remap(),"
    )
    shutil.copyfile("tools/image_paths.py", OLD / "tools/image_paths.py")
    (OLD / "tools/p1_pc.py").write_text(source, encoding="utf8")
    run("tools/p1_pc.py", OLD)


def baseline():
    # Supply only the offline simulator and Python prerequisites, never cached Rust builds.
    OLD.mkdir(parents=True, exist_ok=False)
    raw = sp.check_output(
        [
            "git",
            "archive",
            "--format=zip",
            BASE,
            "Cargo.toml",
            "Cargo.lock",
            "board.ld",
            "firmware.ld",
            "src",
            "tests",
            "examples",
            "tools",
            "ia32",
            "check.py",
        ]
    )
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        archive.extractall(OLD)
    for dep in [
        Path(".emu"),
        *Path("target").glob("xpack-qemu-*"),
        Path("target/ia32/node_modules"),
        Path("target/ia32/seabios.bin"),
        Path("target/ia32/package.json"),
        Path("target/ia32/package-lock.json"),
    ]:
        if dep.is_dir():
            shutil.copytree(dep, OLD / dep)
        elif dep.is_file():
            (OLD / dep.parent).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dep, OLD / dep)
    (OLD / BEFORE).mkdir(parents=True)
    for cmd in [
        "build.py",
        "build.py --fmt",
        "build.py --stack-exp",
        "round12/arm.py --write",
        "board.py rust 1000",
        "board.py fmt 1000 gateway",
    ]:
        run("tools/" + cmd, OLD)
    baseline_pc()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def capture(out=OUT, base=BASE, current_only=False):
    pairs = (
        [("after", Path("."))]
        if current_only
        else [("before", OLD), ("after", Path("."))]
    )
    for stage, root in pairs:
        folder = out / stage
        for group, roles in [
            ("rust", ROLES),
            ("fmt", ["gateway"]),
            ("stack-exp", ROLES),
            ("ia32", PC),
        ]:
            target = folder / group
            target.mkdir(parents=True, exist_ok=True)
            for name in roles:
                for suffix in (
                    [".elf", ".ram"] if group in ("rust", "fmt") else [".elf"]
                ):
                    source = root / "target" / group / (name + suffix)
                    shutil.copyfile(source, target / source.name)
            if group == "ia32":
                shutil.copyfile(
                    root / "target/ia32/policies.json", target / "policies.json"
                )
            if group in ("rust", "fmt"):
                shutil.copyfile(
                    root / "target" / group / "times.json", target / "times.json"
                )
        if stage == "before":
            shutil.copytree(root / BEFORE, folder / "lifecycle", dirs_exist_ok=True)
    info = {
        "base": base,
        "rustc": sp.check_output(["rustc", "-vV"], text=True),
        "cargo": sp.check_output(["cargo", "-V"], text=True),
    }
    (out / "environment.json").write_text(json.dumps(info, indent=2) + "\n")


def metrics(image):
    raw = image.read_bytes()
    elf = ELFFile(io.BytesIO(raw))
    if image.parent.name == "ia32":
        assert elf["e_machine"] == "EM_386"
        rodata = elf.get_section_by_name(".rodata").data()
        assert b":\\Users\\" not in rodata and b"/home/" not in rodata, image
        loads = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        assert loads
        return dict(
            file=sum(s["p_filesz"] for s in loads),
            loaded=sum(s["p_memsz"] for s in loads),
        )
    assert elf["e_machine"] == "EM_ARM"
    m = report(image) if image.parent.name != "stack-exp" else None
    sections = [s for s in elf.iter_sections() if s["sh_flags"] & 2]
    result = dict(
        flash=sum(
            s.data_size for s in sections if s["sh_addr"] < 65536 or s.name == ".data"
        ),
        static=sum(
            s.data_size
            for s in sections
            if s["sh_addr"] >= 0x20000000 and s.name != ".stacks"
        ),
        stacks=elf.get_section_by_name(".stacks").data_size,
    )
    if m:
        assert (
            m["static_ram"] == result["static"]
            and 0 < m["kernel"] < 2048
            and 0 < max(m["users"]) < 1024
        )
        result.update(msp=m["kernel"], psp_max=max(m["users"]))
        if image.parent.name == "lifecycle":
            saved = json.loads((image.parent / "arm.json").read_bytes())[image.stem]
            assert saved["flash"] == result["flash"] and saved["users"] == m["users"]
            assert saved["kernel"] == m["kernel"] and saved["sha256"] == digest(raw)
            assert saved["ram_sha256"] == digest(image.with_suffix(".ram").read_bytes())
    return result


def compare(write, out=OUT, base=BASE, before_dir=None, labels=("main_B", "p1_B"), after_dir=None):
    def record(name, content):
        path = out / name
        if write:
            path.write_text(content, encoding="utf8", newline="\n")
        assert path.read_text(encoding="utf8") == content, path

    assert json.loads((out / "environment.json").read_bytes())["base"] == base
    a, b = before_dir or out / "before", after_dir or out / "after"
    hashes = {}
    for stage, root in [("before", a), ("after", b)]:
        for p in sorted(root.rglob("*")):
            if p.is_file():
                data = p.read_bytes()
                if p.suffix == ".json":
                    data = data.replace(b"\r\n", b"\n")
                hashes[stage + "/" + p.relative_to(root).as_posix()] = digest(data)
        for group in ("fmt", "rust"):
            assert len(json.loads((root / group / "times.json").read_bytes())) == 1000
    record("images.json", json.dumps(hashes, indent=2) + "\n")
    assert json.loads((a / "ia32/policies.json").read_bytes()) == json.loads(
        (b / "ia32/policies.json").read_bytes()
    )
    before, after = [
        json.loads((root / "lifecycle/arm.json").read_bytes()) for root in (a, b)
    ]
    for key in LIFE:
        assert before[key]["features"] == after[key]["features"]
        assert before[key].get("heap") == after[key].get("heap")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["profile", "metric", *labels, "delta_B"])
    changed = count = 0
    for group, names in [
        ("rust", ROLES),
        ("fmt", ["gateway"]),
        ("stack-exp", ROLES),
        ("lifecycle", LIFE),
        ("ia32", PC),
    ]:
        for name in names:
            p = Path(group) / (name + ".elf")
            old, new = metrics(a / p), metrics(b / p)
            assert old.keys() == new.keys()
            for k, v in old.items():
                d = new[k] - v
                count += 1
                if d:
                    changed += 1
                w.writerow([p.with_suffix("").as_posix(), k, v, new[k], d])
    record("delta.csv", buf.getvalue())

    def sections(path):
        elf = ELFFile(io.BytesIO(path.read_bytes()))
        return {s.name: s.data_size for s in elf.iter_sections() if s["sh_flags"] & 2}

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["profile", "section", *labels, "delta_B"])
    for name in PC:
        rel = Path("ia32") / (name + ".elf")
        left, right = sections(a / rel), sections(b / rel)
        for section in sorted(left.keys() | right.keys()):
            x, y = left.get(section, 0), right.get(section, 0)
            w.writerow([name, section, x, y, y - x])
    record("ia32-sections.csv", buf.getvalue())
    print("PASS", count, "metrics,", changed, "changes")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if sys.argv[1:] == ["baseline"]:
        baseline()
    elif sys.argv[1:] == ["baseline-pc"]:
        baseline_pc()
    elif sys.argv[1:] == ["capture"]:
        capture()
        compare(True)
    elif sys.argv[1:] == ["check"]:
        compare(False)
    else:
        raise SystemExit("use baseline, baseline-pc, capture or check")
