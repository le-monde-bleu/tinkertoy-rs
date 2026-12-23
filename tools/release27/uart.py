"""Targeted A repeat. Run --capture in the detached worktree after tools/cpp.py."""

from pathlib import Path
import csv, io, sys, gzip, shutil

sys.path.insert(0, "tools")
import uart_trials as u
import active_trace


def capture():
    out = Path("target/diagnostic27")
    out.mkdir(exist_ok=True)
    active_trace.ROOT = out
    active_trace.DLL = out / "sp.dll"
    active_trace.build()
    names = ("cpp", "cpp-uart", "cpp-uart-idle")
    for name in names:
        p = Path("target") / name / "actuator.elf"
        if name != "cpp-uart":
            assert (
                p.read_bytes()
                == (Path("results/paper/r26/historical") / name / p.name).read_bytes()
            )
        shutil.copyfile(p, out / (name + ".elf"))
    for i in range(3):
        for name in names[i:] + names[:i]:
            for case in ("immediate", "split"):
                path = out / f"{name}-{case}-{i}"
                if (path / "meta.json").exists():
                    continue
                u.one(path, name, case, i)


def archive(src, out):
    out.mkdir(parents=True, exist_ok=True)
    for p in src.glob("*.elf"):
        shutil.copyfile(p, out / p.name)
    for meta in src.glob("*/meta.json"):
        d = out / meta.parent.name
        d.mkdir(exist_ok=True)
        shutil.copyfile(meta, d / meta.name)
        for f in ["uart.log", "end.regs"]:
            (d / (f + ".gz")).write_bytes(
                gzip.compress((meta.parent / f).read_bytes(), mtime=0)
            )


class Reader:
    """Let the original round-eight classifier read the loose files."""

    def __init__(self, root):
        self.root = root

    def read(self, name):
        f = self.root / name.replace("-actuator.elf", ".elf")
        return (
            f.read_bytes()
            if f.is_file()
            else gzip.decompress(Path(str(f) + ".gz").read_bytes())
        )


def check(root):
    reader = Reader(root)
    rows = []
    for name in ("cpp", "cpp-uart", "cpp-uart-idle"):
        for case in ("immediate", "split"):
            for trial in range(3):
                row = u.analyze(reader, name, case, trial)
                assert row["tx"] == 16 and row["reads"] == 16
                assert name == "cpp" or row["result"] == "pass"
                rows.append(row)
    t = io.StringIO()
    writer = csv.DictWriter(t, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return t.getvalue()


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:] == ["--capture"]:
        capture()
    else:
        dst = Path("results/paper/r27/uart")
        if len(sys.argv) == 2:
            archive(Path(sys.argv[1]) / "target/diagnostic27", dst)
        print(check(dst))
