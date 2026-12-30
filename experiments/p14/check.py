"""P14 targeted checks. Run with python -B experiments/p14/check.py from repo root."""

import sys, json, tempfile, shutil, subprocess as sp
from pathlib import Path as P

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
from elftools.elf.elffile import ELFFile
import run as r

if not __debug__:
    raise RuntimeError("enable assertions")
r.pin = "b362ca448bdc5638a8e1e802961c49c432cdab22"
out = P("experiments/p14/results")
out.mkdir(parents=True, exist_ok=True)


def exec_in(*cmd):
    return sp.check_output(cmd, cwd=w, env=r.env, text=True, encoding="utf8")


def tests(mode):
    cmd = ["cargo"] + (["+nightly-2025-02-01", "miri"] if mode == "miri" else [])
    args = [
        "test",
        "--frozen",
        "-p",
        "tt-composition",
        "-p",
        "tt-modules",
        "-p",
        "tt-irrigation",
        "--features",
        "tt-composition/machine",
        "--lib",
        "--test",
        "protection",
        "--test",
        "batch",
    ]
    result = exec_in(*cmd, *args)
    for case in [
        "last_save_must_precede_release",
        "failed_changes_preserve_members_and_order",
        "concurrent_publish",
        "serial_never_wraps",
        "completion_is_private_until_publish",
    ]:
        assert case + " ... ok" in result
    (out / (mode + ".txt")).write_text(result.strip() + "\n", newline="\n")


def miri():
    tests("miri")


def host():
    tests("host")


def audit():
    # Extend P10.11's source attribution to include the standalone recycling recipe.
    src = P("experiments/p1011/audit.py").read_text()
    for old, new in [
        ('P("experiments/p1011")', 'P("out")'),
        ('"../tinkertoy-rs-open/.emu"', repr(str(r.deps.parent / ".emu"))),
        (
            '"tt-irrigation/boot,tt-smoke/boot"',
            '"tt-irrigation/boot,tt-irrigation/batch,tt-smoke/boot"',
        ),
        (
            'args += ["--features", "boot"]',
            'args += ["--features", "boot,batch" if name=="tt-irrigation" else "boot"]',
        ),
        (
            'if name == "tt-irrigation":',
            'if name=="tt-irrigation" or target["name"]=="recycle":',
        ),
        (
            'and "demo_" + role in text',
            'and ("tt_composition" if role=="recycle" else "demo_"+role) in text',
        ),
        (
            'if owner == "tt-irrigation" and',
            'if owner in ("tt-irrigation","tt-smoke") and',
        ),
        (
            'and bycrate["demo-" + role]',
            'and bycrate["tt-composition" if role=="recycle" else "demo-"+role]',
        ),
        ("assert len(out) == 3", "assert len(out)==4"),
    ]:
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    sp.run(
        [sys.executable, "-B", "-", "after"],
        input=src.encode(),
        cwd=w,
        env=r.env,
        check=True,
    )
    now = r.read(w / "out/lcs-after.json")
    before = r.read(P("experiments/p13/results/lcs.json"))
    for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
        assert (
            now[target]["expanded_hits"]["tt-startup"]
            == before[target]["expanded_hits"]["tt-startup"]
        )
        for name, v in now[target]["images"].items():
            assert v["trusted"] == ["tt-startup"]
            if name != "recycle":
                assert all(
                    "checked.rs" not in f and "workers.rs" not in f for f in v["files"]
                )
    r.write(out / "lcs.json", now)


