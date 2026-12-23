"""R34 independent labels and evidence invalidation tests. No release flags changed."""

from matrix34 import (
    ROOT,
    table,
    compose,
    m,
    options,
    MODES,
    Path,
    sys,
    tempfile,
    json,
    csv,
    hashlib,
)
from copy import deepcopy
import resource_contracts as rc


def audit(record):
    result = []

    def trial(label, expected, action, reason=""):
        try:
            x = action()
            seen = "allow"
            if isinstance(x, dict) and "contracts" in x:
                g = x["contracts"]["guards"]
                seen = "+".join(g) or "none"
                for item in x["contracts"]["decisions"]:
                    assert all(item.values())
            detail = ""
        except ValueError as exc:
            seen = "deny"
            detail = str(exc)
            assert reason and reason in detail, (label, reason, detail)
        assert seen == expected, (label, seen, expected, detail)
        result.append([label, expected, seen, detail])

    for label, graph, roots, msg in [
        ("self", {"a": ["a"]}, {}, "cycle"),
        ("mutual", {"a": ["b"], "b": ["a"]}, {}, "cycle"),
        (
            "cycle-even-after-false",
            {"a": ["off", "b"], "b": ["a"]},
            {"off": False},
            "cycle",
        ),
        ("unknown", {"a": ["absent"]}, {}, "unknown"),
        ("asserted-and-derived", {"a": ["b"]}, {"a": True, "b": False}, "conflicting"),
        ("empty", {"a": []}, {}, "no evidence"),
    ]:
        trial(label, "deny", lambda: rc.resolve(graph, roots), msg)
    truth = rc.resolve({"a": ["b"], "b": ["ok"]}, {"ok": True})
    assert truth["a"] and truth["b"]
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        root = Path(tmp).resolve()
        app = root / "downstream"
        compose.create("lifecycle", app)

        def assemble(mode="auto", manual=None, withdraw=(), peer=None):
            return compose.checked_plan(app, "arm", mode, peer, manual, withdraw)

        base = compose.plan(app, "arm")
        for fault, reason in [
            ("owner", "duplicate"),
            ("port", "missing"),
            ("edge", "dependency cycle"),
            ("wiring", "conflicts"),
        ]:
            spec = deepcopy(base)
            node = spec["components"][-1]
            if fault == "owner":
                node["state"].append("frames")
            if fault == "port":
                node["requires"].append("absent")
            if fault == "edge":
                node["requires"].append("application")
            if fault == "wiring":
                node["implementation"] = "edge"
            trial("graph-" + fault, "deny", lambda: rc.check(spec, app, "auto"), reason)
        for key, mutation in [
            ("ready", dict(queue="fifo", levels=1)),
            ("book", dict(allocator="fixed")),
            ("init", dict(initializer="frame")),
            ("order", dict(policy="feedback")),
        ]:
            (app / "system.toml").write_text(m.manifest(m.config(mutation)))
            trial(
                "outside-" + key,
                "deny",
                assemble,
                {"init": "publication", "order": "order"}.get(key, "unverified"),
            )
        (app / "system.toml").write_text(m.manifest(m.config({})))
        trial(
            "unknown-withdraw", "deny", lambda: assemble(withdraw=["ghost"]), "unknown"
        )
        trial("manual-required", "deny", lambda: assemble("manual"), "manual")
        trial("no-forced-auto", "deny", lambda: assemble("auto", "none"), "manual")
        trial("no-peer-on-task", "deny", lambda: assemble(peer="drain"), "conflicts")
        trial("trusted-pair", "none", assemble)
        trial("withdraw-ready", "ready", lambda: assemble(withdraw=["ready"]))
        trial("withdraw-book", "book", lambda: assemble(withdraw=["book"]))
        trial(
            "withdraw-both", "book+ready", lambda: assemble(withdraw=["book", "ready"])
        )
        for w in ("ready", "book"):
            trial(
                "illegal-manual-" + w,
                "deny",
                lambda: assemble("manual", "none", [w]),
                "omission",
            )
        # No output file may be emitted when mandatory evidence is absent.
        out = root / "invalid.elf"
        trial(
            "build-blocked",
            "deny",
            lambda: compose.build(
                app, out, mode="manual", manual="none", withdraw=["ready"]
            ),
            "omission",
        )
        assert not out.exists()
        path = app / "src/lib.rs"
        path.write_text(path.read_text(encoding="utf8") + "\n", encoding="utf8")
        trial("same-name-changed", "deny", assemble, "stale")
        app = root / "sensor"
        compose.create("sampler", app)
        cfg = app / "system.toml"
        default = cfg.read_text()
        for protocol, peer in [("OneShot", "single"), ("Draining", "drain")]:
            cfg.write_text(default.replace("Tagged", protocol).replace("true", "false"))
            trial(protocol + "-unknown", "deny", assemble, "assumption")
            trial(
                protocol + "-wrong",
                "deny",
                lambda: assemble(peer="tagged"),
                "conflicts",
            )
            trial(protocol + "-declared", "none", lambda: assemble(peer=peer))
            cfg.write_text(default.replace("Tagged", protocol))
            trial(
                protocol + "-overlap",
                "deny",
                lambda: assemble(peer=peer),
                "overlapping",
            )
        pool = root / "pool"
        compose.create("pool", pool)
        cfg.write_text(default.replace('"slots"', '"external"') + 'backend="../pool"\n')
        code = pool / "src/lib.rs"
        code.write_bytes(Path("sdk/extensions/bitmap.rs").read_bytes())
        trial("known-pool", "none", assemble)
        code.write_text(code.read_text() + "\n")
        trial("changed-pool", "deny", assemble, "stale")
        code.write_bytes(Path("sdk/extensions/bitmap.rs").read_bytes())
        (pool / "build.rs").write_text("fn main(){}")
        trial("unverified-binding", "deny", assemble, "package binding")
    table(ROOT / "diagnostics.csv", "case expected observed reason", result, record)
    print("diagnostics", len(result), "pass")


