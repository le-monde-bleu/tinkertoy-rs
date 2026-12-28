"""Run only in an independent, clean N29 checkout. Keep old results for comparison."""

from pathlib import Path as P
import subprocess as sp
import sys, json, os, hashlib

base = "8db54a309a64ec3ab369dae52263b545e5b34c43"
source = P("results/open-assembly/n29")
backup = P("target/baseline29")


def git(*args):
    return sp.check_output(["git", *args]).decode().strip()


def create():
    assert __debug__ and git("rev-parse", "HEAD") == base
    assert not git("status", "--porcelain") and not P("target").exists()
    assert not (P.home() / "N30-unified").exists()
    assert not list(P(".").rglob(".rustc_info.json"))
    assert os.environ["CARGO_NET_OFFLINE"] == "true" and not os.getenv(
        "CARGO_TARGET_DIR"
    )
    info = dict(
        base=base,
        clean=True,
        offline=True,
        empty_target=True,
        versions=[
            sp.check_output(cmd.split()).decode().strip()
            for cmd in [
                "rustc -Vv",
                "cargo -V",
                "rustc +nightly-2025-02-01 -V",
                "python -V",
            ]
        ],
    )
    P("target").mkdir()
    source.rename(backup)
    P("target/start30.json").write_text(json.dumps(info, indent=2) + "\n", newline="\n")
    build_drivers()


def build_drivers():
    body = P("tools/n29/prepare.py").read_text(encoding="utf8")
    body += """
driver=dest/"check28.py"
driver.write_text(driver.read_text(encoding="utf8").replace("tools/n29/prepare.py","target/prepare30.py"),encoding="utf8")
for f in ("jobs.json","verify.py"):
    path=dest/f
    txt=path.read_text(encoding='utf8')
    assert 'N29-unified' in txt
    path.write_text(txt.replace('N29-unified','N30-unified'), encoding='utf8')
"""
    P("target/prepare30.py").write_text(body, encoding="utf8")
    c = P("tools/n29/check.py").read_text(encoding="utf8")
    c = c.replace(
        "import relations as rel",
        'sys.path.append("tools/n29")\nimport relations as rel',
    )
    assert c.count("tools/n29/prepare.py") == 1
    P("target/check30.py").write_text(
        c.replace("tools/n29/prepare.py", "target/prepare30.py"), encoding="utf8"
    )
    sp.run([sys.executable, "-B", "target/prepare30.py"], check=True)


if __name__ == "__main__":
    create()
