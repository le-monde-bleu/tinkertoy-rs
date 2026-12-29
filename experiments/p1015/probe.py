"""Temporary substitution and pruning probes. Never patch the worktree."""

import sys

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
import run as r
from run import P, env, deps, sp, tempfile, shutil, json, read, write
from elftools.elf.elffile import ELFFile

r.pin = "5a6c8c7e7ce31b2c6b75919f4ffa6acd8ee90f7d"
dest = P(sys.argv[1])
base = read(P("experiments/p1013/results/unified.json"))
if not __debug__:
    raise SystemExit("assertions required")
with tempfile.TemporaryDirectory(dir=P.home(), prefix="act-") as tmp:
    w = P(tmp) / "clean"
    r.prepare(w)
    for d in ["modules/src", "systems/irrigation/src", "composition/src"]:
        shutil.copytree(d, w / d, dirs_exist_ok=True)
    lib = w / "systems/irrigation/src/lib.rs"
    old = lib.read_text(encoding="utf8")
    anchor = "RoundRobin, Fifo<SLOTS>,"
    assert old.count(anchor) == 1

    def swap(t):
        lib.write_text(old.replace(anchor, "RoundRobin, " + t + ","), encoding="utf8")

    swap("tt_modules::scheduler::Linked<SLOTS, 1>")
    rows = json.loads(
        sp.check_output(
            ["node", "experiments/p9/check.mjs", deps],
            cwd=w,
            env=dict(env, P9_ONLY="arm,pc,p9,gateway"),
        )
    )["results"]
    assert len(rows) == 2
    for v in rows:
        ref = next(
            x
            for x in base["images"]
            if x["target"] == v["target"] and x["role"] == "gateway"
        )
        assert all(v[k] == ref[k] for k in ("tx", "fragments", "rx"))
    result = dict(linked=rows, rejected=[], markers={})

    def build(target, bins, err=None):
        cmd = [
            "cargo",
            "build",
            "--frozen",
            "--release",
            "-p",
            "tt-irrigation",
            "--features",
            "boot",
            "--target",
            target,
        ]
        p = sp.run(
            cmd + [s for b in bins for s in ("--bin", b)],
            cwd=w,
            env=env,
            stderr=sp.PIPE,
        )
        if err:
            text = p.stderr.decode("utf8", "replace")
            if not p.returncode or err not in text:
                raise RuntimeError(text)
            result["rejected"].append(
                [bins, err, next(l for l in text.splitlines() if err in l)]
            )
        elif p.returncode:
            raise RuntimeError(p.stderr)

    arm = "thumbv7m-none-eabi"
    swap("u32")
    build(arm, ["gateway"], "Ready")
    lib.write_text(old, encoding="utf8")
    monitor = lib.with_name("monitor.rs")
    s = monitor.read_text(encoding="utf8")
    assert "    finish;" in s
    monitor.write_text(
        s.replace("    finish;", "    returns;") + "\n" + "fn returns() {}",
        encoding="utf8",
    )
    build(arm, ["monitor"], "mismatched types")
    monitor.write_text(s, encoding="utf8")
    for i, (rel, anchor, tag) in enumerate(
        [
            ("composition/src/lib.rs", "let (): () = $body;", "event"),
            (
                "modules/src/dispatcher.rs",
                "dispatch_with(self, state, Request",
                "table",
            ),
        ]
    ):
        p = w / rel
        s = p.read_text(encoding="utf8")
        assert s.count(anchor) == 1
        call = ("$crate::" if i == 0 else "") + "tag_" + tag + "(); "
        p.write_text(
            s.replace(anchor, call + anchor)
            + f"\n#[inline(never)] pub fn tag_{tag}() {{ core::hint::black_box({411+i}u32); }}\n",
            encoding="utf8",
        )
    for target in [arm, "i686-unknown-linux-gnu"]:
        expected = {"monitor": ["event"], "actuator": ["event"], "gateway": ["table"]}
        build(target, expected)
        found = result["markers"][target] = {}
        for role in expected:
            with (w / "target" / target / "release" / role).open("rb") as f:
                names = [
                    s.name
                    for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
                ]
                found[role] = [
                    t for t in ["event", "table"] if any("tag_" + t in s for s in names)
                ]
        assert found == expected, found
    write(dest / "probe.json", result)
    print(result["markers"], result["rejected"])
