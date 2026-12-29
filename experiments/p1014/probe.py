"""Separate diagnostic images for routing, bounds and dead path checks."""

import json
from bench import P, sp, sys, env, tempfile, prepare, folders, shutil, write, arm
from check import ELFFile, deps

dest = P(sys.argv[1])
dest.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix="gw-probe-", dir=P.home()) as tmp:
    w = P(tmp) / "clean"
    prepare(w)
    for d in folders:
        shutil.copytree(
            d, w / d, dirs_exist_ok=True, ignore=shutil.ignore_patterns("target")
        )
    p2 = w / "experiments/p9/read.mjs"
    shutil.copyfile("experiments/p2/check.mjs", p2)
    main = w / "systems/smoke/src/main.rs"
    src = main.read_text()
    checks = {}
    for selected in [False, True]:
        extra = (
            "assert_eq!(tt_startup::read_exact::<2>(), "
            + ('Some(*b"OK")' if selected else "None")
            + ");"
        )
        extra += "assert!(tt_startup::read_exact::<1>().is_none());assert_eq!(io.call(4,0),u32::MAX);"
        s = src.replace('write(b"P2 BOOT', extra + 'write(b"P2 BOOT')
        if selected:
            s = s.replace(
                "impl Policy for Driver {",
                """impl Policy for Driver {
              const REPLY: Option<tt_startup::ReplySource<Self>> =
                Some(|_, id| (id==0).then_some(b"OK"));""",
            )
        main.write_text(s)
        results = json.loads(
            sp.check_output(["node", "experiments/p9/read.mjs", deps], cwd=w, env=env)
        )
        assert len(results["results"]) == 4
        checks["custom" if selected else "absent"] = results["results"]
    path = w / "foundation/common/reply.rs"
    s = path.read_text()
    anchor = "let provide = S::REPLY?;"
    assert s.count(anchor) == 1
    path.write_text(
        s.replace(anchor, anchor + " mark_reply();")
        + "\n#[inline(never)] fn mark_reply(){core::hint::black_box(814u32);}\n"
    )
    for t in [arm, "i686-unknown-linux-gnu"]:
        cmd = ["cargo", "build", "--release", "--frozen", "--target", t]
        sp.run(
            cmd + ["-p", "tt-irrigation", "--features", "boot", "--bins"],
            cwd=w,
            env=env,
            check=True,
        )
        checks[t] = {}
        for role in ["gateway", "monitor", "actuator"]:
            with (w / "target" / t / "release" / role).open("rb") as f:
                e = ELFFile(f)
                present = any(
                    "mark_reply" in s.name
                    for s in e.get_section_by_name(".symtab").iter_symbols()
                )
                assert present == (role == "gateway")
                checks[t][role] = present
        for n in [0, 33]:
            main.write_text(
                src.replace(
                    'write(b"P2 BOOT',
                    f'let _ = tt_startup::read_exact::<{n}>();write(b"P2 BOOT',
                )
            )
            r = sp.run(
                cmd + ["-p", "tt-smoke", "--features", "boot", "--bin", "p2"],
                cwd=w,
                env=env,
                stderr=sp.PIPE,
            )
            assert (
                r.returncode
                and b"E0080" in r.stderr
                and b"N > 0 && N <= 32" in r.stderr
            ), r.stderr
            checks[t][str(n)] = "E0080"
    write(dest / "probe.json", checks)
