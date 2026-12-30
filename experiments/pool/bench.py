"""Gateway-only clean differential builds. Run from checkout root."""

import sys, subprocess as sp, shutil, json, tempfile
from pathlib import Path as P

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu", "tools/n21"]
import run as r
from elftools.elf.elffile import ELFFile
from scope import metrics

assertions = __debug__
if not assertions:
    raise SystemExit("enable assertions")
p16 = "d80a3031f2699240b89328933f01878217915f26"
p14 = "07be44d1c2fc652d03aea710e930a292bf2cc01d"
arm = "thumbv7m-none-eabi"
pc = "i686-unknown-linux-gnu"


def stage(w, mode):
    r.pin = p14 if mode == "p14" else p16
    r.prepare(w)
    if mode in ["pool", "linked"]:
        for path in ["lib.rs", "gateway.rs", "gateway/pool.rs"]:
            src = P("systems/irrigation/src") / path
            (w / src).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, w / src)
        if mode == "linked":
            f = w / "systems/irrigation/src/lib.rs"
            s = f.read_text()
            assert s.count("RoundRobin, Fifo<SLOTS>,") == 1
            f.write_text(
                s.replace(
                    "RoundRobin, Fifo<SLOTS>,",
                    "RoundRobin, tt_modules::scheduler::Linked<SLOTS,1>,",
                )
            )


def build(w, mode):
    stage(w, mode)
    out = w / "out"
    env = dict(r.env, P9_ONLY="arm,pc,p9,gateway" + (",cpp" if mode == "p16" else ""))
    data = json.loads(
        sp.check_output(["node", "experiments/p9/check.mjs", r.deps], env=env, cwd=w)
    )
    rows = data["results"]
    assert len(rows) == (3 if mode == "p16" else 2)
    r.write(out / "p9.json", data)
    if mode != "linked":
        sp.run(
            [sys.executable, "-B", "experiments/p10/trace.py", w], check=True, env=r.env
        )
    for x in rows:
        t = x["target"]
        rust = x["variant"] == "p9"
        img = w / (
            "target/" + t + "/release/gateway"
            if rust
            else "results/2026-12-18-acceptance/accept-apps/cpp-uart-gateway.elf"
        )
        assert r.sha(img) == x["sha256"]
        with img.open("rb") as f:
            e = ELFFile(f)
            if rust:
                assert not any(
                    s.name
                    in (
                        "malloc",
                        "free",
                        "__rust_alloc",
                        "__rust_realloc",
                        "__rust_alloc_zeroed",
                    )
                    for s in e.get_section_by_name(".symtab").iter_symbols()
                )
            x["code"] = (
                sum(
                    s["sh_size"]
                    for s in e.iter_sections()
                    if s["sh_flags"] & 2 and s["sh_type"] != "SHT_NOBITS"
                )
                if t == arm
                else sum(
                    s["p_filesz"] for s in e.iter_segments() if s["p_type"] == "PT_LOAD"
                )
            )
            x["ram"] = (
                sum(
                    s["sh_size"]
                    for s in e.iter_sections()
                    if s["sh_flags"] & 2
                    and 0x20000000 <= s["sh_addr"] < 0x20002000
                    and s.name != ".stacks"
                )
                if t == arm
                else e.get_section_by_name(".bss")["sh_size"]
            )
        print(mode, t, x["variant"], x["code"], x["ram"], x["sha256"][:9], flush=True)
    for name, dirs in [
        ("core", ["modules/src", "foundation", "composition/src"]),
        ("wiring", ["systems/irrigation/src"]),
    ]:
        data[name] = metrics(
            {
                p.relative_to(w)
                .as_posix(): p.read_bytes()
                .replace(b"\r\n", b"\n")
                .split(b"#[cfg(test)]")[0]
                for d in dirs
                for p in (w / d).rglob("*")
                if p.suffix in (".rs", ".s") and "tests" not in p.parts
            }
        )
    r.write(out / "images.json", data)


