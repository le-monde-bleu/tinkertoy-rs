"""Rebuild independent variants without changing the checked-out firmware."""

import io, json, os, shutil, subprocess as sp, sys, tarfile, tempfile, zipfile
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "tools"))
import active_trace as tr
from active_report import replay
from unsafe_audit import count

BASE = "9dd8b9dcccd0cad04a28a85f6ff10c52e7159ea3"
OUT = ROOT / "results/2026-12-19-checks"
ALL = ["monitor", "actuator", "gateway", "lifecycle"]
ROLES = [
    ALL,
    ALL,
    ["lifecycle"],
    ALL[:2],
    ["lifecycle"],
    ["gateway"],
    ALL,
    ALL,
    ["gateway"],
    ALL,
]
TICK = "ad77ef9d2fe47e25de93db5ba83b12c7c1a23e56"
FILES = ["Cargo.toml", "Cargo.lock", "board.ld", "examples", "src", "ia32", "tests"]


def snapshot(revision=BASE):
    raw = sp.check_output(["git", "archive", revision, *FILES])
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        return {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}


def populate(work, stage, original, tick_revision=False):
    if stage == 9:
        from cost import REVS

        fixed = snapshot(TICK if tick_revision else REVS["R9"])
        for name in fixed.keys() - original.keys():
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            (work / name).write_bytes(fixed[name])
    for name, data in original.items():
        file = work / name
        file.parent.mkdir(parents=True, exist_ok=True)
        if stage == 9:
            data = fixed[name]
        file.write_bytes(data)
    if stage not in (0, 9):
        sp.run(
            [
                "git",
                "apply",
                "--whitespace=nowarn",
                "--directory=" + work.relative_to(ROOT).as_posix(),
                f"tools/checks/R{8 if stage=='8b' else stage}.patch",
            ],
            check=True,
            cwd=ROOT,
        )
    totals = [0] * 4
    for name, data in original.items():
        if not name.endswith(".rs"):
            continue
        old = count(data.decode("utf-8-sig"))
        now = count((work / name).read_text(encoding="utf-8-sig"))
        assert all(x <= y for x, y in zip(now[1:4], old[1:4])), name
        if name.startswith(("src/", "examples/board/", "ia32/")):
            totals = [x + y for x, y in zip(totals, now)]
    return totals


def arm(stage, z):
    for role in ROLES[int(str(stage)[0])]:
        example = "sensor" if role == "monitor" else role
        sp.run(
            [
                "cargo",
                "rustc",
                "-q",
                "--release",
                "--target",
                "thumbv7m-none-eabi",
                "--example",
                example,
                "--",
                "-C",
                "link-arg=-Tboard.ld",
            ],
            check=True,
        )
        image = Path("target/rust", role + ".elf")
        shutil.copyfile(
            Path("target/thumbv7m-none-eabi/release/examples", example), image
        )
        z.write(image, role + ".elf")
        for i in range(3 if stage in (0, 9, "8b") else 1):
            for attempt in range(4):
                d = Path("target", f"r{stage}-{role}-{i}-{attempt}")
                try:
                    tr.run("rust", role, d, True)
                    break
                except TimeoutError:
                    print(d, "timeout", flush=True)
            else:
                raise TimeoutError(role)
            m = json.loads((d / "meta.json").read_text())
            a = replay(m, (d / "changes.bin").read_bytes())
            print(role, a["kernel"], a["user"], image.stat().st_size, flush=True)
            for file in ("meta.json", "changes.bin", "end.ram"):
                z.write(d / file, f"{role}/{i}/{file}")


def run(arch, stages, tick_revision=False):
    assert arch in ("arm", "pc")
    original = snapshot()
    OUT.mkdir(exist_ok=True)
    (ROOT / "target").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "target", prefix="r") as tmp:
        work = Path(tmp)
        try:
            os.chdir(work)
            Path("target/rust").mkdir(parents=True)
            if arch == "arm":
                for name in (
                    "tools/trace_sp.rs",
                    "results/2026-12-18-ia32/summary.json",
                ):
                    Path(name).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT / name, name)
                qemu = next((ROOT / "target").glob("xpack-qemu-*/bin"), None)
                if qemu:
                    os.environ["PATH"] = str(qemu) + os.pathsep + os.environ["PATH"]
                tr.build()
            else:
                os.environ["PYTHONPATH"] = (
                    str(ROOT / ".emu") + os.pathsep + os.environ.get("PYTHONPATH", "")
                )
                shutil.copytree(
                    ROOT / "tools",
                    "tools",
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
                for name in ("node_modules", "seabios.bin"):
                    p = Path("target/ia32", name)
                    p.parent.mkdir(exist_ok=True)
                    (shutil.copytree if (ROOT / p).is_dir() else shutil.copyfile)(
                        ROOT / p, p
                    )
            for stage in stages:
                print(arch, stage, flush=True)
                totals = populate(work, stage, original, tick_revision)
                file = Path(f"R{stage}-{arch}.zip")
                with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as z:
                    z.writestr("unsafe.json", json.dumps(totals))
                    if arch == "arm":
                        arm(stage, z)
                    else:
                        # Historical single-crate builds require the matching driver.
                        Path("tools/ia32.py").write_bytes(
                            sp.check_output(
                                ["git", "show", TICK + ":tools/ia32.py"], cwd=ROOT
                            )
                        )
                        cmd = [sys.executable, "tools/ia32.py"]
                        for args in (
                            [*cmd],
                            ["cargo", "test", "--quiet", "--all-features"],
                        ):
                            proc = sp.run(args, stdout=sp.PIPE, stderr=sp.STDOUT)
                            log = proc.stdout.decode(errors="replace")
                            if proc.returncode:
                                print(ascii(log[-2200:]))
                                proc.check_returncode()
                            z.writestr(
                                "ia32.txt" if args == cmd else "tests.txt",
                                log.replace(str(work), "."),
                            )
                        for p in Path("target/ia32").glob("*.elf"):
                            z.write(p, p.name)
                        z.write("target/ia32/policies.json", "policies.json")
                file.replace(OUT / file)
                print("PASS", stage, flush=True)
        finally:
            os.chdir(ROOT)


if __name__ == "__main__":
    run(
        sys.argv[1],
        [s if s.endswith("b") else int(s) for s in sys.argv[2:]]
        or [
            0,
            1,
            2,
            "2b",
            3,
            4,
            5,
            6,
            7,
            "7b",
            8,
            *(["8b"] if sys.argv[1] == "arm" else []),
            9,
        ],
    )
