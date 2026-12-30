"""Run from workspace root. The test-only IRQ observations live in disposable copies."""

import json, shutil, sys, tempfile, subprocess as sp
from pathlib import Path as P

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
import run as r
from elftools.elf.elffile import ELFFile

if not __debug__:
    raise RuntimeError("Enable assertions")
r.pin = "b18c2d7cc54a2c61580b3d01bf7dccc76fc3a559"
dest = P("experiments/p13/results")
dest.mkdir(exist_ok=True, parents=True)


def prepare(w):
    r.prepare(w)
    for folder in [
        "foundation",
        "modules",
        "composition",
        "systems/irrigation",
        "systems/smoke",
        "apps/actuator",
        "apps/monitor",
        "apps/gateway",
        "experiments/p8",
    ]:
        shutil.copytree(
            folder,
            w / folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target"),
        )


def execute(w, *cmd, env=r.env):
    return sp.check_output(cmd, cwd=w, env=env, text=True, encoding="utf8")


def machine(w):
    rows = []
    cfg = w / "experiments/p9/check.mjs"
    ref = r.read(P("experiments/p1016/results/recipe.json"))["images"]
    for path in ["word", "batch"]:
        if path == "batch":
            original = cfg.read_text()
            assert original.count('"--features","boot"') == 1
            cfg.write_text(
                original.replace('"--features","boot"', '"--features","boot,batch"')
            )
        env = dict(
            r.env,
            P9_ONLY="arm,pc,p9,gateway"
            + (",monitor,actuator" if path == "word" else ""),
        )
        data = json.loads(
            execute(w, "node", "experiments/p9/check.mjs", r.deps, env=env)
        )["results"]
        assert len(data) == (6 if path == "word" else 2)
        for v in data:
            t, role = v["target"], v["role"]
            (baseline,) = [a for a in ref if a["target"] == t and a["role"] == role]
            assert all(baseline[k] == v[k] for k in ["normalized", "tx", "fragments"])
            img = w / "target" / t / "release" / role
            assert r.sha(img) == v["sha256"]
            with img.open("rb") as f:
                elf = ELFFile(f)
                names = [
                    s.name for s in elf.get_section_by_name(".symtab").iter_symbols()
                ]
                assert not any(
                    "__rust_alloc" in n or n in ("malloc", "free") for n in names
                )
                assert any("4POOL" in n for n in names) == (path == "batch")
                v.update(
                    path=path,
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
            print(t, role, path, v["code"], v["bss"], flush=True)
            rows.append(v)
    r.write(dest / "machine.json", rows)


def paired(w):
    import hashlib

    sys.path.insert(0, "experiments/tools/n21")
    from scope import metrics

    rows = {}
    inputs = [
        "foundation/common/lib.rs",
        "foundation/common/port.rs",
        "composition/src/machine.rs",
        "systems/irrigation/src/monitor.rs",
        "systems/irrigation/src/actuator.rs",
        "systems/irrigation/src/event_port.rs",
    ]
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            r.pin,
            "--",
            "modules",
            "foundation/arm",
            "foundation/ia32",
            "apps",
            "Cargo.lock",
            "Cargo.toml",
        ],
        check=True,
    )
    for stage in ["P12", "P13"]:
        for f in inputs:
            src = (
                sp.check_output(["git", "show", r.pin + ":" + f])
                if stage == "P12"
                else P(f).read_bytes()
            )
            (w / f).write_bytes(src.replace(b"\r\n", b"\n"))
        m = metrics(
            {
                p.relative_to(w)
                .as_posix(): p.read_bytes()
                .replace(b"\r\n", b"\n")
                .split(b"#[cfg(test)]")[0]
                for p in (w / "foundation").rglob("*")
                if p.suffix in (".rs", ".s")
            }
        )
        rows[stage] = {"foundation": m, "images": []}
        for t in ["thumbv7m-none-eabi", "i686-unknown-linux-gnu"]:
            for batch in [False, True]:
                args = ["--bin", "gateway"] if batch else ["--bins"]
                execute(
                    w,
                    "cargo",
                    "build",
                    "--release",
                    "--frozen",
                    "--target",
                    t,
                    "-p",
                    "tt-irrigation",
                    "--features",
                    "boot,batch" if batch else "boot",
                    *args,
                    env=dict(r.env, CARGO_TARGET_DIR=str(w / stage)),
                )
                for role in (
                    ["gateway"] if batch else ["actuator", "monitor", "gateway"]
                ):
                    with (w / stage / t / "release" / role).open("rb") as f:
                        elf = ELFFile(f)
                        code = (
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
                        )
                        rows[stage]["images"].append(
                            dict(
                                target=t,
                                role=role,
                                batch=batch,
                                code=code,
                                bss=elf.get_section_by_name(".bss")["sh_size"],
                                text=hashlib.sha256(
                                    elf.get_section_by_name(".text").data()
                                ).hexdigest(),
                            )
                        )
    assert rows["P12"]["foundation"]["unsafe"] == rows["P13"]["foundation"]["unsafe"]
    r.write(dest / "paired.json", rows)


