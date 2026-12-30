"""P15 targeted checks. Run with python -B experiments/p15/check.py from repo root."""

import sys, json, tempfile, shutil, subprocess as sp
from pathlib import Path as P

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
from elftools.elf.elffile import ELFFile
import run as r

if not __debug__:
    raise RuntimeError("enable assertions")
r.pin = "efb456cbb2fb92aee50f6f58545a176fcfd9d124"
out = P("experiments/p15/results")
out.mkdir(parents=True, exist_ok=True)


def exec_in(*cmd):
    return sp.check_output(cmd, cwd=w, env=r.env, text=True, encoding="utf8")


def host():
    for name, args in [
        (
            "model",
            [
                "--release",
                "-p",
                "tt-modules",
                "--test",
                "full_model",
                "--",
                "--nocapture",
            ],
        ),
        (
            "host",
            [
                "-p",
                "tt-modules",
                "-p",
                "tt-irrigation",
                "--test",
                "full",
                "--test",
                "batch",
                "--test",
                "protection",
                "--lib",
            ],
        ),
    ]:
        result = exec_in("cargo", "test", "--frozen", *args)
        (out / (name + ".txt")).write_text(result.strip() + "\n", newline="\n")


def miri():
    data = exec_in(
        "cargo",
        "+nightly-2025-02-01",
        "miri",
        "test",
        "--frozen",
        "-p",
        "tt-modules",
        "--test",
        "full",
    )
    assert "3 passed" in data
    (out / "miri.txt").write_text(data.strip() + "\n", newline="\n")


def audit():
    # Compare only the two recipes using the shared pool. Also inspect expanded crates.
    src = P("experiments/p1011/audit.py").read_text()
    for a, b in [
        # tt-sampler has only a binary. Do not synthesize a library dependency.
        (
            "deps[key] = deps[name] | {name}",
            'deps[key] = deps[name] if name=="tt-sampler" else deps[name] | {name}',
        ),
        ('P("experiments/p1011")', 'P("out")'),
        ('"../tinkertoy-rs-open/.emu"', repr(str(r.deps.parent / ".emu"))),
        ('"apps/gateway",', '"apps/gateway","apps/sampler","systems/sampler",'),
        (
            '"tt-irrigation/boot,tt-smoke/boot"',
            '"tt-irrigation/boot,tt-irrigation/batch,tt-smoke/boot,tt-sampler/boot"',
        ),
        (
            'args += ["--features", "boot"]',
            'args += ["--features", "boot,batch" if name=="tt-irrigation" else "boot"]',
        ),
        ('if name == "tt-irrigation":', 'if target["name"] in ("sampler","gateway"):'),
        (
            'if owner == "tt-irrigation" and',
            'if owner=="tt-sampler" or owner == "tt-irrigation" and',
        ),
        ("assert len(out) == 3", "assert len(out) == 2"),
    ]:
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    sp.run(
        [sys.executable, "-B", "-", "after"],
        input=src.encode(),
        cwd=w,
        env=r.env,
        check=True,
    )
    data = r.read(w / "out/lcs-after.json")
    before = r.read(P("experiments/p14/results/lcs.json"))
    for t in ["thumbv7m-none-eabi", "i686-unknown-linux-gnu"]:
        row = data[t]
        assert (
            row["expanded_hits"]["tt-startup"]
            == before[t]["expanded_hits"]["tt-startup"]
        )
        assert not row["edges"]["demo-sampler"]
        for role, img in row["images"].items():
            assert img["trusted"] == ["tt-startup"]
            assert any(f.endswith("/full.rs") for f in img["files"]) == (
                role == "sampler"
            )
    r.write(out / "lcs.json", data)