def compile_cases():
    rust = ["rustc", "--edition=2021", "--crate-type=lib"]
    ext = []
    for name, path in [
        ("tt_modules", "modules/src/lib.rs"),
        ("tt_startup", "foundation/common/lib.rs"),
    ]:
        exec_in(*rust, "--crate-name", name, path)
        ext.extend(["--extern", name + "=lib" + name + ".rlib"])
    rows = []
    for expected, code in [
        (
            "pass",
            "fn ok(w:Writer<'_,(),2>){if let Ok(done)=w.finish(){done.publish()}}",
        ),
        ("E0599", "fn skip(t:Ticket<'_,(),2>){t.finish();}"),
        ("E0599", "fn skip(t:Ticket<'_,(),2>){t.publish();}"),
        ("E0599", "fn late(mut d:Complete<'_,(),2>){d.push(1);}"),
        ("E0382", "fn twice(d:Complete<'_,(),2>){d.publish();d.publish();}"),
        ("E0382", "fn reuse(w:Writer<'_,(),2>){w.finish();w.finish();}"),
        ("E0423", "fn forge(t:Ticket<'_,(),2>){let _=Complete(t);}"),
        (
            "pass",
            "fn consume(x:FrameCommit<'_>)->(usize,bool){(x.slot(),x.initialized())}",
        ),
        ("E0451", "fn fake(){let _=FrameCommit{slot:1,saved:&mut 0};}"),
        ("E0382", "fn replay(x:FrameCommit<'_>){let a=x;let b=x;}"),
        (
            "lifetime may not live long enough",
            "fn delay(x:FrameCommit<'_>)->FrameCommit<'static>{x}",
        ),
        ("E0616", "fn address(x:FrameCommit<'_>){let _=x.saved;}"),
    ]:
        snippet = (
            "#![no_std]\n#![forbid(unsafe_code)]\nuse tt_modules::services::pool::*; use tt_startup::FrameCommit;\n"
            + code
        )
        run = sp.run(
            [*rust, *ext, "--emit=metadata", "-"],
            cwd=w,
            input=snippet.encode(),
            capture_output=True,
        )
        assert (
            run.returncode == 0
            if expected == "pass"
            else run.returncode and expected.encode() in run.stderr
        ), (code, run.stderr)
        rows.append([expected, code])
    r.write(out / "compile.json", rows)


def regress():
    # Retire with no observer (threads) and the checked one-shot writer (Gateway).
    p = w / "experiments/p8"
    p.mkdir(exist_ok=True)
    src = P("experiments/p8/check.mjs").read_text()
    (p / "check.mjs").write_text(
        src.replace(',"--bin","events"', "").replace("of cases)", "of cases.slice(1))")
    )
    threads = json.loads(exec_in("node", "experiments/p8/check.mjs", r.deps))
    assert len(threads) == 2 and all(row["bin"] == "threads" for row in threads)
    p = w / "experiments/p9/check.mjs"
    p.write_text(
        p.read_text().replace('"--features","boot"', '"--features","boot,batch"')
    )
    gateway = json.loads(
        sp.check_output(
            ["node", "experiments/p9/check.mjs", r.deps],
            cwd=w,
            env=dict(r.env, P9_ONLY="arm,pc,p9,gateway"),
        )
    )["results"]
    assert len(gateway) == 2
    for g in gateway:
        (old,) = [
            v
            for v in r.read(P("experiments/p13/results/machine.json"))
            if v["path"] == "batch" and v["target"] == g["target"]
        ]
        assert all(g[k] == old[k] for k in ("tx", "rx", "fragments"))
    r.write(out / "regress.json", dict(threads=threads, gateway=gateway))


def machine():
    rows = json.loads(exec_in("node", "experiments/p14/check.mjs", r.deps))
    assert len(rows) == 2
    for row in rows:
        path = w / "target" / row["target"] / "release/recycle"
        assert r.sha(path) == row["sha256"]
        with path.open("rb") as f:
            elf = ELFFile(f)
            syms = {
                s.name: s["st_size"]
                for s in elf.get_section_by_name(".symtab").iter_symbols()
            }
            assert not any("__rust_alloc" in n or n in ("malloc", "free") for n in syms)
            row.update(
                state=syms["tt_state"],
                stacks=syms["tt_stacks"],
                bss=elf.get_section_by_name(".bss")["sh_size"],
            )
    r.write(out / "machine.json", rows)


with tempfile.TemporaryDirectory(prefix="tt-p14-", dir=P.home()) as tmp:
    w = P(tmp) / "clean"
    r.prepare(w)
    for folder in [
        "modules",
        "composition",
        "systems/irrigation",
        "systems/smoke",
        "foundation",
    ]:
        shutil.copytree(
            folder,
            w / folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target"),
        )
    (w / "experiments/p14").mkdir()
    shutil.copyfile("experiments/p14/check.mjs", w / "experiments/p14/check.mjs")
    for k in sys.argv[1:] or [
        "host",
        "miri",
        "compile_cases",
        "machine",
        "regress",
        "audit",
    ]:
        globals()[k]()