def provenance(record):
    lock = json.loads(rc.LOCK.read_bytes())
    old = ROOT.parent / "r33"
    previous = json.loads((old / "sha256.json").read_bytes())
    frozen = json.loads((old / "regression/sdk/source.json").read_bytes())
    pins = []
    for group, entries in lock["groups"].items():
        for name, expected in entries.items():
            assert rc.digest(Path(name)) == expected
            # R33 git export recorded raw bytes; compare both canonical newline encodings.
            crlf = (
                Path(name).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            )
            assert frozen[name] in (expected, hashlib.sha256(crlf).hexdigest()), name
            pins.append([group, name, expected])
    assert lock["baseline"] == "a9ea7fa807763f873c3eae5b2570d4509fa9b698"
    required = [
        "boards/matrix.csv",
        "frames.json",
        "migration-host.txt",
        "stack-host.txt",
        "migration-miri.txt",
        "stack-miri.txt",
        "regression/sdk/source.json",
    ]
    for name in required:
        f = old / name
        assert rc.digest(f) == previous[f.as_posix()]
    board = list(csv.DictReader((old / "boards/matrix.csv").read_text().splitlines()))
    for arch in ("arm", "ia32"):
        for mode in ("base", "both"):
            assert sorted(
                [
                    r["case"].split("-")[:3]
                    for r in board
                    if r["arch"] == arch and r["case"].endswith("-" + mode)
                ]
            ) == sorted(lock["pairs"])
    table(ROOT / "pins.csv", "group file sha256", pins, record)
    print("pins", len(pins), "pass")


def dependency_matrix(record):
    rows = []
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        app = Path(tmp).resolve() / "system"
        compose.create("lifecycle", app)
        for q in ("lazy", "linked"):
            for b in ("free_list", "buddy"):
                for end in ("kill", "terminate"):
                    paired = (q == "lazy" and b == "free_list") or (
                        end == "terminate" and (b == "free_list" or q == "lazy")
                    )
                    (app / "system.toml").write_text(
                        m.manifest(m.config(dict(queue=q, allocator=b, exit=end)))
                    )
                    for w in [[], ["ready"], ["book"], ["ready", "book"]]:
                        minimum = set(w) if paired else {"ready", "book"}
                        for mode, manual, chosen in [
                            ("full", None, {"ready", "book"}),
                            ("auto", None, minimum),
                            ("manual", "none", set()),
                            ("manual", "ready", {"ready"}),
                            ("manual", "book", {"book"}),
                            ("manual", "both", {"ready", "book"}),
                        ]:
                            legal = minimum <= chosen
                            try:
                                d = compose.checked_plan(
                                    app, "arm", mode, None, manual, w
                                )
                                assert set(d["contracts"]["guards"]) == chosen
                                for k in ["ready", "book"]:
                                    assert (
                                        ("Checked" + k.title()) in d["assembly"]
                                    ) == (k in chosen)
                                ok = True
                            except ValueError as e:
                                assert "omission" in str(e), e
                                ok = False
                            assert ok == legal
                            rows.append(
                                [
                                    q,
                                    b,
                                    end,
                                    "+".join(w) or "-",
                                    mode,
                                    manual or "-",
                                    int(legal),
                                    int(ok),
                                ]
                            )
    table(
        ROOT / "selection.csv",
        "queue book exit withdrawn mode manual expected accepted",
        rows,
        record,
    )
    print("selection", len(rows), "pass")


if __name__ == "__main__":
    assert __debug__
    for op in (audit, provenance, dependency_matrix):
        op("--record" in sys.argv)
