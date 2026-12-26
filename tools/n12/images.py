from observe import P, targets, run, out, json, shutil, sp, sys
import external as ext, tempfile


def save(name, data):
    (out / (a + "-" + name + ".json")).write_text(json.dumps(data, indent=2) + "\n")


def suite(d, prefix):
    base = prefix in ("base", "hand")
    ext.install(d)
    p = P("examples/n12/level")
    shutil.copytree(p, d / p, ignore=shutil.ignore_patterns("target", "cargo-home"))
    if prefix in ("old", "pool", "hand", "base"):
        for name in [
            "Cargo.toml",
            "Cargo.lock",
            "application/Cargo.toml",
            "application/src/lib.rs",
            "application/src/tasks.rs",
            "application/src/tests.rs",
        ]:
            (d / p / name).write_bytes(
                sp.check_output(["git", "show", "f809a80:" + (p / name).as_posix()])
            )
    p = d / p
    lib = p / "application/src/lib.rs"
    if base:
        for f in ["assembly/entry.rs", "assembly/port.rs"]:
            (d / f).write_bytes(sp.check_output(["git", "show", "ff44026:" + f]))
        shutil.copyfile("tools/n12/direct.rs", lib)
        for file in [p / "Cargo.toml", p / "application/Cargo.toml"]:
            txt = file.read_text().replace(
                "components/dispatch/entry.rs", "assembly/entry.rs"
            )
            txt = "\n".join(
                l
                for l in txt.splitlines()
                if not l.startswith(("tt-dispatch", "tt-compose"))
            )
            if file.parent != p:
                txt = txt.replace(
                    "[dependencies]",
                    '[dependencies]\ntt-startup={path="../../../../assembly"}',
                )
            file.write_text(txt.replace('threads=["dep:tt-compose"]', "threads=[]"))
        if prefix == "hand":
            for f in ["composition/src/lib.rs", "composition/Cargo.toml"]:
                dest = d / "components" / f
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(
                    sp.check_output(["git", "show", "ff44026:components/" + f])
                )
            manifest = p / "application/Cargo.toml"
            manifest.write_text(
                manifest.read_text().replace(
                    "[dependencies]",
                    '[dependencies]\ntt-compose={path="../../../../components/composition"}',
                )
            )
            task = lib.with_name("tasks.rs")
            task.write_text(
                task.read_text()
                .split("#[inline(never)]")[0]
                .replace(
                    "use super::{decide, Map, Services, ACK, TAKE};", "use super::Map;"
                )
            )
            lib.write_text(
                lib.read_text()
                .replace(
                    "mod level;",
                    "mod level; mod tasks; struct Map {engine:tasks::Engine}",
                )
                .replace(
                    "io.send(0x73);",
                    "let mut map=Map{engine:tasks::fresh()};io.send(0x73);",
                )
                .replace(
                    "io.yield_now();",
                    "map.activate();assert_eq!(map.engine.current(),Some(1));io.yield_now();map.engine.block().unwrap();assert_eq!(map.engine.current(),Some(0));",
                )
            )
        ext.cargo(p, "generate-lockfile", "--offline")
    else:
        for f in [
            "dispatch/src/lib.rs",
            "dispatch/Cargo.toml",
            "dispatch/entry.rs",
            "composition/src/lib.rs",
            "composition/Cargo.toml",
        ]:
            dest = d / "components" / f
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(P("components") / f, dest)

    # Pre-N17 experiments swap the port. Keep its private machine ABI together.
    if prefix != "fixed":
        for f in ("platforms/arm/board/machine.rs","platforms/ia32/machine.rs","platforms/ia32/pc.rs","platforms/ia32/boot.s"):
            (d/f).write_bytes(sp.check_output(["git","show","3bdef1d:"+f]))
        for f in ("assembly/src/lib.rs","components/dispatch/entry.rs","components/dispatch/src/lib.rs"):
            if (d/f).exists():
                (d/f).write_bytes(sp.check_output(["git","show","3bdef1d:"+f]))
    if prefix in ("old", "pool", "open", "index", "borrow"):
        (d / "assembly/port.rs").write_bytes(
            sp.check_output(["git", "show", "f809a80:assembly/port.rs"])
        )
    if prefix in ("old", "pool"):
        (d / "components/dispatch/src/lib.rs").write_bytes(
            sp.check_output(["git", "show", "f809a80:components/dispatch/src/lib.rs"])
        )
    if prefix == "pool":
        q = d / "components/composition/src/lib.rs"
        q.write_text(q.read_text().replace("Book, FreeList", "Book, FreeList, Fast"))
        t = lib.with_name("tasks.rs")
        t.write_text(
            t.read_text()
            .replace("FreeList<2>", "Fast<64>")
            .replace("FreeList::new(128)", "Fast::new(2)")
        )
        assert "Fast::new(2)" in t.read_text()
    if prefix in ("index", "borrow"):
        q = d / "components/dispatch/src/lib.rs"
        text = q.read_text()
        text = (
            text[: text.index("let Some(b) = S::TABLE")]
            + "let Some(action)=lookup::<S>(r,caller)"
            + text[text.index("else {", text.index("let Some(b) = S::TABLE")) :]
        )
        trial = P("tools/n12/index.rs").read_text()
        if prefix == "borrow":
            trial = trial.replace(
                "= const { index::<S>() }", "= &const { index::<S>() }"
            )
            assert "&const" in trial
        q.write_text(text.replace("b.2", "action") + trial)
    save(prefix + "-inputs", ext.inventory(d))
    opts = ("build", "--release", "--target", targets[a], "--frozen")
    rows = {}
    src = p / "target" / targets[a] / "release/level"
    modes = ["event", "stats", "threads", "threads,stats"]
    if prefix == "hand":
        modes = modes[2:]
    if prefix == "pool":
        modes = ["threads", "threads,stats"]
    if prefix in ("open", "old", "index", "borrow", "fixed"):
        modes += ["coop", "clock", "coop,stats", "clock,stats"]
    if prefix in ("open", "fixed"):
        modes += [
            "lifecycle",
            "lifecycle,stats",
            "lifecycle,coop",
            "lifecycle,clock",
            "lifecycle,coop,stats",
            "lifecycle,clock,stats",
            "extra",
        ]
    for mode in modes:
        if mode == "extra":
            lib.write_text(
                lib.read_text()
                .replace(
                    "Bind(Receive, ALL, Local),",
                    "Bind(Receive, ALL, Local), Bind(Service(44),1,Local),",
                )
                .replace(
                    "Receive => self.received",
                    "Service(44)=>c.reply(value+1), Receive => self.received",
                )
                .replace(
                    "io.send(0x73);", "assert_eq!(io.invoke(44,41),42);io.send(0x73);"
                )
            )
        if mode == "extra":
            assert (
                "io.invoke(44,41)" in lib.read_text()
                and "Service(44)=>c.reply" in lib.read_text()
            )
        args = [] if mode in ("event", "extra") else ["--features", mode]
        ext.cargo(p, *opts, *args)
        composed = bool(list((src.parent / "deps").glob("*tt_compose*")))
        if prefix in ("open", "index", "borrow", "fixed") and mode != "extra":
            assert composed == ("lifecycle" in mode)
        if mode in ("event", "stats"):
            assert not composed
        key = prefix + "-" + mode.replace(",", "-")
        print(key, flush=True)
        thread = mode not in ("event", "extra", "stats")
        rows[mode] = run(a, key, src, "stats" in mode, thread)
        rows[mode]["compiled_compose"] = composed
        print(rows[mode]["sizes"], flush=True)
        save(prefix + "-images", rows)
        if mode == "threads,stats" and prefix == "fixed":
            save("wrap", run(a, "wrap", src, True, True, 43, False))
    if prefix != "fixed":
        return
    source = lib.read_text()
    before = "Bind(Receive, ALL, Local),"
    failures = {}
    for reason, replacement in [
        ("duplicate service", "Bind(Service(READ),1,Local),"),
        ("reserved service", "Bind(Service(4),1,Local),"),
        ("unknown source", "Bind(Unknown,1,Local),"),
        ("invalid caller mask", "Bind(Service(77),0,Local),"),
        ("missing clock", "Bind(Tick,1,Local),"),
        ("missing peer", "Bind(Service(77),1,Park),"),
        ("duplicate timer", "Bind(Tick,1,Local),Bind(Tick,1,Local),"),
        ("unbound interrupt", ""),
    ]:

        lib.write_text(
            source.replace(before, replacement + (before if replacement else ""))
        )
        failures[reason] = ext.cargo(p, *opts, reason=reason)
    lib.write_text(source)
    failures["conflict"] = ext.cargo(
        p, *opts, "--features", "coop,clock", reason="conflicting scheduling sources"
    )
    lib.write_text(source.replace("Bind(Tick, ALL, Choose)", "Bind(Tick, 1, Choose)"))
    failures["invalid interrupt route"] = ext.cargo(
        p, *opts, "--features", "clock", reason="invalid interrupt route"
    )
    task = lib.with_name("tasks.rs")
    task.write_text(
        task.read_text().replace(
            "let packet = io.invoke", "io.send(1);let packet = io.invoke"
        )
    )
    lib.write_text(source)
    failures["worker"] = ext.cargo(p, *opts, "--features", "threads", reason="E0599")
    save("denied", failures)


a = sys.argv[1]
for variant in sys.argv[2:] or [
    "base",
    "hand",
    "old",
    "pool",
    "index",
    "borrow",
    "open",
    "fixed",
]:
    assert variant in [
        "base",
        "hand",
        "old",
        "pool",
        "index",
        "borrow",
        "open",
        "fixed",
    ]
    with tempfile.TemporaryDirectory(dir=P("target").resolve()) as tmp:
        suite(P(tmp), variant)
