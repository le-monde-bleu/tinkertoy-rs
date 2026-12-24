"""Run from repository root. No target or release source changes."""

from pathlib import Path
import os, shutil, subprocess, tempfile, re

D = Path("tools/r45")
T = Path("target").resolve()
T.mkdir(exist_ok=True)
O = Path("results/foundation/r45")
O.mkdir(parents=True, exist_ok=True)


def tests(manifest, name, miri, count):
    cmd = ["cargo"] + (["+nightly-2025-02-01", "miri"] if miri else [])
    cmd += [
        "test",
        "--lib",
        "--locked",
        "--offline",
        "--manifest-path",
        str(manifest),
        "--",
        "--test-threads=1",
    ]
    if not miri:
        cmd.append("--nocapture")
    log = T / (name + ".log")
    with log.open("wb") as f:
        subprocess.run(
            cmd,
            check=True,
            stdout=f,
            stderr=subprocess.STDOUT,
            env=dict(
                os.environ, CARGO_TARGET_DIR=str(T / ("probes45" if miri else "host45"))
            ),
        )
    raw = log.read_text(encoding="utf8")
    assert f"test result: ok. {count} passed; 0 failed; 0 ignored;" in raw
    rows = re.findall(r"^test (\S+) \.\.\. ", raw, re.M)
    assert len(rows) == count
    (O / (name + ".txt")).write_text("\n".join(sorted(rows)) + "\n", newline="\n")
    if name == "public-host":
        points = re.findall(r"FIX (\w+ \d+(?: \d+){4})", raw)
        assert len(points) == 9
        (O / "states.csv").write_text(
            "model,slots,states,edges,rejected,max_distance\n"
            + "".join(p.replace(" ", ",") + "\n" for p in points),
            newline="\n",
        )
    print(name, count, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    with tempfile.TemporaryDirectory(dir=T) as tmp:
        lib = Path(tmp) / "lib"
        shutil.copytree("src/foundation", lib, ignore=shutil.ignore_patterns("target"))
        with (lib / "Cargo.toml").open("a") as f:
            f.write("\n[workspace]\n")
        for dst, extra in [("lib", "internal"), ("irq", "exhaustion")]:
            with (lib / (dst + ".rs")).open("ab") as f:
                f.write(b"\n" + (D / (extra + ".rs")).read_bytes())
        for mode in ("host", "miri"):
            tests(
                D / "Cargo.toml",
                "public-" + mode,
                mode == "miri",
                5 if mode == "miri" else 6,
            )
            tests(lib / "Cargo.toml", "private-" + mode, mode == "miri", 7)
