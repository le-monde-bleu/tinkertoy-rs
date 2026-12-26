"""Distinguish wrong router geometry from an otherwise valid graph exceeding board RAM."""

from pathlib import Path as P
import json, subprocess as sp, shutil

assert __debug__
base = P("examples/n18/station")
work = P("target/n18-wrong")
work.mkdir(exist_ok=True, parents=True)
shutil.copyfile("examples/n18/wrong.rs", work / "main.rs")
(work / "Cargo.toml").write_text(
    """[workspace]
[package]
name="capacity-refusal"
version="0.0.0"
edition="2021"
[[bin]]
name="refusal"
path="main.rs"
[dependencies]
tt-dispatch={path="../../components/dispatch"}
""",
    newline="\n",
)
results = {}
for name, d, args, reason in [
    ("undersized", work, [], "wrong ready capacity"),
    (
        "board",
        base,
        ["--frozen", "--target", "thumbv7m-none-eabi", "--features", "seventeen"],
        "reserve 2K for MSP",
    ),
]:
    p = sp.run(
        ["cargo", "build", "--release", "--offline", *args],
        cwd=d,
        capture_output=True,
        text=True,
        errors="replace",
    )
    (work / (name + ".log")).write_text(p.stderr)
    assert p.returncode == 101 and reason in p.stderr, p.stderr[-1000:]
    results[name] = dict(exit=p.returncode, reason=reason)
    print(name, reason)
P("results/open-assembly/n21/stations/limits.json").write_text(
    json.dumps(results, indent=2) + "\n", newline="\n"
)
