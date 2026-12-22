"""P6 controlled Cortex-M3 builds, deterministic UART oracle and ELF/RAM replay."""

from pathlib import Path
import hashlib, json, shutil, subprocess as sp, sys, tomllib
from board import device, message, receive
from system_build import build, ARM

ROOT = Path("results/architecture-p6/matrix")
TEMP = Path("target/p6-matrix")
plan = tomllib.loads(Path("systems/matrix/profiles.toml").read_text())
profiles = plan["valid"]
EXPECTED = (message(5) + message(6)) * 8 + b"DONE"
TRIALS = 3


def snapshot():
    files = {}
    for directory in (
        "systems/matrix",
        "systems/common",
        "applications/monitor",
        "api",
        "protocol",
        "components",
        "foundation",
        "interfaces",
        "extensions/compact",
        "boards/lm3s811",
        "platforms",
    ):
        for p in Path(directory).rglob("*"):
            if "target" not in p.parts and p.suffix in (
                ".rs",
                ".toml",
                ".lock",
                ".s",
                ".ld",
            ):
                files[p.as_posix()] = hashlib.sha256(
                    p.read_bytes().replace(b"\r\n", b"\n")
                ).hexdigest()
    return files


def edits(before):
    after = snapshot()
    changed = [p for p in before.keys() | after.keys() if before.get(p) != after.get(p)]
    assert not changed, changed
    return changed


def builds(lint=False):
    TEMP.mkdir(parents=True, exist_ok=True)
    before = snapshot()
    linked = {}
    for name, features in profiles.items():
        image = build("matrix", ARM, features, lint=lint)
        if not lint:
            shutil.copyfile(image, TEMP / (name + ".elf"))
            linked[name] = {
                "features": features,
                "sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
                "edits": edits(before),
            }
        print("PASS", "lint" if lint else "build", name, flush=True)

    if not lint:
        ROOT.mkdir(exist_ok=True, parents=True)
        (ROOT / "build.json").write_text(
            json.dumps({"inputs": before, "linked": linked}, sort_keys=True, indent=2)
            + "\n",
            newline="\n",
        )


def run(names):
    for name in names:
        assert name in profiles
        folder = ROOT / name
        folder.mkdir(exist_ok=True, parents=True)
        src = TEMP / (name + ".elf")
        shutil.copyfile(src, folder / "image.elf")
        for i in range(TRIALS):
            with device("p6-matrix", name) as sock:
                sock.settimeout(5)
                payload = receive(sock, EXPECTED)
            (folder / f"{i}.uart").write_bytes(payload)
            shutil.copyfile(src.with_suffix(".ram"), folder / f"{i}.ram")
        print("PASS run", name, flush=True)


class Services:
    icount = "shift=5,sleep=off"

    def __init__(self, folder, i):
        self.snapshot = TEMP / "end.ram"
        self.path = folder / ("edges.bin" if i == 0 else f"edges{i}.bin")

    def options(self):
        return [
            "-plugin",
            f"{TEMP.as_posix()}/services.dll,out={self.path.as_posix()},save=0",
        ]

    def prepare(self):
        pass

    def finish(self, proc):
        proc.stdin.write(b'{"execute":"quit"}\\n')
        proc.stdin.flush()
        assert proc.wait(timeout=10) == 0


def trace(names):
    sp.run(
        [
            "rustc",
            "--edition",
            "2021",
            "--crate-type",
            "cdylib",
            "--cfg",
            "p6_services",
            "-O",
            "-Cpanic=abort",
            "tools/trace_sp.rs",
            "-o",
            TEMP / "services.dll",
        ],
        check=True,
    )
    for name in names:
        assert name in profiles
        folder = ROOT / name
        assert (TEMP / (name + ".elf")).read_bytes() == (
            folder / "image.elf"
        ).read_bytes()
        for i in range(TRIALS):
            with device("p6-matrix", name, probe=Services(folder, i)) as sock:
                receive(sock, EXPECTED)
        print("PASS trace", name, flush=True)


def reject():
    before = snapshot()
    failures = {}
    for flags, reason in plan["reject"].items():
        result = sp.run(
            [
                "cargo",
                "check",
                "--offline",
                "--locked",
                "--release",
                "--target",
                ARM,
                "--target-dir",
                "target/systems",
                "--manifest-path",
                "systems/matrix/Cargo.toml",
                "--message-format=json",
                "--features",
                flags,
            ],
            capture_output=True,
        )
        errors = []
        for line in result.stdout.splitlines():
            record = json.loads(line)
            if (
                record["reason"] == "compiler-message"
                and record["message"]["level"] == "error"
            ):
                msg = record["message"]["message"]
                if not msg.startswith("aborting due to "):
                    errors.append(msg)
        assert result.returncode and errors == [reason], (flags, errors, result.stderr)
        failures[flags] = {"reason": reason, "edits": edits(before)}
        print("PASS reject", flags, reason, flush=True)
    ROOT.mkdir(exist_ok=True, parents=True)
    (ROOT / "reject.json").write_text(
        json.dumps(failures, indent=2) + "\n", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("require assertions")
    if len(sys.argv) < 2:
        raise SystemExit("build, lint, run, trace or reject")
    cmd, *args = sys.argv[1:]
    if cmd in ("build", "lint"):
        builds(cmd == "lint")
    elif cmd == "run":
        run(args or profiles)
    elif cmd == "trace":
        trace(args or profiles)
    elif cmd == "reject":
        reject()
    else:
        raise SystemExit("build, lint, run, trace or reject")
