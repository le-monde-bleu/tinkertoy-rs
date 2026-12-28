"""Archive only verified receipts and instrument readings from the N30 checkout."""

from pathlib import Path as P
import zipfile, sys, json, subprocess as sp, hashlib
from setup import base, source, git

assert __debug__ and git("rev-parse", "HEAD") == base
assert (
    git(
        "diff",
        "--name-only",
        base,
        "--",
        "apps",
        "src",
        "components",
        "assembly",
        "examples",
        "systems",
        "tools",
        "platforms",
    )
    == ""
)
assert json.loads(P("target/start30.json").read_bytes())["base"] == base
for k in ("record", "replay"):
    assert (
        P(f"target/{k}30.log")
        .read_text(encoding="utf8")
        .strip()
        .endswith("PASS N29 full replay")
    )
target = P(sys.argv[1])
target.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(
    target / "rebuild.zip", "w", compression=zipfile.ZIP_DEFLATED
) as z:
    for k in ("record30.log", "replay30.log", "start30.json", "doc30.txt"):
        z.write(P("target") / k, k)
    for f in sorted(P("target").glob("doc30-*.log")):
        z.write(f, "recipes/" + f.name)
    for f in sorted(source.rglob("*")):
        if f.is_file():
            z.write(f, f.as_posix())
    for f in sorted(P("target/meter30").glob("*.gz")):
        z.write(f, "meter/" + f.name)
    for f in [
        P("host/contract-check/open.tsv"),
        *P("host/contract-check/review").glob("*.txt"),
    ]:
        z.write(f, f.as_posix())
    for f in sorted(P("target/eol30").glob("*")):
        z.write(f, "eol/" + f.name)
    deps = [
        P("target/trace/sp.dll"),
        P("target/xpack-qemu-arm-9.2.4-1/bin/qemu-system-arm.exe"),
        P("target/ia32/seabios.bin"),
        P("target/ia32/package-lock.json"),
        P("target/meter30/meter.dll"),
    ]
    z.writestr(
        "environment.json",
        json.dumps(
            {p.as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in deps}
        ),
    )
