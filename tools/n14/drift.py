"""All changes are confined to the disposable downstream kit."""

from pathlib import Path as P
import os


def test(root, build, write, pin, receipt):
    results = {}

    def change(name, file, mutate):
        path = root / file
        base = path.read_bytes() if path.exists() else None
        new = mutate(base.decode() if base is not None else "")
        assert (new.encode() if new is not None else None) != base
        try:
            if new is None:
                path.unlink()
            else:
                path.write_text(new, newline="\n")
            if name in ("add", "same_package"):
                os.utime(path, (1000000000, 1000000000))
            results[name] = [
                build("auto", "keep:unmatched"),
                build("manual", "", "manual omission lacks proof"),
            ]
        finally:
            if base is None:
                path.unlink()
            else:
                path.write_bytes(base)
        assert build("auto", "omit") == clean
        write("drift", results)

    clean = build("auto", "omit")
    assert build("auto", "omit") == clean
    results["hot"] = clean
    app = P("examples/n13/level/application/src/lib.rs")
    change(
        "edge",
        app,
        lambda x: x.replace("Service(READ), 1, Local", "Service(READ), 3, Local"),
    )
    change(
        "instance",
        app,
        lambda x: x.replace(
            "let mut t = Domain::new",
            "let _other = Domain::new(FreeList::<2>::new(256), 256, Linked::default()).unwrap();\n            let mut t = Domain::new",
        ),
    )
    change("capacity", app, lambda x: x.replace("new(256), 256", "new(264), 264"))
    change(
        "same_package",
        "src/scheduling/scheduler.rs",
        lambda x: x.replace(
            ".find_map(|(l, q)| q.head.map(|id| (l, id)))",
            ".filter_map(|(l, q)| q.head.map(|id| (l, id))).next()",
        ),
    )
    change(
        "add", "components/protection/src/extra.rs", lambda x: "// new provider input\n"
    )
    change("remove", "components/protection/tests/exhaustion.rs", lambda x: None)
    change("lock", "examples/n14/level/Cargo.lock", lambda x: x + "\n# drift\n")
    change("missing", pin, lambda x: None)
    change("duplicate", pin, lambda x: x + x)
    change("stale", receipt, lambda x: x + "expired\n")
    change(
        "other_target",
        receipt,
        lambda x: next(
            f for f in (root / receipt).parent.glob("*.txt") if f.name != receipt.name
        ).read_text(),
    )
    for flags, reason in [
        ("manual,auto", "invalid mode"),
        ("auto,ready", "unexpected manual set"),
    ]:
        results[flags] = build(flags, "", reason)
    results["cfg"] = build(
        "auto", "", "unexpected flags", {"RUSTFLAGS": "--cfg=n6_omit_ready"}
    )
    write("drift", results)
