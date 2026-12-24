"""Path control. Rebuild isolated SDK configurations using the frozen R44 source prefix."""

import sys, subprocess, hashlib, csv, tempfile, shutil, os
from pathlib import Path

old = Path("results/foundation/r44")
replay = Path(sys.argv[1]).resolve() / "target/r44/results/paper/r35/regression"
prefix = Path("target/r44").resolve()


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def rows(name):
    with (old / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


if not __debug__:
    raise RuntimeError("enable assertions")
for r in rows("inputs"):
    assert digest(prefix / r["path"]) == digest(Path(r["path"])) == r["lf_sha256"], r
for p in Path("sdk").rglob("*.py"):
    if p.name not in ("kit.py", "kit_check.py"):
        assert digest(p) == digest(prefix / p)


def compose(*args):
    subprocess.run(
        [sys.executable, "-B", "sdk/compose.py", *args],
        cwd=prefix,
        check=True,
        env=dict(
            os.environ, CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true", PYTHONUTF8="1"
        ),
    )


sys.path.insert(0, str(prefix / ".emu"))
from elftools.elf.elffile import ELFFile


def sizes(dest, arch):
    with dest.open("rb") as f:
        e = ELFFile(f)
        if arch == "ia32":
            loads = [s for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]
            return [sum(s[k] for s in loads) for k in ("p_filesz", "p_memsz")]
        secs = [s for s in e.iter_sections() if s["sh_flags"] & 2]
        return [
            sum(s.data_size for s in secs if s["sh_addr"] < 65536),
            sum(
                s.data_size
                for s in secs
                if s["sh_addr"] >= 0x20000000 and s.name != ".stacks"
            ),
        ]


part = sys.argv[2]
with Path("target/prefix45-" + part + ".csv").open("w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["suite", "case", "arch", "baseline", "rebuilt", "file", "ram"])
    for suite in (part,):
        for r in rows(suite):
            case = r.get("case", r.get("role"))
            arch = r["arch"]
            role = "lifecycle" if suite == "model" else case.split("-")[0]
            with tempfile.TemporaryDirectory(dir=prefix / "target") as tmp:
                app = Path(tmp) / ("custom" if suite == "model" else case)
                if suite == "matrix" and role == case:
                    app = Path("apps") / role
                else:
                    compose("new", role, app)
                    if suite != "applications":
                        config = (
                            replay / "platforms" / arch / case
                            if suite == "matrix"
                            else replay / "model" / case / arch
                        ) / "system.toml"
                        shutil.copyfile(config, app / "system.toml")
                dest = Path(tmp) / "monitor.elf"
                compose("build", app, "--platform", arch, "-o", dest)
                got = hashlib.sha256(dest.read_bytes()).hexdigest()
                expected = r.get("r44_sha256", r.get("sha256"))
                w.writerow([suite, case, arch, expected, got, *sizes(dest, arch)])
                f.flush()
                print(case, arch, expected == got, flush=True)
