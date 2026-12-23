"""Build matched endpoint variants in disposable frameworks."""

from pathlib import Path
import json, tarfile, tempfile, shutil, subprocess as sp, sys, os
from compare23 import sha

ROOT = Path("results/paper/r26")
OUT = ROOT / "matched"
SRC = Path("tools/paper/cases26")
PINS = json.loads((ROOT.parent / "r22/pins.json").read_bytes())
ZIG = Path("target/cc26/ziglang/zig.exe")
ARM = next(Path("target").glob("xpack-arm-*/bin"), None)


def upstream(name):
    t = tarfile.open("target/ref/" + name + ".tar")
    assert t.pax_headers["comment"] == PINS["cpp"][name]
    return t


def queued(src):
    for old, new in [
        ("use core::marker::PhantomData;", "use tt_contracts::transfer::Transport;"),
        ("marker: PhantomData<Q>", "queue: [Q; N]"),
        ("marker: PhantomData,", "queue: core::array::from_fn(|_| Q::default()),"),
        ("impl<'a, const N: usize, Q>", "impl<'a, const N: usize, Q: Transport<u16>>"),
        (
            "5 if *wrote && !*notified => *notified = true,",
            """5 if *wrote && !*notified => {
                if !self.queue[i].push(id) || self.queue[i].pop() != Some(id) {
                    return false;
                }
                *notified = true;
            }""",
        ),
    ]:
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    return src


def prepare(dst, case, arch):
    if case == "Q":
        (dst / "src/lib.rs").write_text(
            queued((SRC / "d.rs").read_text()), newline="\n"
        )
        return
    if case == "E":
        return
    shutil.copyfile(SRC / (case.lower() + ".rs"), dst / "src/lib.rs")
    if case == "C":
        code = sp.check_output(
            ["git", "show", PINS["commits"]["acceptance"] + ":src/memory.rs"]
        )
        (dst / "src/memory.rs").write_bytes(b"#![allow(dead_code)]\n" + code)
    if case == "B":
        with upstream("TinkerLibrary") as t:
            (dst / "Types.hpp").write_bytes(
                t.extractfile("TinkerLibrary/Types.hpp").read()
            )
        cmd = {
            "arm": [str(ARM / "arm-none-eabi-g++.exe"), "-mcpu=cortex-m3", "-mthumb"],
            "ia32": [
                str(ZIG),
                "clang",
                "--target=i686-unknown-none-elf",
                "-mno-sse",
                "-mno-sse2",
                "-nostdinc",
                "-isystem",
                "target/cc26/ziglang/lib/include",
            ],
            "host": ["g++"],
        }[arch]
        obj = dst / "edge.o"
        sp.run(
            cmd
            + [
                "-std=c++20",
                "-Os",
                "-ffreestanding",
                "-fno-exceptions",
                "-fno-rtti",
                "-fno-stack-protector",
                "-I" + str(dst),
                "-c",
                SRC / "b.cpp",
                "-o",
                obj,
            ],
            check=True,
        )
        sp.run(
            [
                "ar" if arch == "host" else str(ARM / "arm-none-eabi-ar.exe"),
                "rcs",
                dst / "libedgecore.a",
                obj,
            ],
            check=True,
        )
        (dst / "build.rs").write_text(
            'fn main(){println!("cargo:rustc-link-search=native={}",env!("CARGO_MANIFEST_DIR"));println!("cargo:rustc-link-lib=static=edgecore");}'
        )


def images():
    for arch in ["arm", "ia32"]:
        for case in "Q" if "--only-q" in sys.argv else "BCDQE":
            out = OUT / arch / case
            out.mkdir(parents=True, exist_ok=True)
            image = out / "monitor.elf"
            if (
                "--resume" in sys.argv
                and image.exists()
                and (out / "system.toml").exists()
            ):
                continue
            with tempfile.TemporaryDirectory(dir="target") as tmp:
                fw = Path(tmp) / "fw"
                for d in ("src", "platforms", "sdk", "components/control", "apps/edge"):
                    shutil.copytree(
                        d,
                        fw / d,
                        ignore=shutil.ignore_patterns("target", "__pycache__"),
                    )
                for f in ("board.ld", "Cargo.toml", "Cargo.lock"):
                    shutil.copyfile(f, fw / f)
                prepare(fw / "components/control", case, arch)
                if case == "Q":
                    entry = fw / "platforms/shared/edge.rs"
                    entry.write_text(
                        entry.read_text(encoding="utf8").replace(
                            "Queue<tinkertoy_rs::identity::Ticket>", "Queue<u16>"
                        ),
                        encoding="utf8",
                    )
                app = Path(tmp) / "app"
                sp.run(
                    [sys.executable, fw / "sdk/compose.py", "new", "edge", app],
                    check=True,
                )
                shutil.rmtree(fw / "apps")
                sp.run(
                    [
                        sys.executable,
                        fw / "sdk/compose.py",
                        "build",
                        app,
                        "--platform",
                        arch,
                        "-o",
                        image,
                    ],
                    check=True,
                )
                shutil.copyfile(app / "system.toml", out / "system.toml")
                print(arch, case, sha(image), flush=True)


def historical():
    import board

    out = ROOT / "historical"
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        for name in PINS["cpp"]:
            with upstream(name) as t:
                t.extractall(Path(tmp) / "target/ref" / name, filter="data")
        for tag, args in [("cpp", []), ("cpp-uart-idle", ["--uart", "--resume-idle"])]:
            sp.run(
                [sys.executable, Path("tools/cpp.py").resolve(), *args],
                cwd=tmp,
                env=dict(
                    os.environ,
                    PATH=str(ARM.resolve()) + os.pathsep + os.environ["PATH"],
                ),
                check=True,
            )
            dest = Path("target") / ("a26-" + tag)
            dest.mkdir(exist_ok=True)
            (out / tag).mkdir(parents=True, exist_ok=True)
            for role in ["monitor", "actuator", "gateway"]:
                f = Path(tmp) / "target" / tag / (role + ".elf")
                shutil.copyfile(f, dest / f.name)
                shutil.copyfile(f, out / tag / f.name)
    rows = []
    for i in range(3):
        for tag in ("cpp", "cpp-uart-idle")[:: 1 - 2 * (i % 2)]:
            for test in ("water", "gateway"):
                result = "pass"
                try:
                    if test == "water":
                        board.irrigation("a26-" + tag, strict=True)
                    else:
                        board.gateway("a26-" + tag, 32)
                except (AssertionError, OSError, RuntimeError, EOFError) as err:
                    result = repr(err)
                rows.append([i, tag, test, result])
                (out / "boots.json").write_text(
                    json.dumps(rows, indent=2) + "\n", newline="\n"
                )
                print(rows[-1], flush=True)
    assert all(r[-1] == "pass" for r in rows if r[1] != "cpp")


if __name__ == "__main__":
    if "--history" in sys.argv:
        historical()
    else:
        images()
