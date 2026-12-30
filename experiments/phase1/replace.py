"""Change only Gateway's ready-queue policy in separate temporary copies."""

from run import *

sys.path[:0] = ["experiments/tools", str(deps.parent / ".emu")]
from elftools.elf.elffile import ELFFile

w = P(sys.argv[1]).resolve()
tool = (cpp.parent / "xpack-arm-none-eabi-gcc-11.3.1-1.1/bin").resolve()


def check(cmd, root, environment, needle=None):
    r = sp.run(cmd, cwd=root, env=environment, stdout=sp.PIPE, stderr=sp.STDOUT)
    text = r.stdout.decode(errors="replace")
    if needle:
        diag = [
            l
            for l in text.splitlines()
            if needle in l
            and (
                "error" in l or "trait" in l or "u32: tt_modules::scheduler::Ready" in l
            )
        ]
        assert r.returncode and diag, text[-1700:]
        return diag[0][:230]
    assert not r.returncode, text[-1700:]


with tempfile.TemporaryDirectory(prefix="phase1-swap-", dir=P.home()) as tmp:
    x = P(tmp)
    r = x / "sdk"
    prepare(r)
    shutil.copytree(
        cpp,
        x / "target/ref",
        ignore=shutil.ignore_patterns("*.tar", "EmulationController"),
    )
    p = x / "target/ref/Kernel-Gateway/Sources/ThreadScheduler.hpp"
    text = p.read_text()
    anchor = "struct ThreadScheduler;"
    old = "Scheduler::Policies::FIFO::Normal::LinkedListImp<ThreadControlBlock>"
    assert text.count(old) == text.count(anchor) == 1
    policy = (here / "queue.hpp").read_text()

    def cppbuild(q, fail=None):
        p.write_text(text.replace(anchor, q + "\n" + anchor).replace(old, "ArrayReady"))
        return check(
            [
                sys.executable,
                "-B",
                P("experiments/tools/cpp.py").resolve(),
                "--uart",
                "--resume-idle",
            ],
            x,
            dict(env, PATH=str(tool) + os.pathsep + env["PATH"]),
            fail,
        )

    cppbuild(policy)
    c = x / "target/cpp-uart-idle/gateway.elf"
    dest = r / "results/2026-12-18-acceptance/accept-apps/cpp-uart-gateway.elf"
    shutil.copy(c, dest)
    lib = r / "systems/irrigation/src/lib.rs"
    src = lib.read_text()
    match = "RoundRobin, Fifo<SLOTS>,"
    assert src.count(match) == 1
    lib.write_text(
        src.replace(match, "RoundRobin, tt_modules::scheduler::Linked<SLOTS, 1>,")
    )
    rows = json.loads(
        sp.check_output(
            ["node", "experiments/p9/check.mjs", deps],
            cwd=r,
            env=dict(env, P9_ONLY="arm,p9,cpp,gateway"),
        )
    )["results"]
    for row in rows:
        ref = next(
            v
            for v in read(w / "out/p9.json")["results"]
            if v["target"] == row["target"]
            and v["role"] == row["role"]
            and v["variant"] == row["variant"]
        )
        assert all(row[k] == ref[k] for k in ("tx", "fragments", "rx"))
        img = (
            dest
            if row["variant"] != "p9"
            else r / "target/thumbv7m-none-eabi/release/gateway"
        )
        assert sha(img) == row["sha256"]
        with img.open("rb") as f:
            sections = [s for s in ELFFile(f).iter_sections() if s["sh_flags"] & 2]
            row["flash"] = sum(
                s["sh_size"] for s in sections if s["sh_type"] != "SHT_NOBITS"
            )
            row["static"] = sum(
                s["sh_size"]
                for s in sections
                if 0x20000000 <= s["sh_addr"] < 0x20002000 and s.name != ".stacks"
            )
    lib.write_text(src.replace(match, "RoundRobin, u32,"))
    rust_fail = check(
        [
            "cargo",
            "build",
            "--frozen",
            "--release",
            "--target",
            "thumbv7m-none-eabi",
            "-p",
            "tt-irrigation",
            "--features",
            "boot",
            "--bin",
            "gateway",
        ],
        r,
        env,
        "Ready",
    )
    cpp_fail = cppbuild(policy.replace("next()", "missing_next()"), "next")
    write(w / "out/swap.json", dict(images=rows, rust=rust_fail, cpp=cpp_fail))
