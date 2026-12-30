"""From repo root, run selected cumulative Gateway variants in a private build tree."""

import hashlib, io, json, os, subprocess as sp, sys, tarfile
from pathlib import Path as P

sys.path[:0] = ["../tinkertoy-rs-open/.emu", "experiments/tools/n21"]
from elftools.elf.elffile import ELFFile
from scope import metrics

PIN = "c8ce7c15be9cb3f2277af391fca32c7273d3540b"
here = P("experiments/p105")
base = P("experiments/p10/results")
deps = P("../tinkertoy-rs-open/target").resolve()
work = P(sys.argv[1]).resolve()
work.mkdir(exist_ok=False)
inputs = json.loads((base / "inputs.json").read_bytes())
paths = [
    *inputs,
    "experiments/machine.mjs",
    "experiments/p9/check.mjs",
    "experiments/p1/baseline.json",
]
blob = sp.check_output(["git", "archive", PIN, *paths])
with tarfile.open(fileobj=io.BytesIO(blob)) as archive:
    for f in archive:
        if f.isfile():
            p = work / f.name
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(archive.extractfile(f).read())
out = work / "out"
out.mkdir()
lib = work / "systems/irrigation/src/lib.rs"
binfile = lib.with_name("gateway.rs")
sha = lambda b: hashlib.sha256(b).hexdigest()


def update(p, a, b):
    s = p.read_text()
    assert a in s, a
    p.write_text(s.replace(a, b), newline="\n")


def lean():
    update(
        binfile,
        "assert_eq!(id, self.tasks.current());",
        "assert!(id == self.tasks.current());",
    )
    for op in ("START", "RECEIVE"):
        update(binfile, f"assert_eq!(Call::<{op}>::call", f"assert!(Call::<{op}>::call")
    update(binfile, ", 0), 0);", ", 0) == 0);")


def single():
    update(
        lib,
        "2, false, RoundRobin, tt_modules::scheduler::Linked<SLOTS, 2>, usize",
        "1, false, RoundRobin, Fifo<SLOTS>, ()",
    )
    update(lib, "Create(id, usize::from(id != 0))", "Create(id, 0)")
    update(
        lib,
        "self.run.send(Block).unwrap();",
        "if self.run.send(Block).unwrap() == Some(0) { self.run.send(Yield).unwrap(); }",
    )


def idle():
    update(lib, "Wake, Yield", "Wake")
    update(
        lib,
        "        for id in 0..SLOTS {\n            run.send(Create(id, 0)).unwrap();\n        }\n",
        "",
    )
    update(lib, "let mut run", "let run")
    update(lib, "self.run.current().unwrap()", "self.run.current().unwrap_or(0)")
    update(
        lib,
        "self.run.send(Yield).unwrap();\n    }",
        "if self.run.state(1) == Some(State::Vacant) { for id in 1..SLOTS { self.run.send(Create(id, 0)).unwrap(); } }\n    }",
    )
    update(
        lib,
        "if self.run.send(Block).unwrap() == Some(0) {\n            self.run.send(Yield).unwrap();\n        }",
        "self.run.send(Block).unwrap();",
    )
    update(
        lib,
        "                if self.current() == 0 {\n                    self.run.send(Yield).unwrap();\n                }\n",
        "",
    )


def narrow():
    update(lib, "[usize; READERS]", "[u8; READERS]")
    update(lib, "[*n]", "[usize::from(*n)]")


def words():
    update(lib, "[[u8; 32]", "[[u32; 8]")
    update(lib, "[[0; 32]", "[[0; 8]")
    text = lib.read_text()
    lib.write_text(
        text[: text.index("        let start = index")]
        + "        Some(self.data[id - 1][index as usize])\n"
        + text[text.index("    }\n    pub fn drain") :]
    )
    update(
        lib,
        "self.data[id - 1][usize::from(*n)] = b;",
        """let i = usize::from(*n);
            let w = &mut self.data[id - 1][i / 4];
            *w = (*w >> 8) | (u32::from(b) << 24);""",
    )


def direct():
    update(
        binfile,
        "&Self::TABLE,",
        """&|id: u8| -> Option<Routine<Readers>> {
                        match id { START=>Some(start), RECEIVE=>Some(block), WORD=>Some(word), _=>None }
                    },""",
    )


