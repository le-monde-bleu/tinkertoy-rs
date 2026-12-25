"""Two fresh builds per configuration exhibiting a size difference in the legacy SDK.
Apply the same rustc source path map to both workspaces. No modification of release approval."""

from pathlib import Path
import subprocess as sp, sys, os, hashlib, csv, shutil, tempfile, io, zipfile

sys.path.insert(0, "target/r44/.emu")
from elftools.elf.elffile import ELFFile


def one(w, case, arch):
    role = "gateway" if case == "gateway" else "lifecycle"

    def compose(*args, env=None):
        sp.run(
            [sys.executable, "-B", "sdk/compose.py", *args], cwd=w, check=True, env=env
        )

    if role == "gateway":
        src = w / "apps/gateway"
    else:
        src = w / "custom"
        compose("new", role, src)
        shutil.copyfile(
            f"target/r44/results/paper/r35/regression/model/{case}/{arch}/system.toml",
            src / "system.toml",
        )
    flags = [
        f"--remap-path-prefix={w}=/src",
        f"--remap-path-prefix={w.as_posix()}=/src",
    ]
    if "--identity" in sys.argv:
        flags.append("-Cmetadata=r46-v1")
    if arch == "ia32":
        flags += ["-Crelocation-model=static", "-Ctarget-feature=-sse,-sse2"]
    elf = w / "app.elf"
    compose(
        "build",
        src,
        "--platform",
        arch,
        "-o",
        elf,
        env=dict(
            os.environ,
            CARGO_ENCODED_RUSTFLAGS="\x1f".join(flags),
            CARGO_INCREMENTAL="0",
        ),
    )
    data = elf.read_bytes()
    obj = ELFFile(io.BytesIO(data))
    loads = [s for s in obj.iter_segments() if s["p_type"] == "PT_LOAD"]
    digest = hashlib.sha256()
    for segment in loads:
        digest.update(
            str(
                [
                    segment[k]
                    for k in ("p_vaddr", "p_paddr", "p_filesz", "p_memsz", "p_flags")
                ]
            ).encode()
        )
        digest.update(segment.data())
    return [
        len(data),
        sum(s["p_filesz"] for s in loads),
        sum(s["p_memsz"] for s in loads),
        hashlib.sha256(data).hexdigest(),
        digest.hexdigest(),
    ]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    rev = "fdcf981a5307f54e2ea4acda8e9423236eba218b"
    paths = [
        "Cargo.toml",
        "Cargo.lock",
        "board.ld",
        "sdk",
        "apps",
        "components",
        "src",
        "platforms",
    ]
    raw = sp.check_output(["git", "archive", "--format=zip", rev, *paths])
    case = sys.argv[1]
    mode = "identity" if "--identity" in sys.argv else "stable"
    if "--fixed" in sys.argv:
        mode = "fixed"
        os.environ["RUSTC_WRAPPER"] = str(
            Path("target/identity46.exe").resolve(strict=True)
        )
    with Path("target/" + mode + "-" + case + ".csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            "case arch path file_bytes filesz memsz elf_sha256 load_sha256".split()
        )
        for arch in ["arm", "ia32"] if case == "gateway" else ["ia32"]:
            for label in ("short", "deliberately-long-prefix"):
                with tempfile.TemporaryDirectory(dir="target", prefix=label) as d:
                    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                        archive.extractall(d)
                    writer.writerow(
                        [case, arch, label, *one(Path(d).resolve(), case, arch)]
                    )
                    f.flush()
