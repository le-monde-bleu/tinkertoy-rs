"""Compare mixed-size sends, check emitted paths, reject external dispatch."""

import sys

sys.path.insert(0, "experiments/p1012")
from check import (
    P,
    baseline,
    env,
    deps,
    sp,
    shutil,
    tempfile,
    ELFFile,
    write,
    json,
    sha,
)

here = P("experiments/p1013")
dest = P(sys.argv[1])
dest.mkdir(parents=True, exist_ok=True)
result = {}
with tempfile.TemporaryDirectory(prefix="out-", dir=P.home()) as tmp:
    w = P(tmp) / "clean"
    baseline(w)
    shutil.copy(here / "mixed.mjs", w / "experiments/p9/mixed.mjs")
    main = w / "systems/smoke/src/main.rs"
    text = main.read_text().replace(
        'write(b"P2 BOOT',
        """write(&[]);
        write(&[b'A';1]);
        write(&[b'B';32]);
        write(&[b'C';33]);
        write(&[b'D';65]);
        let slice: &[u8] = &[b'E';8];
        write(slice);
        write(b"P2 BOOT""",
    )
    main.write_text(text)
    for label in ("before", "after"):
        if label == "after":
            for file in (
                "foundation/common/lib.rs",
                "foundation/common/port.rs",
                "systems/irrigation/src/event_port.rs",
            ):
                shutil.copyfile(file, w / file)
        data = json.loads(
            sp.check_output(["node", "experiments/p9/mixed.mjs", deps], cwd=w, env=env)
        )
        for v in data["results"]:
            p = w / "target" / v["target"] / "release" / v["bin"]
            assert sha(p) == v["sha256"]
            with p.open("rb") as f:
                e = ELFFile(f)
                v["code"] = (
                    sum(
                        s["sh_size"]
                        for s in e.iter_sections()
                        if s["sh_flags"] & 2 and s["sh_type"] != "SHT_NOBITS"
                    )
                    if v["target"].startswith("thumb")
                    else sum(
                        s["p_filesz"]
                        for s in e.iter_segments()
                        if s["p_type"] == "PT_LOAD"
                    )
                )
                v["bss"] = e.get_section_by_name(".bss")["sh_size"]
        result[label] = data
        write(dest / (label + ".json"), data)
    assert result["before"]["tests"] == result["after"]["tests"]
    for x, y in zip(
        result["before"]["results"], result["after"]["results"], strict=True
    ):
        assert all(x[k] == y[k] for k in ("target", "bin", "output"))
        print(x["target"], x["bin"], x["code"], y["code"], flush=True)
    port = w / "foundation/common/port.rs"
    source = port.read_text()
    for i, (name, anchor) in enumerate(
        [("array", "write_chunks::<N>(self)"), ("slice", "write_chunks::<32>(self)")]
    ):
        assert source.count(anchor) == 1
        source = source.replace(anchor, f"tag_{name}(); {anchor}")
        source += f"\n#[inline(never)] fn tag_{name}() {{core::hint::black_box({189+i}u32);}}\n"
    port.write_text(source)
    paths = {}
    for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
        main.write_text(text)
        cmd = ["cargo", "build", "--release", "--frozen", "--target", target]
        checks = paths[target] = {}
        for package, features, bins in [
            ("tt-irrigation", "boot", ["monitor", "actuator", "gateway"]),
            ("tt-smoke", "probe", ["p2"]),
        ]:
            build = (
                cmd
                + ["-p", package, "--features", features]
                + [v for b in bins for v in ("--bin", b)]
            )
            sp.run(build, cwd=w, env=env, check=True)
            for role in bins:
                with (w / "target" / target / "release" / role).open("rb") as f:
                    syms = [
                        s.name
                        for s in ELFFile(f)
                        .get_section_by_name(".symtab")
                        .iter_symbols()
                    ]
                    found = [
                        k
                        for k in ("array", "slice")
                        if any("tag_" + k in s for s in syms)
                    ]
                    assert found == {
                        "gateway": ["slice"],
                        "p2": ["array", "slice"],
                    }.get(role, ["array"]), found
                    checks[role] = found
        for extra, code in [
            (
                "struct Foreign; impl tt_startup::port::Output for Foreign {fn send(&self){}}",
                "E0603",
            ),
            ("fn wrong(){write(&[1u16;2]);}", "E0277"),
        ]:
            main.write_text(text + "\n" + extra)
            run = sp.run(build, cwd=w, env=env, stderr=sp.PIPE)
            assert run.returncode and code.encode() in run.stderr, run.stderr
            checks[code] = extra
    write(dest / "paths.json", paths)
