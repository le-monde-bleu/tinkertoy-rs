"""Two independent kits. The baseline contains no tt-compose dependency."""

import os, sys, shutil, tempfile, json, gzip
from pathlib import Path as P

sys.path.insert(0, "tools/n10")
import external as ext
from boot import sha, board, measure
import active_trace as at, active_report as ar

assert __debug__
out = P(os.environ.get("TT_REPLAY_OUT", "results/open-assembly/n11"))
out.mkdir(exist_ok=True, parents=True)
a = sys.argv[1]
target = ext.targets[a]


def save(name, x):
    (out / (a + "-" + name + ".json")).write_text(
        json.dumps(x, indent=2, sort_keys=True) + "\n", newline="\n"
    )


def setup(base, mode):
    d = base / mode
    kit = d / "kit"
    ext.install(kit)
    if mode not in ("base", "hand"):
        for f in ["Cargo.toml", "src/lib.rs"]:
            src = P("components/composition") / f
            (kit / src).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, kit / src)
    if mode in ("tune", "init", "size"):
        f = kit / "components/composition/src/lib.rs"
        s = (
            f.read_text()
            .replace("Pool, Rejected, Sampler", "Pool, Sampler")
            .split("// Share the cold")[0]
            .rstrip()
            + "\n"
        )
        s = s.replace("require(self.levels", "assert!(self.levels").replace(
            "    #[inline(always)]\n    pub fn new(", "    pub fn new("
        )
        import re

        s = re.sub(
            r"self.levels\s*\.get\(id\)\s*\.copied\(\)\s*\.flatten\(\)\s*\.unwrap_or_else\(\|\| invalid\(\)\)",
            'self.levels.get(id).copied().flatten().expect("not ready")',
            s,
        )
        f.write_bytes(s.encode())
    if mode == "size":
        s = f.read_text().replace("assert!(self.levels", "require(self.levels")
        s = s.replace(
            'self.levels.get(id).copied().flatten().expect("not ready")',
            "self.levels.get(id).copied().flatten().unwrap_or_else(||invalid())",
        )
        s = s.replace("    pub fn new(", "    #[inline(always)]\n    pub fn new(")
        f.write_text(
            s
            + '\n#[cold] #[inline(never)] fn invalid()->!{panic!("not ready")}\n#[inline(always)] fn require(ok:bool){if !ok{invalid()}}\n'
        )
    if mode == "tune":
        f = kit / "components/composition/src/lib.rs"
        s = f.read_text()
        for pat in ["fn push(", "fn remove(", "fn top("]:
            s = s.replace(pat, "#[inline(never)]\n    " + pat)
        s = s.replace("assert!(self.levels", "require(self.levels")
        f.write_text(s + "\n#[inline(never)]\nfn require(ok:bool){assert!(ok)}\n")
    p = d / "examples/n11/relay"
    shutil.copytree(
        "examples/n11/relay", p, ignore=shutil.ignore_patterns("target", "cargo-home")
    )
    if mode in ("base", "hand"):
        m = p / "application/Cargo.toml"
        m.write_text(
            m.read_text().replace(
                'tt-compose={path="../../../../components/composition"}',
                'tinkertoy-rs={path="../../../.."}',
            )
        )
        lib = p / "application/src/lib.rs"
        code = (
            lib.read_text()
            .replace("use tt_compose::*;", P("tools/n11/baseline.rs").read_text())
            .replace("tt_compose::Event", "Event")
            .replace("Create=>Local", "Create=>Raw")
        )
        i = code.index("type Engine = Lifecycle")
        code = code[:i] + code[code.index('#[cfg(not(feature = "pipeline"))]', i) :]
        code = code.replace(
            "pipeline::<Registry<3>, Ring<Job>, Slots, Pair>(&mut bytes)",
            "(Inbox::<Registry<3>,Ring<Job>,Slots>::default(),Sampler::<OneShot,Ring<()>,{u32::MAX},Pair>::new(&mut bytes))",
        )
        assert "pipeline::" not in code and "tt_compose" not in code
        if mode == "hand":
            assert "Some(_) => Higher::run(s, e)," in code
            code = (
                code.replace("Policy, Storage>", "Policy, Hand>")
                .replace("Policy, Storage::default()", "Policy, Hand::default()")
                .replace(
                    "Some(_) => Higher::run(s, e),",
                    "Some(id) if id == e.0 && running.is_none_or(|(_,p)|e.1>p) => Higher::run(s,e), _ => Err(tinkertoy_rs::scheduler::Error::InvalidTask),",
                )
            )
            assert "Policy, Hand>" in code and "Policy, Hand::default()" in code
            code += P("tools/n11/hand.rs").read_text()
        lib.write_text(code)
    for manifest in [p / "Cargo.toml", p / "application/Cargo.toml"]:
        prefix = (
            "../../../../" if manifest.parent.name == "application" else "../../../"
        )
        manifest.write_text(
            manifest.read_text()
            .replace(prefix, prefix + "kit/")
            .replace(prefix[:-1] + '"', prefix + 'kit"')
        )
    if mode in ("base", "hand"):
        ext.cargo(p, "generate-lockfile", "--offline")
    return p, kit