def host(w):
    report = {}

    def build(root):
        lib = w / "libtt_startup.rlib"
        execute(
            w,
            "rustc",
            "--edition=2021",
            "--crate-type=lib",
            "--crate-name=tt_startup",
            root,
            "-o",
            lib,
        )
        return lib

    def case(label, body, expected=""):
        source = "#![no_std]\n#![forbid(unsafe_code)]\nuse tt_startup::*;\n" + body
        a = sp.run(
            [
                "rustc",
                "--edition=2021",
                "--crate-type=lib",
                "--emit=metadata",
                "--extern",
                f"tt_startup={lib}",
                "-",
            ],
            input=source.encode(),
            capture_output=True,
            cwd=w,
            env=r.env,
        )
        err = a.stderr.decode()
        assert (
            (a.returncode != 0 and expected in err) if expected else a.returncode == 0
        ), (label, err)
        report[label] = expected or "pass"

    old = w / "old.rs"
    old.write_bytes(
        sp.check_output(["git", "show", r.pin + ":foundation/common/lib.rs"])
    )
    lib = build(old)
    export = "fn save(c:Context)->fn()->Option<u8>{c.read}"
    case("P12 copy RX", export)
    lib = build(w / "foundation/common/lib.rs")
    case("P13 copy RX", export, "E0308")
    case(
        "RX two loans",
        "fn pair(c:Context){let a=&mut *c.read;let b=&mut *c.read; a(); b();}",
        "E0499",
    )
    case(
        "RX escape",
        "fn leak(c:Context)->&'static mut dyn FnMut()->Option<u8>{c.read}",
        "lifetime may not live long enough",
    )
    case(
        "RX sequential",
        "fn pair(c:Context){let a=&mut *c.read; a(); let b=&mut *c.read; b();}",
    )
    case("device forgery", "fn new()->Device{Device(())}", "E0423")
    case("device copy", "fn copy(d:Device){let a=d;let b=d;}", "E0382")
    prefix = "struct D; impl Config<1> for D {const STACKS:[usize;1]=[1024];const RX:bool=false;const TIMER:bool=false;} impl Policy for D {fn handle(&mut self,c:Context,_:Trap,_:u32)->Action{Action::Run(c.current,0)}} impl Startup<1> for D {type State=D;fn boot()->D{D} fn main(_:Device)->!{loop{}} "
    case("TX old greet", prefix + "fn greet(_:u32,_:fn(&[u8])){}}", "E0049")
    case(
        "TX borrow",
        prefix + "fn greet(_:u32,send:&mut impl FnMut(&[u8])){send(&[1]);send(&[2]);}}",
    )
    case(
        "TX escape",
        prefix
        + "fn greet(_:u32,send:&mut impl FnMut(&[u8])){fn hold(_: &'static mut dyn FnMut(&[u8])){} hold(send);}}",
        "lifetime may not live long enough",
    )
    graph = json.loads(
        execute(
            w, "cargo", "metadata", "--format-version=1", "--all-features", "--frozen"
        )
    )
    leaves = {
        "demo-monitor",
        "demo-actuator",
        "demo-gateway",
        "tt-modules",
        "tt-startup",
    }
    assert {p["name"] for p in graph["packages"] if not p["dependencies"]} >= leaves
    report["no_dependencies"] = sorted(leaves)
    for name in ("demo-monitor", "demo-gateway", "demo-actuator", "tt-modules"):
        (pkg,) = [p for p in graph["packages"] if p["name"] == name]
        f = P(pkg["manifest_path"]).parent / "src/lib.rs"
        original = f.read_bytes()
        f.write_bytes(original + b"\npub use tt_startup::write as raw_send;\n")
        a = sp.run(
            [
                "cargo",
                "check",
                "--frozen",
                "-p",
                name,
                "--lib",
                "--target",
                "thumbv7m-none-eabi",
            ],
            cwd=w,
            env=r.env,
            capture_output=True,
        )
        assert (
            a.returncode and b"E0432" in a.stderr and b"tt_startup" in a.stderr
        ), a.stderr
        f.write_bytes(original)
        report[name + " reexport"] = "E0432"
    result = execute(
        w,
        "cargo",
        "test",
        "--frozen",
        "-p",
        "tt-composition",
        "--features",
        "machine",
        "--test",
        "machine",
    )
    report["routes"] = result.strip().splitlines()
    r.write(dest / "host.json", report)


