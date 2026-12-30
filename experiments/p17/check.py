"""P17 scoped tests and mixed images. Run from repository root."""

import sys, json, tempfile, shutil, subprocess as sp
from pathlib import Path as P

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
import run as r
from elftools.elf.elffile import ELFFile

if not __debug__:
    raise RuntimeError("enable assertions")
r.pin = "7fada97bf98b1b624a65f5496889446c8af06b9a"
out = P("experiments/p17/results")
out.mkdir(exist_ok=True)


def run(*args):
    return sp.check_output(args, cwd=w, env=r.env, text=True, encoding="utf8")


def machine():
    rows = json.loads(run("node", "experiments/p17/check.mjs", r.deps))
    assert len(rows) == 4
    for row in rows:
        on = row["journal"]
        image = (
            w
            / "target"
            / row["target"]
            / "release"
            / ("mixed.on" if on else "mixed.off")
        )
        assert r.sha(image) == row["sha256"]
        with image.open("rb") as f:
            e = ELFFile(f)
            syms = {
                s.name: s["st_size"]
                for s in e.get_section_by_name(".symtab").iter_symbols()
            }
            assert not any("__rust_alloc" in k or k in ("malloc", "free") for k in syms)
            journal = {
                k: v for k, v in syms.items() if "JOURNAL" in k or "7journal" in k
            }
            assert any("JOURNAL" in k for k in journal) == on
            if not on:
                assert not journal and not any(
                    "services4full" in k and "Endpoint" not in k or "services4pool" in k
                    for k in syms
                )
            seg = [s for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]
            row.update(
                journal_symbols=journal,
                sections={
                    s.name: s["sh_size"] for s in e.iter_sections() if s["sh_flags"] & 2
                },
                stacks=syms["tt_stacks"],
                file=sum(s["p_filesz"] for s in seg),
                memory=sum(s["p_memsz"] for s in seg),
            )
    r.write(out / "machine.json", rows)
    r.write(out / "tools.json", r.read(w / "out/inputs.json"))


def verify():
    rust = ["rustc", "--edition=2021"]
    run(*rust, "--crate-name", "tt_modules", "--crate-type=lib", "modules/src/lib.rs")
    results = []
    for code, body in [
        (
            "pass",
            "fn f(){let _=inline(42u8,|v|*v);let _=Bound::<Direct,Auto,1,1>::new();}",
        ),
        ("lifetime may not live long enough", "fn f(){let _=inline(42u8,|v|v);}"),
        (
            "lifetime may not live long enough",
            "fn f(c:&mut ClosedSession<u8>){let _=c.try_commit(1,|v|Some(v));}",
        ),
        ("E0599", "fn f(c:ClosedSession<u8>){c.lend(0,0);}"),
        ("E0599", "fn f(e:Endpoint<u32>){e.confirm_stopped(0);}"),
        ("E0277", "struct NoReturn;fn f(){let _=Bound::<NoReturn,Auto,1,1>::new();}"),
        ("E0308", "fn f(w:Loan<'_,1>){Direct::release(w);}"),
    ]:
        source = (
            "#![no_std]\n#![forbid(unsafe_code)]\nuse tt_modules::services::{local::*,full::*};\n"
            + body
        )
        case = sp.run(
            [
                *rust,
                "--extern",
                "tt_modules=libtt_modules.rlib",
                "--crate-type=lib",
                "--emit=metadata",
                "-",
            ],
            cwd=w,
            input=source.encode(),
            capture_output=True,
        )
        assert (
            case.returncode == 0
            if code == "pass"
            else case.returncode and code.encode() in case.stderr
        ), case.stderr
        results.append([code, body])
    r.write(out / "compile.json", results)
    for label, args in [
        (
            "host",
            [
                "test",
                "--frozen",
                "-p",
                "tt-mixed",
                "-p",
                "tt-modules",
                "--test",
                "local",
                "--test",
                "full",
            ],
        ),
        (
            "miri",
            [
                "+nightly-2025-02-01",
                "miri",
                "test",
                "--frozen",
                "-p",
                "tt-mixed",
                "--test",
                "local",
            ],
        ),
    ]:
        result = run("cargo", *args)
        assert result.count("3 passed") == (2 if label == "host" else 1)
        (out / (label + ".txt")).write_text(result.strip() + "\n", newline="\n")


with tempfile.TemporaryDirectory(prefix="tt-p17-", dir=P.home()) as tmp:
    w = P(tmp) / "clean"
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            r.pin,
            "--",
            "foundation",
            "composition",
            "systems/irrigation",
            "modules/src/services/pool.rs",
        ],
        check=True,
    )
    r.prepare(w)
    for f in ["Cargo.toml", "Cargo.lock"]:
        shutil.copyfile(f, w / f)
    for f in ["modules", "systems/sampler", "apps/sampler", "systems/mixed"]:
        shutil.copytree(
            f, w / f, dirs_exist_ok=True, ignore=shutil.ignore_patterns("target")
        )
    (w / "experiments/p17").mkdir()
    shutil.copyfile("experiments/p17/check.mjs", w / "experiments/p17/check.mjs")
    for k in sys.argv[1:] or ["verify", "machine"]:
        globals()[k]()