variants = [
    "default",
    "priority",
    "array",
    "priority,array",
    "compact",
    "pipeline",
    "pipeline,array",
]


def run(p, v, mode):
    flags = ["build", "--release", "--frozen", "--target", target]
    if v != "default":
        flags += ["--features", v]
    ext.cargo(p, *flags)
    src = p / "target" / target / "release/relay"
    k = "n11-" + a + "-" + mode + "-" + v.replace(",", "-")
    dest = P("target") / k / "monitor.elf"
    dest.parent.mkdir(exist_ok=True)
    shutil.copyfile(src, dest)
    with dest.open("rb") as f:
        e = board.ELFFile(f)
        sections = {s.name: s.data_size for s in e.iter_sections() if s["sh_flags"] & 2}
        symbols = {
            s.name: s["st_size"]
            for s in e.get_section_by_name(".symtab").iter_symbols()
            if s["st_info"]["type"] == "STT_FUNC"
        }
        assert not any("rust_alloc" in n for n in symbols)
    from expected import trace

    data = trace(v)
    probe = None
    if a == "arm":
        meta = at.describe("rust", "monitor", k)
        meta["role"] = "pipeline"
        probe = at.Trace(dest.parent, meta)
        meta["icount"] = probe.icount = "shift=3,sleep=off"
        probe.startup_delay = 0.02
    with (
        board.device(k, "monitor", probe=probe) if probe else board.pc("pipeline", dest)
    ) as sock:
        sock.settimeout(25)
        history = board.receive(sock, data)
    assert data == history and sha(src) == sha(dest)
    if probe:
        shutil.copyfile(probe.snapshot, dest.with_suffix(".ram"))
    rec = dict(
        trace=data.hex(),
        sha=sha(dest),
        sizes=measure(dest, a),
        sections=sections,
        symbols=symbols,
    )
    if probe:
        raw = probe.path.read_bytes()
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        rec.update(meta=meta, active=ar.replay(meta, raw))
        (out / (k + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
    return rec


def reject(p):
    lib = p / "application/src/lib.rs"
    original = lib.read_text()
    errors = {}
    for case, old, new, key in [
        ("wake", "Wake=>Standard,", "", "Wake"),
        ("tick", "impl Route<Tick>", "#[cfg(any())] impl Route<Tick>", "Tick"),
        (
            "private",
            "let mut t = fresh();",
            "let mut t = fresh();let _ = &mut t.0;",
            "E0616",
        ),
        ("storage", "impl Fits<2, 4>", "impl Fits<1, 4>", "Fits<2, 4>"),
    ]:
        assert old in original
        lib.write_text(original.replace(old, new))
        errors[case] = ext.cargo(
            p,
            "build",
            "--release",
            "--target",
            target,
            "--features",
            "array",
            "--frozen",
            reason=key,
        )
        lib.write_text(original)
    save("rejects", errors)


with tempfile.TemporaryDirectory(dir=P.home(), prefix="tt relay ") as temp:
    for mode in sys.argv[2:] or ["open", "base", "hand"]:
        p, kit = setup(P(temp), mode)
        before = ext.inventory(kit)
        records = {}
        for v in (
            ["default", "priority,array", "pipeline"]
            if mode in ("tune", "size")
            else variants
        ):
            r = run(p, v, mode)
            print(a, mode, v, r["sizes"], flush=True)
            records[v] = r
            save(mode, records)
        if mode == "open":
            reject(p)
        assert before == ext.inventory(kit)
        save(mode + "-kit", before)
