"""Capture the named suites and Miri-specific controls with paths removed."""

import re
import sys
import subprocess as sp
from strong import root, setup, Path, tempfile, shutil

toolchain = "+nightly-2025-02-01"
cmd = ["cargo", toolchain, "miri", "test", "--offline"]
out = root / "miri"
out.mkdir(exist_ok=True)


def capture(name, text, count):
    passed = re.findall(
        r"test result: ok\. (\d+) passed; 0 failed; 0 ignored; .*?; 0 filtered out;",
        text,
    )
    assert sum(map(int, passed)) == count, text[-1000:]
    clean = [
        line
        for line in text.splitlines()
        if not re.match(r"\s*(Running |Compiling |Finished |Locking |Preparing )", line)
    ]
    (out / f"{name}.txt").write_text("\n".join(clean).strip() + "\n", newline="\n")
    print(name, count, "PASS", flush=True)


def run(args, cwd="."):
    result = sp.run(
        cmd + args + ["--", "--test-threads=1"],
        cwd=cwd,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        encoding="utf8",
    )
    if result.returncode:
        print(result.stdout)
        result.check_returncode()
    return result.stdout


if __name__ == "__main__":
    assert __debug__
    (out / "version.txt").write_bytes(sp.check_output(cmd[:3] + ["--version"]))
    for name, suites, n in [
        ("miri", ["identity", "model21", "modules", "transfer"], 14),
        ("miriextra", ["resource30"], 5),
    ]:
        if "--import" in sys.argv:
            data = Path(f"target/{name}30.log").read_text(encoding="utf8")
        else:
            data = run(["--locked"] + [v for s in suites for v in ["--test", s]])
        capture(name, data, n)
    for case in "QTE":
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            dst = Path(tmp) / "components/control"
            for d in ("components/control", "src/contracts"):
                shutil.copytree(
                    d, Path(tmp) / d, ignore=shutil.ignore_patterns("target")
                )
            setup(dst, case)
            test = Path("tools/r30/pairs.rs").read_text()
            if case == "E":
                test = test.replace(
                    "type Key = u16;", "type Key = tt_contracts::identity::Ticket;"
                )
            (dst / "tests").mkdir(exist_ok=True)
            (dst / "tests/pairs.rs").write_text(test)
            capture(case, run(["--test", "pairs"], dst), 2)
