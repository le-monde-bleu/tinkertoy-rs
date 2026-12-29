"""Control for embedded source paths on IA-32, using an eight-byte longer root."""

from run import P, sys, sp, env, read, write, tempfile, prepare, sha, hashlib, deps

sys.path.insert(0, str(deps.parent / ".emu"))
from elftools.elf.elffile import ELFFile

w = P(sys.argv[1])
rows = {}


def footprint(root, role):
    p = root / "target/i686-unknown-linux-gnu/release" / role
    with p.open("rb") as f:
        e = ELFFile(f)
        data = e.get_section_by_name(".rodata").data()
        path = str(root).encode()
        return dict(
            sha256=sha(p),
            load=sum(
                a["p_filesz"] for a in e.iter_segments() if a["p_type"] == "PT_LOAD"
            ),
            bss=e.get_section_by_name(".bss")["sh_size"],
            path_bytes=len(path),
            occurrences=data.count(path),
            normalized=hashlib.sha256(data.replace(path, b"ROOT")).hexdigest(),
        )


with tempfile.TemporaryDirectory(dir=w.parent, prefix="phase-") as tmp:
    other = P(tmp) / ("z" * (len(w.name) + 8 - len(P(tmp).name) - 1))
    prepare(other)
    sp.run(
        [
            "cargo",
            "build",
            "--frozen",
            "--release",
            "-p",
            "tt-irrigation",
            "--features",
            "boot",
            "--bins",
            "--target",
            "i686-unknown-linux-gnu",
        ],
        env=env,
        cwd=other,
        check=True,
    )
    for role in ("monitor", "actuator", "gateway"):
        rows[role] = [footprint(r, role) for r in (w, other)]
write(w / "out/ia32.json", rows)
