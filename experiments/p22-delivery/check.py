"""Run from repo root. Append checks to the measurement directory or use a new directory."""

from pathlib import Path as P
import json, sys, subprocess as sp, tempfile, shutil

sys.path.insert(0, "experiments/phase1")
import run as r

if not __debug__ or len(sys.argv) < 2:
    raise SystemExit("python -B experiments/p22-delivery/check.py DIR [host miri boundary]")
base = "0c15ba3a5de5c8d46980bc30d16a63161f6914ab"
out = P(sys.argv[1]).resolve()
out.mkdir(exist_ok=True, parents=True)


def run(*args):
    return sp.check_output(args, cwd=w, env=r.env, text=True, encoding="utf8")


def host():
    rust = ["rustc", "--edition=2021", "--crate-type=lib"]
    run(*rust, "--crate-name=tt_modules", "modules/src/lib.rs")
    hdr = """#![no_std]
#![forbid(unsafe_code)]
use tt_modules::services::pool::*;
fn check<'a>(r:&mut Receiver<'a,(),2>, t:Ticket<'a,(),2>) {
"""
    cases = []
    for body, msg in [
        ("let value=r.with_frame(t,|v|v.get(0)); let next=r.request();", "pass"),
        ("let escaped=r.with_frame(t,|v|v);", "lifetime may not live long enough"),
        ("r.with_frame(t,|_|r.request());", "E0501"),
        (
            "r.with_frame(t,|v|v.0[0].store(9,core::sync::atomic::Ordering::Relaxed));",
            "E0616",
        ),
        ("let fake=FrameView(&[core::sync::atomic::AtomicU8::new(1)]);", "E0423"),
        ("r.with_frame(t,|v|v.push(1));", "E0599"),
    ]:
        res = sp.run(
            [
                *rust,
                "--extern",
                "tt_modules=libtt_modules.rlib",
                "--emit=metadata",
                "-",
            ],
            cwd=w,
            input=(hdr + body + "}").encode(),
            capture_output=True,
        )
        assert (
            res.returncode == 0
            if msg == "pass"
            else res.returncode and msg.encode() in res.stderr
        ), res.stderr
        cases.append([msg, body])
    r.write(out / "compile.json", cases)
    # Compile the frozen application as an independent oracle in the temporary copy.
    (w / "original.rs").write_bytes(
        sp.check_output(["git", "show", base + ":apps/gateway/src/lib.rs"])
    )
    run(*rust, "--crate-name=original", "original.rs")
    run(*rust, "--crate-name=current", "apps/gateway/src/lib.rs")
    run(
        "rustc",
        "--edition=2021",
        "--test",
        "--extern",
        "original=liboriginal.rlib",
        "--extern",
        "current=libcurrent.rlib",
        "--extern",
        "tt_modules=libtt_modules.rlib",
        P("experiments/p22-delivery/oracle.rs").resolve(),
        "-o",
        "oracle.exe",
    )
    log = run(w / "oracle.exe", "--nocapture")
    log += run(
        "cargo",
        "test",
        "--frozen",
        "-p",
        "tt-modules",
        "-p",
        "tt-gateway",
        "-p",
        "demo-gateway",
        "--lib",
        "--tests",
    )
    (out / "host.txt").write_text(log.rstrip()+"\n", newline="\n")


def miri():
    log = run(
        "cargo",
        "+nightly-2025-02-01",
        "miri",
        "test",
        "--frozen",
        "-p",
        "tt-gateway",
        "--test",
        "view",
        "--test",
        "batch",
    )
    (out / "miri.txt").write_text(log.rstrip()+"\n", newline="\n")


def boundary():
    src = P("experiments/p22-eval/boundary.py").read_text()
    for a, b in [
        ("if binary and n not in roles:", 'if binary and n!="gateway":'),
        ('["boot", "boot,batch"]', '["boot", "boot,batch", "boot,batch-copy"]'),
        ('else n)\n                    if binary', 'else "copy" if mode.endswith("-copy") else n)\n                    if binary'),
        ("assert len(images) == 9", "assert len(images)==3"),
        ("assert \"static INSTALL\"", """assert ("rx.take(" in body) == (key == "copy")
                assert ("rx.with_frame(" in body) == (key == "gateway")
                assert ("static POOL" in body) == (key != "word")
                assert "static INSTALL" """.rstrip()),
    ]:
        assert src.count(a) == 1
        src = src.replace(a, b)
    sp.run([sys.executable, "-B", "-", w], input=src.encode(), check=True, env=r.env)
    data = r.read(w / "out/boundary.json")
    old = r.read(P("experiments/p22-eval/results/boundary.json"))
    for t, v in data.items():
        assert v["expanded"]["tt-startup"] == old[t]["expanded"]["tt-startup"]
        for name, image in v["images"].items():
            ref = "gateway" if name == "copy" else name
            assert image["tcb"] == old[t]["images"][ref]["tcb"]
            assert ("modules/src/services/pool.rs" in image["files"]) == (name != "word")
    r.write(out / "boundary.json", data)


sp.run(["git", "diff", "--quiet", base, "--", "foundation"], check=True)
with tempfile.TemporaryDirectory(dir=P.home(), prefix="tt-view-check-") as tmp:
    w = P(tmp)
    sp.run(
        [sys.executable, "-B", "experiments/p22-eval/build.py", w, "stage"],
        check=True,
        env=r.env,
    )
    for folder in ("apps/gateway", "systems/gateway", "modules/src/services"):
        shutil.copytree(
            folder,
            w / folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target"),
        )
    for key in sys.argv[2:] or ["host", "miri", "boundary"]:
        {"host": host, "miri": miri, "boundary": boundary}[key]()
