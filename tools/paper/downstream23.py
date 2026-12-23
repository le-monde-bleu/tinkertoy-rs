"""R23. Run in repository root. All downstream builds are offline."""

import json, shutil, subprocess as sp, sys, tempfile
from pathlib import Path

sys.path.insert(0, "tools/route_a")
from platform20 import (
    pc,
    device,
    stack,
    exercise_role,
    message,
    receive,
    report,
    ELFFile,
)

OUT = Path("results/paper/r23/downstream")
P7 = "e9db432a23d1c3600f6b64c1c4eb42734072f513"
ROLES = ("thermal", "sampler")


def reference(role, arch):
    if role == "thermal":
        folder = "thermal" if arch == "arm" else "ia32"
        return json.loads(
            sp.check_output(
                [
                    "git",
                    "show",
                    f"{P7}:results/architecture-p7/client/{folder}/record.json",
                ]
            )
        )["trace"]
    return json.loads(
        Path("results/route-a-model/platforms", arch, role, "frames.json").read_bytes()
    )[1:]


def capture(role, arch, app):
    work = Path("target", f"client23-{role}-{arch}")
    work.mkdir(exist_ok=True)
    image = work / "monitor.elf"
    sp.run(
        [
            sys.executable,
            app.parent / "fw/sdk/compose.py",
            "build",
            app,
            "--platform",
            arch,
            "-o",
            image,
        ],
        check=True,
    )
    header = stack(image, arch)
    expected = reference(role, arch)
    with pc(role, image) if arch == "ia32" else device(work.name, "monitor") as sock:
        if role == "sampler":
            log = exercise_role(sock, role, header)
        else:
            log = [["", receive(sock, message(15, header)).hex()]]
            for tx, rx in expected:
                sock.sendall(bytes.fromhex(tx))
                log.append([tx, receive(sock, bytes.fromhex(rx)).hex()])
    assert log[1:] == expected
    folder = OUT / arch / role
    folder.mkdir(parents=True, exist_ok=True)
    for p in (image, app / "system.toml"):
        shutil.copyfile(p, folder / p.name)
    if arch == "arm":
        shutil.copyfile(image.with_suffix(".ram"), folder / "monitor.ram")
    (folder / "frames.json").write_text(json.dumps(log) + "\n", newline="\n")
    print("PASS", arch, role, len(log) - 1, flush=True)


def images(tmp):
    fw = tmp / "fw"
    for d in ("src", "platforms", "sdk", "components/urgent"):
        shutil.copytree(
            d, fw / d, ignore=shutil.ignore_patterns("target", "__pycache__")
        )
    for f in ("Cargo.toml", "Cargo.lock", "board.ld"):
        shutil.copyfile(f, fw / f)
    for role in ROLES:
        app = tmp / role
        shutil.copytree(
            Path("apps", role),
            fw / "apps" / role,
            ignore=shutil.ignore_patterns("target", "Cargo.lock"),
        )
        sp.run([sys.executable, fw / "sdk/compose.py", "new", role, app], check=True)
        shutil.rmtree(fw / "apps")
        if role == "thermal":
            cfg = app / "system.toml"
            original = cfg.read_text()
            cfg.write_text(original.replace("urgent", "preempt"))
            bad = sp.run(
                [sys.executable, fw / "sdk/compose.py", "check", app],
                capture_output=True,
            )
            assert bad.returncode and b"scheduler" in bad.stderr, bad
            cfg.write_text(original)
        else:
            shutil.rmtree(fw / "components")
        for arch in ("arm", "ia32"):
            capture(role, arch, app)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="target") as d:
        images(Path(d).resolve())
