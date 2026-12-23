"""Replay pinned Git snapshots in disposable directories. Run at repository root."""
import argparse
import os
import shutil
import subprocess as sp
import sys
import tempfile
import zipfile
from pathlib import Path

PINS = {
    "acceptance": "6defedb3699375580b0efddd0a2c7b974ac62aee",
    "common": "ad77ef9d2fe47e25de93db5ba83b12c7c1a23e56",
    "r21": "ef645dff974a261ffebd4b4f73d7a93f4afbb088",
    "p7": "e9db432a23d1c3600f6b64c1c4eb42734072f513",
}
COMMANDS = {
    "r21": [
        "python tools/route_a/regress15.py --r21 check",
        "cargo test --offline --locked --all-features --quiet",
    ],
    "p7": [
        "python tools/p7.py check", "python tools/p7_client.py check",
        "python tools/p7_variants.py check", "python tools/p7_matrix.py check",
        "python tools/unsafe_audit.py",
        "cargo test --offline --locked --workspace --all-features --quiet",
        "cargo test --offline --locked --workspace --manifest-path extensions/developer/Cargo.toml --quiet",
        "cargo test --offline --locked --manifest-path extensions/compact/Cargo.toml --quiet",
    ],
}


def extract(key, dest):
    archive = dest.parent / (key + ".zip")
    sp.run(["git", "archive", "--format=zip", "-0", "-o", archive, PINS[key]], check=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(dest)
    archive.unlink()


def replay(key, emu):
    Path("target").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="target") as root:
        dst = Path(root) / key
        extract(key, dst)
        shutil.copytree(emu, dst / ".emu", ignore=shutil.ignore_patterns("__pycache__"))
        env = dict(os.environ, PYTHONUTF8="1", CARGO_TARGET_DIR=str((dst / "target").resolve()))
        env.pop("PYTHONOPTIMIZE", None)
        for line in COMMANDS[key]:
            print(key, line, flush=True)
            args = line.split()
            if args[0] == "python":
                args[0] = sys.executable
            # The audit reads a P6 tree via git archive. Resolve paths at
            # the extracted root instead of the enclosing worktree prefix.
            run_env = env.copy()
            if line == "python tools/unsafe_audit.py":
                run_env.update(GIT_DIR=sp.check_output(
                    ["git", "rev-parse", "--absolute-git-dir"], encoding="utf8").strip(),
                    GIT_WORK_TREE=str(dst.resolve()))
            sp.run(args, cwd=dst, check=True, env=run_env)
        print("PASS", key, PINS[key])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=COMMANDS)
    parser.add_argument("--emu", type=Path, default=Path(".emu"))
    args = parser.parse_args()
    replay(args.key, args.emu)
