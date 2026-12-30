"""P12: two paths on both machines; instrumentation only in disposable copies."""

import json, sys, subprocess as sp, shutil, tempfile
from pathlib import Path as P

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
import run as r

from elftools.elf.elffile import ELFFile

r.pin = "d80a3031f2699240b89328933f01878217915f26"
dest = P("experiments/p12/results")
dest.mkdir(exist_ok=True, parents=True)
if not __debug__:
    raise SystemExit("enable assertions")


def prepare(w):
    r.prepare(w)
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            r.pin,
            "--",
            "foundation",
            "apps",
            "composition",
            "Cargo.toml",
            "Cargo.lock",
        ],
        check=True,
    )
    for folder in ["modules", "systems/irrigation"]:
        shutil.copytree(
            folder,
            w / folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target"),
        )


def machine(w):
    cfg = w / "experiments/p9/check.mjs"
    src = cfg.read_text()
    original = r.read(P("experiments/p1016/results/recipe.json"))["images"]
    rows = []
    for path in ["word", "batch", "linked"]:
        if path == "linked":
            p = w / "systems/irrigation/src/lib.rs"
            s = p.read_text()
            assert s.count("RoundRobin, Fifo<SLOTS>,") == 1
            p.write_text(
                s.replace(
                    "RoundRobin, Fifo<SLOTS>,",
                    "RoundRobin, tt_modules::scheduler::Linked<SLOTS,1>,",
                )
            )
            p = w / "systems/irrigation/src/gateway.rs"
            s = p.read_text()
            assert s.count("let ticket = rx.request()") == 1
            p.write_text(
                s.replace(
                    "let ticket = rx.request()",
                    "for (svc,arg) in [(18,0),(17,0),(19,1)] {assert_eq!(invoke(svc,arg),u32::MAX);} let ticket = rx.request()",
                )
            )
        cfg.write_text(
            src
            if path == "word"
            else src.replace('"--features","boot"', '"--features","boot,batch"')
        )
        env = dict(r.env, P9_ONLY="arm,pc,p9,gateway")
        data = json.loads(
            sp.check_output(
                ["node", "experiments/p9/check.mjs", r.deps], cwd=w, env=env
            )
        )["results"]
        assert len(data) == 2
        for v in data:
            t = v["target"]
            (ref,) = [
                b for b in original if b["role"] == "gateway" and b["target"] == t
            ]
            assert all(v[k] == ref[k] for k in ["rx", "tx", "fragments"])
            img = w / "target" / t / "release/gateway"
            assert r.sha(img) == v["sha256"]
            with img.open("rb") as f:
                elf = ELFFile(f)
                names = [
                    s.name for s in elf.get_section_by_name(".symtab").iter_symbols()
                ]
                assert not set(names).intersection(
                    [
                        "malloc",
                        "free",
                        "__rust_alloc",
                        "__rust_realloc",
                        "__rust_alloc_zeroed",
                    ]
                )
                syms = [n for n in names if "4POOL" in n]
                assert bool(syms) == (path != "word"), syms
                v.update(
                    path=path,
                    pool=syms,
                    code=(
                        sum(
                            s["sh_size"]
                            for s in elf.iter_sections()
                            if s["sh_flags"] & 2 and s["sh_type"] != "SHT_NOBITS"
                        )
                        if t.startswith("thumb")
                        else sum(
                            s["p_filesz"]
                            for s in elf.iter_segments()
                            if s["p_type"] == "PT_LOAD"
                        )
                    ),
                    bss=elf.get_section_by_name(".bss")["sh_size"],
                )
                print(path, t, v["code"], v["bss"], flush=True)
            rows.append(v)
        if path != "linked":
            r.write(w / "out/p9.json", dict(results=data))
            sp.run(
                [sys.executable, "-B", "experiments/p10/trace.py", w],
                env=r.env,
                check=True,
            )
            assert r.read(w / "out/p9-gateway.json")["meta"]["sha256"] == next(
                v["sha256"] for v in data if v["target"].startswith("thumb")
            )
            for ext in ["json", "gz"]:
                shutil.copyfile(
                    w / ("out/p9-gateway." + ext), dest / (path + "." + ext)
                )
    r.write(dest / "machine.json", rows)


def audit(w):
    src = (
        P("experiments/p1011/audit.py")
        .read_text()
        .replace('P("experiments/p1011")', 'P("out")')
        .replace('"../tinkertoy-rs-open/.emu"', repr(str(r.deps.parent / ".emu")))
    )
    src = src.replace(
        "tt-irrigation/boot,tt-smoke/boot",
        "tt-irrigation/boot,tt-irrigation/batch,tt-smoke/boot",
    )
    src = src.replace(
        'args += ["--features", "boot"]',
        'args += ["--features", "boot,batch" if name=="tt-irrigation" else "boot"]',
    )
    sp.run(
        [sys.executable, "-B", "-", "after"],
        input=src.encode(),
        cwd=w,
        env=r.env,
        check=True,
    )
    shutil.copyfile(w / "out/lcs-after.json", dest / "lcs.json")


for step in sys.argv[1:] or ("machine", "audit"):
    with tempfile.TemporaryDirectory(dir=P.home(), prefix="act-") as tmp:
        w = P(tmp) / "clean"
        prepare(w)
        {"machine": machine, "audit": audit}[step](w)
