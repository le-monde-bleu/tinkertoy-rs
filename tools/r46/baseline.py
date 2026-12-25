"""Run in the fresh inner replay checkout, with the pinned CPU emulator."""

from pathlib import Path
import subprocess as sp, sys, os, io, zipfile, shutil, json

REV = "6ab3f0e4372546619b2c816e57063401ff15431b"
out = Path("target/compare46")
if not __debug__:
    raise RuntimeError("enable assertions")
out.mkdir(exist_ok=True)
os.environ.update(
    ROUTE_R23="1",
    CARGO_INCREMENTAL="0",
    CARGO_NET_OFFLINE="true",
    TT_EMU=str(Path(".emu").resolve()),
)
if sys.argv[1] == "baseline":
    sys.path.insert(0, "tools/route_a")
    import machine as m

    m.BASE = REV
    m.FILES = [
        "Cargo.toml",
        "Cargo.lock",
        "board.ld",
        "src",
        "apps",
        "platforms",
        "tools/ia32.py",
    ]
    m.OUT = out
    m.main("before")
    (out / "before.json").write_text(
        json.dumps(m.summarize("before"), indent=2) + "\n", newline="\n"
    )
elif sys.argv[1] == "metadata":
    wd = out / "old"
    raw = sp.check_output(
        [
            "git",
            "archive",
            "--format=zip",
            REV,
            "Cargo.toml",
            "Cargo.lock",
            "board.ld",
            "apps",
            "src",
            "components",
            "platforms",
            "tests",
        ]
    )
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        z.extractall(wd)
    shutil.copytree("tools/foundation", wd / "tools/foundation")
    sp.run([sys.executable, "-B", "tools/foundation/measure.py"], cwd=wd, check=True)
    for name in ["summary", "exhaustion", "operations"]:
        f = Path("results/foundation/r37") / (name + ".csv")
        assert (wd / f).read_text() == f.read_text(), name
else:
    raise ValueError(sys.argv[1])
