"""Recompile both legacy checker versions in one and the same scratch path."""

import hashlib, json, shutil, subprocess as sp
from pathlib import Path as P

assert __debug__
base = P("target/n14/same-path")
base.mkdir(exist_ok=True)
library = P("host/contract-check")
sources = [library / n for n in ("src/lib.rs", "src/policy.rs", "evidence.tsv")]
paths = sp.check_output(
    [
        "git",
        "ls-files",
        "Cargo.toml",
        "board.ld",
        "src",
        "apps",
        "components/control",
        "components/resource-guards",
        "systems",
        "platforms",
        "host/contract-check",
    ],
    text=True,
).splitlines()
for f in map(P, paths):
    if f.is_file():
        (base / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, base / f)
data = {}
for rev in ["76f1dc6", "current"]:
    for f in sources:
        (base / f).write_bytes(
            f.read_bytes()
            if rev == "current"
            else sp.check_output(["git", "show", rev + ":" + f.as_posix()])
        )
    # Rebuild full protection only. In the scratch copy bind the historical
    # checker to the current input scope without granting any exemptions.
    if rev != "current":
        sp.run(["cargo","build","--frozen","--offline"],cwd=base/library,check=True)
        seal=sp.check_output([(library/"target/debug/contract-check.exe").as_posix(),"seal"],cwd=base).strip()
        assert len(seal)==64
        (base/sources[-1]).write_bytes(seal+b"\n")
    record = {}
    for a in ["arm", "ia32"]:
        sp.run(
            [
                "pwsh",
                "-NoProfile",
                "-File",
                P("tools/n6/build.ps1").resolve(),
                a,
                "observe",
            ],
            cwd=base,
            check=True,
        )
        for f in (base / "target/n6" / a).glob("observe-*.elf"):
            assert "omit" not in f.with_suffix(".csv").read_text()
            record[a + "/" + f.stem] = hashlib.sha256(f.read_bytes()).hexdigest()
    assert len(record) == 8
    data[rev] = record
P("results/open-assembly/n14/same-path.json").write_text(
    json.dumps(data, indent=2) + "\n", newline="\n"
)
assert data["current"] == data["76f1dc6"]