def compile_cases():
    rust = ["rustc", "--edition=2021"]
    exec_in(
        *rust, "--crate-name", "tt_modules", "--crate-type=lib", "modules/src/lib.rs"
    )
    rust += ["--extern", "tt_modules=libtt_modules.rlib"]
    cases = []
    for error, body in [
        ("pass", "fn ok(w:Loan<'_,1>){if let Ok(x)=w.finish(){x.give()}}"),
        ("E0382", "fn bad(w:Loan<'_,1>){w.abort();w.finish();}"),
        ("E0599", "fn bad(w:Loan<'_,1>){w.give();}"),
        ("E0599", "fn bad(mut w:Sealed<'_,1>){w.push(0);}"),
        ("E0382", "fn bad(w:Sealed<'_,1>){w.give();w.give();}"),
        ("E0423", "fn bad(t:Request){let _=Delivery(t);}"),
        ("E0382", "fn bad(d:Delivery){let _x=d;let _y=d;}"),
    ]:
        source = (
            "#![no_std]\n#![forbid(unsafe_code)]\nuse tt_modules::services::full::*;\n"
            + body
        )
        p = sp.run(
            [*rust, "--crate-type=lib", "--emit=metadata", "-"],
            cwd=w,
            input=source.encode(),
            capture_output=True,
        )
        assert (
            p.returncode == 0
            if error == "pass"
            else p.returncode and error.encode() in p.stderr
        ), p.stderr
        cases.append((error, body))
    r.write(out / "compile.json", cases)
    old = sp.check_output(
        ["git", "show", r.pin + ":experiments/p11/strong.rs"]
    ).decode()
    events = old.split("for (op, t, ok) in [")[1].split("] {")[0]
    assert events.count("(") == 19
    (w / "events.rs").write_text("[" + events + "]")
    shutil.copyfile("experiments/p15/replay.rs", w / "replay.rs")
    exec_in(*rust, "replay.rs", "-o", "replay.exe")
    trace = exec_in(str(w / "replay.exe"))
    (out / "replay.txt").write_text(trace, newline="\n")


def regress():
    f = w / "experiments/p9/check.mjs"
    f.write_text(
        f.read_text().replace('"--features","boot"', '"--features","boot,batch"')
    )
    rows = json.loads(
        sp.check_output(
            ["node", "experiments/p9/check.mjs", r.deps],
            cwd=w,
            env=dict(r.env, P9_ONLY="arm,pc,p9,gateway"),
        )
    )["results"]
    assert len(rows) == 2
    for v in rows:
        (old,) = [
            b
            for b in r.read(P("experiments/p14/results/regress.json"))["gateway"]
            if b["target"] == v["target"]
        ]
        assert all(v[k] == old[k] for k in ("rx", "tx", "fragments"))
    r.write(out / "gateway.json", rows)


def machine():
    rows = json.loads(exec_in("node", "experiments/p15/check.mjs", r.deps))
    assert len(rows) == 2
    for row in rows:
        path = w / "target" / row["target"] / "release/sampler"
        assert r.sha(path) == row["sha256"]
        with path.open("rb") as f:
            elf = ELFFile(f)
            syms = {
                s.name: s["st_size"]
                for s in elf.get_section_by_name(".symtab").iter_symbols()
            }
            assert not any("__rust_alloc" in n or n in ("malloc", "free") for n in syms)
            row.update(
                code=(
                    sum(
                        s["sh_size"]
                        for s in elf.iter_sections()
                        if s["sh_flags"] & 2 and s["sh_type"] != "SHT_NOBITS"
                    )
                    if row["target"].startswith("thumb")
                    else sum(
                        s["p_filesz"]
                        for s in elf.iter_segments()
                        if s["p_type"] == "PT_LOAD"
                    )
                ),
                state=syms["tt_state"],
                stacks=syms["tt_stacks"],
                bss=elf.get_section_by_name(".bss")["sh_size"],
            )
    r.write(out / "machine.json", rows)


with tempfile.TemporaryDirectory(prefix="tt-p15-", dir=P.home()) as tmp:
    w = P(tmp) / "clean"
    sp.run(
        ["git", "diff", "--quiet", r.pin, "--", "foundation", "composition"], check=True
    )
    r.prepare(w)
    for file in ["Cargo.toml", "Cargo.lock"]:
        shutil.copyfile(file, w / file)
    for folder in [
        "modules",
        "apps/sampler",
        "systems/sampler",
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
    (w / "experiments/p15").mkdir()
    shutil.copyfile("experiments/p15/check.mjs", w / "experiments/p15/check.mjs")
    for k in sys.argv[1:] or [
        "host",
        "miri",
        "compile_cases",
        "machine",
        "regress",
        "audit",
    ]:
        globals()[k]()
