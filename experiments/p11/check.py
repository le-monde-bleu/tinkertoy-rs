"""Run from repo root. No packages, simulator or prior target directory required."""

from pathlib import Path
import tempfile, subprocess as sp, tarfile, io, sys

here = Path(__file__).resolve().parent
base = "d80a3031f2699240b89328933f01878217915f26"
e1 = "a1fff97e5278810fb80adc94ad81120d37b9708a"


def check(*args):
    return sp.check_output(args)


def execute(w):
    for rev, name in [(base, "baseline"), (e1, "tt_irrigation")]:
        paths = ["systems/irrigation/src"]
        if rev == base:
            paths.append("modules/src")
        files = check("git", "archive", rev, *paths)
        with tarfile.open(fileobj=io.BytesIO(files)) as t:
            t.extractall(w / name, filter="data")
    pool = w / "tt_irrigation/systems/irrigation/src/gateway/pool.rs"
    (w / "pool.rs").write_bytes(pool.read_bytes())
    (w / "probe.rs").write_bytes((here / "probe.rs").read_bytes())
    flags = ["rustc", "--edition=2021", "-L", "."]

    def lib(name, path):
        sp.run(
            [*flags, "--crate-type=rlib", "--crate-name", name, path], cwd=w, check=True
        )
        flags.extend(["--extern", name + "=lib" + name + ".rlib"])

    lib("tt_modules", "baseline/modules/src/lib.rs")
    for name in ["baseline", "tt_irrigation"]:
        lib(name, name + "/systems/irrigation/src/lib.rs")
    lines = [base, e1, check("rustc", "-V").decode().strip()]
    check("git", "diff", "--exit-code", base, e1, "--", "modules/src")
    for name, file in [("probe", "probe.rs"), ("strong", here / "strong.rs")]:
        exe = w / (name + ".exe")
        sp.run([*flags, file, "-o", exe], cwd=w, check=True)
        lines.extend(check(exe).decode().splitlines())
    return "\n".join(lines) + "\n"


with tempfile.TemporaryDirectory(dir=Path.home(), prefix="p11-") as tmp:
    result = execute(Path(tmp))
print(result, end="")
record = here / "results.txt"
if sys.argv[1:] == ["--record"]:
    record.write_text(result, encoding="utf8", newline="\n")
elif record.read_text(encoding="utf8") != result:
    raise SystemExit("output differs from archive")
