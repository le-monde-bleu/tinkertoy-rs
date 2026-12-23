"""Isolated substitutions and ablations. Never edit the working kernel."""

from bench import *
import ast


def history(name, change):
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        dst = copy(Path(tmp), "P")
        lib = dst / "src/lib.rs"
        if change:
            a, b = change
            assert lib.read_text().count(a) == 1
            lib.write_text(lib.read_text().replace(a, b))
        shutil.copyfile("tools/r31/witness.rs", dst / "src/main.rs")
        out = sp.check_output(
            ["cargo", "run", "--offline", "--quiet"], cwd=dst, text=True
        )
        return list(map(ast.literal_eval, out.splitlines()))


def run():
    base = history("base", None)
    assert base == [
        [1] * 6 + [0, 1, 1, 1, 79],
        [1, 1, 0, 1, 1, 1],
        [1] * 5 + [0, 79],
        [1] * 5 + [79, 0],
    ]
    traces = []
    for j, (name, a, b, pos) in enumerate(
        [
            ("identity", ".find(|l| l.id == id)", ".find(|l| l.id != 0)", 7),
            ("cancel", "self.cancelled = true", "self.access = Free", 3),
            (
                "commit",
                "let result = stage(sample)?;",
                "lane.access = Access::Free; let result = stage(sample)?;",
                7,
            ),
        ]
    ):
        mod = history(name, (a, b))
        for i, (x, y) in enumerate(zip(base, mod, strict=True)):
            first = next(
                (k for k, (v, w) in enumerate(zip(x, y, strict=True), 1) if v != w), 0
            )
            if i == j:
                assert first == pos
            traces.append([name, i, x, y, first])
    table("witness.csv", "fault history baseline actual first", traces)
    lines = []
    for c in "QTEP":
        for mode, a, b in [
            (
                "value",
                "Some(core::mem::take(&mut self.data[i]))",
                "Some(core::mem::take(&mut self.data[i]) ^ 1)",
            ),
            ("overwrite", "self.used.trailing_ones() as usize", "0usize"),
        ]:
            with tempfile.TemporaryDirectory(dir="target") as tmp:
                exe = build(
                    Path(tmp),
                    c,
                    [
                        (
                            "src/contracts/request.rs",
                            "self.0 = [self.0[1], None];",
                            "self.0 = [None,None];",
                        ),
                        ("components/pool/src/lib.rs", a, b),
                    ],
                )
                for k in ["00", *MANUAL]:
                    selected = select(inputs(c, "00"), inputs(c, k))
                    failures = []
                    for u in ALL:
                        r = sp.run(
                            [exe],
                            input=k + " " + u + "\n",
                            text=True,
                            capture_output=True,
                        )
                        if r.returncode:
                            assert "panicked at src" in r.stderr, r.stderr
                            failures.append(u)
                        lines.append(
                            [
                                c,
                                mode,
                                k,
                                u,
                                int(bool(r.returncode)),
                                int(u in selected),
                                int(u in MANUAL.get(k, [])),
                            ]
                        )
                    assert set(failures) <= set(selected) == set(MANUAL.get(k, []))
                    assert ("fifo" in failures) == (k[0] == "1")
                    assert ("pool" in failures) == (k[1] == "1")
    table("faults.csv", "case pool_fault change unit failed model manual", lines)


if __name__ == "__main__":
    assert __debug__
    run()