def measure(name):
    dest = here / "results" / name
    dest.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CARGO_INCREMENTAL="0", P9_ONLY="arm,pc,p9,gateway")
    run = sp.check_output(
        ["node", "experiments/p9/check.mjs", deps], cwd=work, env=env, stderr=sp.PIPE
    )
    (out / "p9.json").write_bytes(run)
    rows = json.loads(run)["results"]
    assert len(rows) == 2
    summary = {}
    for row in rows:
        target = row["target"]
        key = "arm" if target.startswith("thumb") else "ia"
        ref = next(
            r
            for r in json.loads((base / "p9.json").read_bytes())["results"]
            if r["role"] == "gateway" and r["variant"] == "p9" and r["target"] == target
        )
        assert all(row[k] == ref[k] for k in ("tx", "rx", "fragments"))
        p = work / "target" / target / "release/gateway"
        assert sha(p.read_bytes()) == row["sha256"]
        with p.open("rb") as stream:
            e = ELFFile(stream)
            sections = [s for s in e.iter_sections() if s["sh_flags"] & 2]
            seg = [s for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]
            syms = list(e.get_section_by_name(".symtab").iter_symbols())
            assert not any("__rust_alloc" in s.name for s in syms)
            d = summary[key] = dict(
                sha256=row["sha256"],
                rx_sha256=sha(bytes.fromhex(row["rx"])),
                code=(
                    sum(s["sh_size"] for s in sections if s["sh_type"] != "SHT_NOBITS")
                    if key == "arm"
                    else sum(s["p_filesz"] for s in seg)
                ),
                bss=e.get_section_by_name(".bss")["sh_size"],
                memory=sum(s["p_memsz"] for s in seg),
                state=sum(s["st_size"] for s in syms if "machine5STATE" in s.name),
                stacks=sum(s["st_size"] for s in syms if "machine6STACKS" in s.name),
                functions=sorted(
                    [
                        (s.name.split("17h")[0], s["st_size"])
                        for s in syms
                        if s["st_info"]["type"] == "STT_FUNC" and s["st_size"] >= 40
                    ],
                    key=lambda x: -x[1],
                ),
            )
    sp.run(
        [sys.executable, "-B", "experiments/p10/trace.py", work],
        check=True,
        stdout=sp.DEVNULL,
    )
    for suffix in ("gz", "json"):
        (dest / ("stack." + suffix)).write_bytes(
            (out / ("p9-gateway." + suffix)).read_bytes()
        )
    s = json.loads((dest / "stack.json").read_bytes())
    assert s["meta"]["sha256"] == summary["arm"]["sha256"]
    summary["source"] = metrics({f.name: f.read_bytes() for f in [lib, binfile]})
    summary["source_sha256"] = {p.name: sha(p.read_bytes()) for p in [lib, binfile]}
    (dest / "stats.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(
        name,
        summary["arm"]["code"],
        summary["ia"]["code"],
        summary["arm"]["state"],
        s["water"],
        s["active"]["kernel"],
        s["active"]["joint"],
        flush=True,
    )


# Fixed sequences prevent mislabeled results and mixed source revisions.
if sys.argv[2:] not in (
    ["baseline", "lean", "single", "idle", "narrow", "words", "restore", "direct"],
    ["buffer", "linked", "final"],
):
    raise ValueError("use the two sequences documented in README.md")
for step in sys.argv[2:]:
    if step in ("buffer", "final", "linked"):
        q = work / "modules/src/scheduler/assembly.rs"
        if step != "buffer":
            q.write_bytes(q.relative_to(work).read_bytes().replace(b"\r\n", b"\n"))
        for p in [lib, binfile]:
            p.write_bytes(p.relative_to(work).read_bytes().replace(b"\r\n", b"\n"))
        if step == "linked":
            update(
                lib,
                "RoundRobin, Fifo<SLOTS>",
                "RoundRobin, tt_modules::scheduler::Linked<SLOTS, 1>",
            )
    elif step == "restore":
        lib.write_bytes(saved)
        continue
    elif step != "baseline":
        {f.__name__: f for f in (lean, single, idle, narrow, words, direct)}[step]()
    sp.run(["rustfmt", "--edition", "2021", lib, binfile], check=True)
    if step == "narrow":
        saved = lib.read_bytes()
    try:
        measure(step)
    except sp.CalledProcessError as err:
        if err.stderr:
            print(err.stderr.decode(errors="replace")[-1800:])
        raise