def tests(w):
    tests = w / "systems/irrigation/tests"
    tests.mkdir(exist_ok=True)
    shutil.copyfile("systems/irrigation/tests/roles.rs", tests / "roles.rs")
    shutil.copyfile("systems/irrigation/tests/pool.rs", tests / "pool.rs")
    for label, args in [
        (
            "host",
            ["test", "--workspace", "--features", "tt-composition/machine", "--tests"],
        ),
        (
            "miri",
            [
                "+nightly-2025-02-01",
                "miri",
                "test",
                "-p",
                "tt-irrigation",
                "--test",
                "pool",
                "--test",
                "roles",
            ],
        ),
    ]:
        data = sp.check_output(
            ["cargo", *args, "--frozen"], env=r.env, cwd=w, timeout=360
        )
        (w / "out" / (label + ".txt")).write_bytes(
            data.replace(b"\r\n", b"\n").rstrip() + b"\n"
        )
        print(label, data.count(b" ... ok"), flush=True)
    f = tests / "pool.rs"
    f.write_text(
        f.read_text()
        + """
fn duplicate(w:pool::Writer) { w.publish(); w.publish(); }
"""
    )
    try:
        res = sp.run(
            [
                "cargo",
                "check",
                "--frozen",
                "-p",
                "tt-irrigation",
                "--test",
                "pool",
                "--test",
                "roles",
            ],
            cwd=w,
            capture_output=True,
            env=r.env,
        )
        assert (
            res.returncode and b"E0382" in res.stderr and b"moved value" in res.stderr
        ), res.stderr
        (w / "out/rejection.txt").write_text(
            next(l for l in res.stderr.decode().splitlines() if "error[E0382]" in l)
            + "\n",
            newline="\n",
        )
    finally:
        shutil.copyfile("systems/irrigation/tests/pool.rs", f)


def audit(w):
    src = (
        P("experiments/p1011/audit.py")
        .read_text()
        .replace('P("experiments/p1011")', 'P("out")')
        .replace('"../tinkertoy-rs-open/.emu"', repr(str(r.deps.parent / ".emu")))
    )
    sp.run(
        [sys.executable, "-B", "-", "after"],
        input=src.encode(),
        cwd=w,
        env=r.env,
        check=True,
    )


def perf(root):
    w = root / "pool0"
    src = P("experiments/phase1/perf.py").read_text()
    src = src.replace(
        "from run import",
        'import sys\nsys.path.insert(0,"experiments/phase1")\nfrom run import',
    )
    src = src.replace(
        "    rust=w /",
        """    p14=w.parent/"p1400/target/thumbv7m-none-eabi/release/gateway",
    p16=w.parent/"p1600/target/thumbv7m-none-eabi/release/gateway",
    pool=w /""",
    )
    src = src.replace(
        '        for label in ["cpp", "rust"] if block % 2 == 0 else ["rust", "cpp"]:',
        """        order=list(images)
        j=(block//2)%4
        order=order[j:]+order[:j]
        for label in order if block%2==0 else order[::-1]:""",
    )
    assert "p1400" in src and "order=list" in src
    sp.run(
        [sys.executable, "-B", "-", w, "guest", "rtt"],
        input=src.encode(),
        env=r.env,
        check=True,
    )


def archive(root, dest):
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            p16,
            "--",
            "Cargo.lock",
            "Cargo.toml",
            "foundation",
            "modules",
            "composition",
            "apps",
            "systems/irrigation/Cargo.toml",
        ],
        check=True,
    )
    dest.mkdir(parents=True)
    for mode in ["pool", "p16", "p14", "linked"]:
        folder = root / mode.ljust(5, "0") / "out"
        for name in ["images.json", "inputs.json"]:
            shutil.copyfile(folder / name, dest / (mode + "-" + name))
        if mode != "linked":
            for suffix in ["json", "gz"]:
                shutil.copyfile(
                    folder / ("p9-gateway." + suffix), dest / (mode + "-sp." + suffix)
                )
                if mode == "p16":
                    shutil.copyfile(
                        folder / ("cpp-gateway." + suffix), dest / ("cpp-sp." + suffix)
                    )
    w = root / "pool0"
    for name in [
        "guest.json",
        "rtt.json",
        "lcs-after.json",
        "host.txt",
        "miri.txt",
        "rejection.txt",
    ]:
        shutil.copyfile(w / "out" / name, dest / name)
    digests = {}
    for rel in (
        "src/gateway/pool.rs",
        "src/lib.rs",
        "src/gateway.rs",
        "tests/pool.rs",
        "tests/roles.rs",
    ):
        p = P("systems/irrigation") / rel
        assert r.sha(w / p) == r.sha(p)
        digests[p.as_posix()] = r.hashlib.sha256(
            p.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
    for p in (w / "foundation").rglob("*"):
        if p.is_file():
            rel = p.relative_to(w)
            assert p.read_bytes() == (root / "p1600" / rel).read_bytes()
            digests[rel.as_posix()] = r.hashlib.sha256(
                p.read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
    r.write(dest / "sources.json", digests)
    sp.run(
        [sys.executable, "-B", P(__file__).with_name("verify.py"), dest],
        check=True,
        env=r.env,
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: bench.py NEW_RESULTS_DIRECTORY")
    dst = P(sys.argv[1]).resolve()
    if dst.exists():
        raise FileExistsError(dst)
    with tempfile.TemporaryDirectory(dir=P.home(), prefix="act-") as tmp:
        root = P(tmp)
        for mode in ["pool", "p16", "p14", "linked"]:
            build(root / mode.ljust(5, "0"), mode)
        perf(root)
        audit(root / "pool0")
        tests(root / "pool0")
        archive(root, dst)