def caller(w):
    f = w / "systems/irrigation/src/gateway.rs"
    cfg = w / "experiments/p9/check.mjs"
    source = f.read_text()
    idle = "assert!(Call::<START>"
    worker = "let ticket = rx.request()"
    assert source.count(idle) == source.count(worker) == 1
    f.write_text(
        source.replace(
            idle,
            "assert_eq!(invoke(BIND,0),u32::MAX);assert_eq!(invoke(RECEIVE,0),u32::MAX);"
            + idle,
        ).replace(
            worker,
            "assert_eq!(invoke(START,0),u32::MAX);assert_eq!(invoke(RECEIVE,0),u32::MAX);"
            + worker,
        )
    )
    cfg.write_text(
        cfg.read_text().replace('"--features","boot"', '"--features","boot,batch"')
    )
    rows = json.loads(
        execute(
            w,
            "node",
            "experiments/p9/check.mjs",
            r.deps,
            env=dict(r.env, P9_ONLY="arm,pc,p9,gateway"),
        )
    )["results"]
    assert len(rows) == 2
    for v in rows:
        (ref,) = [
            x
            for x in r.read(P("experiments/p12/results/machine.json"))
            if x["path"] == "batch" and x["target"] == v["target"]
        ]
        assert all(v[k] == ref[k] for k in ["tx", "fragments", "rx"])
    r.write(dest / "caller.json", rows)


def irq(w):
    # Only the temporary P8 register-probe build reads flags. No writes to masks.
    for arch, read in [
        (
            "arm",
            """let mask:u32; let ipsr:u32;
            unsafe { asm!("mrs {}, PRIMASK","mrs {}, IPSR",out(reg) mask,out(reg) ipsr) }
            require(mask==0 && if inside { matches!(ipsr,11|15|22) } else { ipsr==0 });""",
        ),
        (
            "ia32",
            """let flags:u32;
            unsafe { asm!("pushfd","pop {}",out(reg) flags) }
            require((flags & 512 == 0)==inside);""",
        ),
    ]:
        f = w / f"foundation/{arch}/mod.rs"
        s = f.read_text()
        for mark, call in [
            ("let mut marker =", "check_irq(false);"),
            ("require(marker ==", "check_irq(false);"),
            ("pub(super) unsafe fn decode(", None),
        ]:
            assert s.count(mark) == 1
            i = s.index(mark)
            if call is None:
                i = s.index("{", i) + 1
                call = "check_irq(true);"
            s = s[:i] + call + s[i:]
        f.write_text(s + "\nfn check_irq(inside:bool){" + read + "}\n")
    # Exercise the disabled RX path and all reserved IDs from a real task.
    f = w / "systems/smoke/src/events.rs"
    s = f.read_text()
    assert s.count("let Trap::Service(id)") == 1
    s = (
        s.replace(
            "fn handle(&mut self, _: Context", "fn handle(&mut self, ctx: Context"
        )
        .replace(
            "let Trap::Service(id)",
            "assert_eq!((ctx.read)(),None); let Trap::Service(id)",
        )
        .replace(
            "assert_eq!(io.call(Op::Done",
            "for id in 0..16 {assert_eq!(io.call(id,0),u32::MAX);} assert_eq!(io.call(Op::Done",
        )
    )
    f.write_text(s)
    result = json.loads(execute(w, "node", "experiments/p8/check.mjs", r.deps))
    assert len(result) == 4
    r.write(dest / "irq.json", result)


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


for step in sys.argv[1:] or ("host", "machine", "caller", "irq", "audit", "paired"):
    with tempfile.TemporaryDirectory(dir=P.home(), prefix="tt-p13-") as tmp:
        w = P(tmp) / "clean"
        prepare(w)
        globals()[step](w)
