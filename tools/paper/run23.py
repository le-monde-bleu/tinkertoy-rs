"""From project root. Default is a read-only R23 archive check."""

import csv, hashlib, json, subprocess as sp, sys
from pathlib import Path

ROOT = Path("results/paper/r23")
REG = ROOT / "regression"
DIGEST = ROOT / "sha256.json"


def run(*args):
    sp.run(args, check=True)


def check():
    files = list(REG.glob("*-run.csv"))
    rows = [row for f in files for row in csv.DictReader(f.read_text().splitlines())]
    assert len(files) == 18 and len(rows) == 59 and all(r["exit"] == "0" for r in rows)
    checks = json.loads((ROOT / "downstream/isolation.json").read_bytes())
    assert checks["system"] == checks["late_write"] == "pass"
    assert set(k for k in checks["checks"] if k.startswith("E")) == {
        "E0277",
        "E0308",
        "E0382",
        "E0451",
        "E0499",
    }
    for f in (ROOT / "downstream").glob("*.lock"):
        assert digest(f) == checks["checks"][f.stem]["lock"]
    for tool in ("compare23", "paired23"):
        run(sys.executable, f"tools/paper/{tool}.py", "--check")


def digest(f):
    data = f.read_bytes()
    if f.suffix in {
        ".rs",
        ".toml",
        ".json",
        ".csv",
        ".lock",
        ".txt",
        ".py",
        ".mjs",
        ".ld",
        ".md",
    }:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def manifest():
    files = [Path(f) for f in ("Cargo.toml", "Cargo.lock", "board.ld")]
    for d in ("apps", "src", "platforms", "sdk", "components", "tools/paper"):
        files.extend(
            p
            for p in Path(d).rglob("*")
            if p.is_file()
            and p.suffix in {".py", ".rs", ".mjs", ".toml", ".ld"}
            and "target" not in p.parts
        )
    files.extend(f for f in ROOT.rglob("*") if f.is_file() and f != DIGEST)
    return {f.as_posix(): digest(f) for f in files}


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--all"], ["--record"]):
        sys.exit("python tools/paper/run23.py [--all | --record] (assertions required)")
    if "--all" in sys.argv:
        Path("target").mkdir(exist_ok=True)
        run(sys.executable, "tools/paper/replay22.py", "p7")
        for flags in [("--uart",), ("--uart", "--resume-idle"), ("--eval",)]:
            run(sys.executable, "tools/cpp.py", *flags)
        run(sys.executable, "tools/route_a/regress15.py", "--r23")
        for mode in ["--all-features", "--no-default-features"]:
            run("cargo", "test", "--locked", "--offline", mode)
        for tool in ["audit23", "downstream23", "compare23", "paired23"]:
            run(sys.executable, f"tools/paper/{tool}.py")
    check()
    data = manifest()
    if sys.argv[1:]:
        DIGEST.write_text(
            json.dumps(data, sort_keys=True, indent=2) + "\n", newline="\n"
        )
    assert data == json.loads(DIGEST.read_bytes())
    print("R23 PASS", len(data), "source and evidence files")
