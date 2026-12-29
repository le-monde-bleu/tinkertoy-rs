"""Cross the old/new dispatchers with the old/new receive path in an isolated checkout."""

import run
from run import sp, env, json, deps, write, sha
from elftools.elf.elffile import ELFFile


def probe(w, dest, base):
    arm = "thumbv7m-none-eabi"
    pc = "i686-unknown-linux-gnu"
    pkg = w / "systems/irrigation"
    lib = pkg / "src/lib.rs"
    monitor = lib.with_name("monitor.rs")

    def old(p):
        return sp.check_output(
            ["git", "show", run.pin + ":" + p.relative_to(w).as_posix()]
        )

    result = {}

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
        msg = p.stderr.decode("utf8", "replace")
        if err:
            if not p.returncode or err not in msg:
                raise RuntimeError(msg)
            result.setdefault("rejected", []).append(
                next(l for l in msg.splitlines() if err in l)
            )
        elif p.returncode:
            raise RuntimeError(msg)

    def swap(label, paths):
        saved = {p: p.read_bytes() for p in paths}
        for p in paths:
            p.write_bytes(old(p))
        rows = json.loads(
            sp.check_output(
                ["node", "experiments/p9/check.mjs", deps],
                cwd=w,
                env=dict(env, P9_ONLY="arm,pc,p9,monitor,actuator"),
            )
        )["results"]
        assert len(rows) == 4
        for row in rows:
            t, k = row["target"], row["role"]
            ref = next(x for x in base["images"] if (x["target"], x["role"]) == (t, k))
            assert all(row[a] == ref[a] for a in ["tx", "fragments", "normalized"])
            image = w / "target" / t / "release" / k
            assert sha(image) == row["sha256"]
            with image.open("rb") as f:
                elf = ELFFile(f)
                row["code"] = (
                    sum(
                        s["sh_size"]
                        for s in elf.iter_sections()
                        if s["sh_flags"] & 2 and s["sh_type"] != "SHT_NOBITS"
                    )
                    if t == arm
                    else sum(
                        s["p_filesz"]
                        for s in elf.iter_segments()
                        if s["p_type"] == "PT_LOAD"
                    )
                )
        result[label] = rows
        for p, b in saved.items():
            p.write_bytes(b)

    swap(
        "direct_with_receiver",
        [
            monitor,
            lib.with_name("actuator.rs"),
            lib.with_name("event_port.rs"),
            pkg / "Cargo.toml",
        ],
    )
    swap("routed_with_old_input", [lib])
    graph = sp.check_output(
        [
            "cargo",
            "tree",
            "--frozen",
            "-p",
            "tt-composition",
            "--no-default-features",
            "--edges",
            "normal",
            "--prefix",
            "none",
        ],
        cwd=w,
        env=env,
    ).decode()
    result["default_composition"] = [s.split()[0] for s in graph.splitlines()]
    assert "tt-startup" not in graph
    for p, a, b, err in [
        (monitor, "type Key = Op;", "type Key = ();", "From<u8>"),
        (lib, "FrameReceiver<8>", "FrameReceiver<0>", "empty frame"),
    ]:
        src = p.read_text(encoding="utf8")
        assert src.count(a) == 1
        if p == lib:
            # Keep the payload type independent of the actual length to reach const evaluation.
            src0 = src.replace("decode(*frame)", "decode([0; 8])")
        else:
            src0 = src
        p.write_text(src0.replace(a, b), encoding="utf8")
        build(arm, ["monitor"], err)
        p.write_text(src, encoding="utf8")
    for i, (rel, anchor, tag) in enumerate(
        [
            ("composition/src/machine.rs", "match trap {", "route"),
            ("modules/src/services/mod.rs", "while let Some(b) = read()", "frame"),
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
        p.write_text(
            s.replace(anchor, "tag_" + tag + "(); " + anchor)
            + f"\n#[inline(never)] fn tag_{tag}() {{ core::hint::black_box({511+i}u32); }}\n",
            encoding="utf8",
        )
    result["markers"] = {}
    for target in [arm, pc]:
        expected = {
            "monitor": ["route", "frame"],
            "actuator": ["route", "frame"],
            "gateway": ["table"],
        }
        build(target, expected)
        found = result["markers"][target] = {}
        for role in expected:
            with (w / "target" / target / "release" / role).open("rb") as f:
                names = [
                    s.name
                    for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
                ]
                found[role] = [
                    t
                    for t in ["route", "frame", "table"]
                    if any("tag_" + t in s for s in names)
                ]
        assert found == expected, found
    write(dest / "probe.json", result)
    print(result["markers"], result["rejected"])
