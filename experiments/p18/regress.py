"""P18 shared-path checks. Reuse the pinned P17 machine harness without touching its archive."""

from pathlib import Path as P
import subprocess as sp, tempfile, shutil, sys, json

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
import run as r
from elftools.elf.elffile import ELFFile

if not __debug__:
    raise RuntimeError
out = P("experiments/p18/results")
out.mkdir(exist_ok=True)
r.pin = "b6f0fe9356fda87c7418191e5b6a17c16c754c6e"


def run(*args):
    return sp.check_output(args, cwd=w, env=r.env, text=True, encoding="utf8")


def boards():
    rows = json.loads(run("node", "experiments/p17/check.mjs", r.deps))
    ref = r.read(P("experiments/p17/results/machine.json"))
    assert len(rows) == len(ref) == 4
    for row, old in zip(rows, ref):
        assert all(row[k] == old[k] for k in ("target", "journal", "output"))
        path = (
            w
            / "target"
            / row["target"]
            / "release"
            / ("mixed.on" if row["journal"] else "mixed.off")
        )
        assert r.sha(path) == row["sha256"]
        with path.open("rb") as f:
            e = ELFFile(f)
            syms = {
                s.name: s["st_size"]
                for s in e.get_section_by_name(".symtab").iter_symbols()
            }
            assert not any("__rust_alloc" in k or k in ("malloc", "free") for k in syms)
            assert any("JOURNAL" in k for k in syms) == row["journal"]
            row.update(
                stacks=syms["tt_stacks"],
                bss=e.get_section_by_name(".bss")["sh_size"],
                file=sum(
                    s["p_filesz"] for s in e.iter_segments() if s["p_type"] == "PT_LOAD"
                ),
            )
            row["file_delta"] = row["file"] - old["file"]
            assert (
                row["stacks"] == old["stacks"] and row["bss"] == old["sections"][".bss"]
            )
    r.write(out / "boards.json", rows)


def gates():
    rust = ["rustc", "--edition=2021"]
    run(*rust, "--crate-type=lib", "--crate-name", "tt_modules", "modules/src/lib.rs")
    records = []
    for code, body in [
        (
            "pass",
            "fn f(p:&Channel<1,1>){let _=Full::<1,1>::from_lanes([p.bind().unwrap()]);}",
        ),
        ("E0382", "fn f(x:Lane<1>){let _=Full::<2,1>::from_lanes([x,x]);}"),
        ("E0451", "fn f(x:Lane<1>){let _=Lane{..x};}"),
        ("E0382", "fn f(x:Loan<1>){x.abort();x.abort();}"),
        ("E0599", "fn f(x:Loan<1>){x.give();}"),
        ("E0423", "fn f(x:Request){let _=Delivery(x);}"),
        ("E0277", "fn f(){let _=Full::<1,1,2,Separate,u32>::attach(&Channel::new());}"),
    ]:
        p = sp.run(
            [
                *rust,
                "--extern",
                "tt_modules=libtt_modules.rlib",
                "--crate-type=lib",
                "--emit=metadata",
                "-",
            ],
            input=("use tt_modules::services::full::*;" + body).encode(),
            capture_output=True,
            cwd=w,
        )
        assert (
            not p.returncode
            if code == "pass"
            else p.returncode and code.encode() in p.stderr
        ), p.stderr
        records.append((code, body))
    r.write(out / "compile.json", records)


def shared():
    for name, args in [
        ("model", ["test", "--release", "--test", "full_model", "--", "--nocapture"]),
        (
            "miri",
            [
                "+nightly-2025-02-01",
                "miri",
                "test",
                "--test",
                "full",
                "--test",
                "selection",
            ],
        ),
    ]:
        data = run(
            "cargo",
            *args[: args.index("--test")],
            "--frozen",
            "-p",
            "tt-modules",
            *args[args.index("--test") :]
        )
        (out / (name + ".txt")).write_text(data.strip() + "\n", newline="\n")


with tempfile.TemporaryDirectory(prefix="tt-p18-reg-", dir=P.home()) as temp:
    w = P(temp) / "root"
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            r.pin,
            "--",
            "foundation",
            "composition",
            "systems",
            "modules/src/services/pool.rs",
        ],
        check=True,
    )
    r.prepare(w)
    for f in ["modules", "systems/mixed", "systems/sampler", "apps/sampler"]:
        shutil.copytree(
            f, w / f, dirs_exist_ok=True, ignore=shutil.ignore_patterns("target")
        )
    (w / "experiments/p17").mkdir()
    shutil.copyfile("experiments/p17/check.mjs", w / "experiments/p17/check.mjs")
    for name in sys.argv[1:] or ["gates", "boards", "shared"]:
        globals()[name]()
