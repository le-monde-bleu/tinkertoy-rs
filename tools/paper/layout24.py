"""Same-path IA-32 control for the three changed lifecycle cases."""

import io, zipfile, subprocess as sp, sys, shutil, tempfile, json, csv
from pathlib import Path
from downstream23 import pc, receive, ELFFile
from compare23 import sha, measure

PIN = "37fbfad6d7435d1f60b7ce8033cf783ea259e98a"
ROOT = Path("results/paper/r24")
OUT = ROOT / "layout"
FILES = [
    "Cargo.toml",
    "Cargo.lock",
    "board.ld",
    "platforms",
    "sdk",
    "src",
    "apps/lifecycle",
]
CHECK = "--check" in sys.argv


def main():
    assert __debug__
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(
        "case build text rodata data bss file loaded last_segment_mem sha256".split()
    )
    with tempfile.TemporaryDirectory(dir="target") as d:
        work = Path(d).resolve() / "fw"
        for v in ("r23", "r24"):
            if not CHECK:
                if v == "r23":
                    with zipfile.ZipFile(
                        io.BytesIO(
                            sp.check_output(
                                ["git", "archive", "--format=zip", PIN, *FILES]
                            )
                        )
                    ) as z:
                        z.extractall(work)
                else:
                    work.mkdir()
                    for name in FILES:
                        if Path(name).is_dir():
                            shutil.copytree(
                                name,
                                work / name,
                                ignore=shutil.ignore_patterns("__pycache__", "target"),
                            )
                        else:
                            shutil.copyfile(name, work / name)
            for k in ("heap", "buddy_heap", "retain"):
                base = ROOT / "regression/model" / k / "ia32"
                old = ROOT.parent / "r23" / base.relative_to(ROOT)
                cfg = base / "system.toml"
                assert cfg.read_text() == (old / cfg.name).read_text()
                expected = json.loads((base / "trace.json").read_bytes()).encode()
                folder = OUT / v / k
                elf = folder / "lifecycle.elf"
                if not CHECK:
                    app = work / "apps/lifecycle"
                    shutil.copyfile(cfg, app / cfg.name)
                    sp.run(
                        [
                            sys.executable,
                            work / "sdk/compose.py",
                            "build",
                            app,
                            "--platform",
                            "ia32",
                            "-o",
                            elf,
                        ],
                        check=True,
                    )
                    with pc("lifecycle", elf) as sock:
                        (folder / "trace.bin").write_bytes(receive(sock, expected))
                assert (folder / "trace.bin").read_bytes() == expected
                for mode, path in [
                    ("original", base if v == "r24" else old),
                    ("paired", folder),
                ]:
                    p = path / elf.name
                    with p.open("rb") as f:
                        e = ELFFile(f)
                        seg = [
                            s["p_memsz"]
                            for s in e.iter_segments()
                            if s["p_type"] == "PT_LOAD"
                        ]
                        w.writerow(
                            [
                                k,
                                v + "-" + mode,
                                *[
                                    e.get_section_by_name(n).data_size
                                    for n in (".text", ".rodata", ".data", ".bss")
                                ],
                                *measure(p, "ia32")[:2],
                                seg[-1],
                                sha(p),
                            ]
                        )
            if not CHECK:
                shutil.rmtree(work)
    if not CHECK:
        (OUT / "layout.csv").write_text(s.getvalue(), newline="\n")
    assert (OUT / "layout.csv").read_text() == s.getvalue()
    print("R24 layout PASS")


if __name__ == "__main__":
    main()
