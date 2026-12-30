"""Rebuild the frozen P10.16 archive. Run from the repository root with assertions on."""

from pathlib import Path as P
import sys, subprocess as sp, shutil, tempfile

sys.path.insert(0, "experiments/phase1")
import run as r

r.pin = "d80a3031f2699240b89328933f01878217915f26"
if not __debug__:
    raise SystemExit("assertions required")
if len(sys.argv) == 2:
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            r.pin,
            "--",
            "experiments/tools",
            "experiments/phase1",
            "experiments/compare",
            "experiments/p10",
            "experiments/p1010",
            "experiments/p1011",
            "experiments/p1015",
            "experiments/p1016",
            "systems",
            "apps",
            "foundation",
            "composition",
            "modules",
        ],
        check=True,
    )
    dest = P(sys.argv[1]).resolve()
    if dest.exists():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=P.home(), prefix="act-") as tmp:
        root = P(tmp)
        for folder, steps in [
            ("clean", "base path swap perf extra"),
            ("suite", "suite audit"),
            ("components", "components"),
            ("clean", "probes collect"),
        ]:
            sp.run(
                [sys.executable, "-B", __file__, root / folder, *steps.split()],
                env=r.env,
                check=True,
            )
        records = root / "clean/out"
        sp.run(
            [sys.executable, "-B", P(__file__).with_name("verify.py"), records],
            env=r.env,
            check=True,
        )
        shutil.copytree(records, dest)
    raise SystemExit(0)
w = P(sys.argv[1]).resolve()
out = w / "out"


def call(file, *args):
    sp.run(
        [sys.executable, "-B", "experiments/" + file + ".py", w, *args],
        check=True,
        env=r.env,
    )


if "base" in sys.argv:
    r.prepare(w)
    with (out / "host.txt").open("w") as f:
        sp.run(
            [
                "cargo",
                "test",
                "--workspace",
                "--features",
                "tt-composition/machine",
                "--frozen",
            ],
            check=True,
            cwd=w,
            stdout=f,
            env=r.env,
        )
    r.compare(w)
if "swap" in sys.argv or "path" in sys.argv:
    import runpy

    for mode, name in [("path", "pathcheck"), ("swap", "replace")]:
        if mode in sys.argv:
            orig = sys.argv
            sys.argv = [sys.argv[0], str(w)]
            path = P("experiments/phase1/" + name + ".py")
            if mode == "path":
                path = w / "paths.py"
                path.write_text(
                    (r.here / "pathcheck.py")
                    .read_text()
                    .replace("dir=w.parent,", "dir=w.parent.parent,")
                    .replace("len(w.name)", "len(str(w.relative_to(w.parent.parent)))")
                )
            runpy.run_path(str(path), run_name="__main__")
            sys.argv = orig
if "perf" in sys.argv:
    call("phase1/report")
    call("compare/loop", "cpp", "rust")
    call("phase1/perf", "rtt", "guest")
if "suite" in sys.argv or "components" in sys.argv:
    r.prepare(w)
    import tarfile, io

    paths = [
        "experiments/" + p
        for p in "target_table.py p2 p3 p4 p5 p6 p7 p8 p96 p9".split()
    ]
    with tarfile.open(
        fileobj=io.BytesIO(sp.check_output(["git", "archive", r.pin, *paths]))
    ) as t:
        t.extractall(w, filter="data")
    failures = []
    for name, args in [
        (
            "miri",
            [
                "cargo",
                "+nightly-2025-02-01",
                "miri",
                "test",
                "--workspace",
                "--features",
                "tt-composition/machine",
                "--lib",
                "--tests",
                "--frozen",
            ],
        ),
        *[
            (p.split("/")[0], [sys.executable, "-B", "experiments/" + p + ".py"])
            for p in ("p4/check", "p5/check", "p6/check", "p7/external", "p96/check")
        ],
        *[
            (p + "-machine", ["node", "experiments/" + p + "/check.mjs", r.deps])
            for p in ("p2", "p7", "p8")
        ],
    ]:
        if ("components" in sys.argv) != (name in ("p4", "p5", "p6", "p7")):
            continue
        suffix = ".json" if name.endswith("machine") else ".txt"
        dst = out / (name + suffix)
        env = dict(
            r.env,
            GIT_DIR=sp.check_output(["git", "rev-parse", "--absolute-git-dir"])
            .decode()
            .strip(),
            GIT_WORK_TREE=str(w),
        )
        res = sp.run(args, cwd=w, env=env, capture_output=True)
        print(name, res.returncode, flush=True)
        if res.returncode:
            failures.append(name)
            print(
                (res.stdout + res.stderr).decode("utf8", "replace")[-1200:], flush=True
            )
        else:
            dst.write_bytes(res.stdout.replace(b"\r\n", b"\n"))
    assert not failures, failures
if "probes" in sys.argv:
    sys.path[:0] = ["experiments/p1016", str(r.deps.parent / ".emu")]
    from recipe_probes import probe

    with tempfile.TemporaryDirectory(dir=P.home(), prefix="act-") as tmp:
        x = P(tmp) / "clean"
        r.prepare(x)
        r.pin = "23af5d1700d8c06254e45e6592e3ad62cd34ea30"
        probe(x, out, r.read(P("experiments/p1016/results/recipe.json")))
if "audit" in sys.argv:
    for name, path in [
        ("dependencies", "p1010/check"),
        ("entry", "p1011/reject"),
        ("budget", "p8/audit"),
    ]:
        src = P("experiments/" + path + ".py").read_text(encoding="utf8")
        if name == "dependencies":
            src = src.replace('["tt-modules"] if', '["tt-modules", "tt-startup"] if')
        if name == "budget":
            src = src.replace("experiments/p8/results.json", "out/p8-machine.json")
        log = sp.check_output(
            [sys.executable, "-B", "-"], input=src.encode(), cwd=w, env=r.env
        )
        (out / (name + ".txt")).write_bytes(log.replace(b"\r\n", b"\n"))
if "extra" in sys.argv:
    src = P("experiments/compare/source.py").read_text()
    probe = (
        src[: src.index('out = w / "out"')]
        + 'out = w / "out"\n'
        + src[src.index('c = "#include') :]
    )
    sp.run(
        [sys.executable, "-B", "-", str(w)], input=probe.encode(), env=r.env, check=True
    )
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
if "collect" in sys.argv:
    sys.path[:0] = [str(r.deps.parent / ".emu"), "experiments/p1015"]
    from elftools.elf.elffile import ELFFile

    for sub in ["suite", "components"]:
        folder = w.parent / sub / "out"
        assert r.read(folder / "inputs.json") == r.read(out / "inputs.json")
        for f in folder.iterdir():
            if f.name != "inputs.json":
                shutil.copyfile(f, out / f.name)
    original = sys.argv
    sys.argv = ["table_vi.py"]
    import table_vi as tab

    sys.argv = original
    scores = {}
    for i, (role, name) in enumerate(
        zip(["monitor", "actuator", "gateway"], ["Moisture", "Actuator", "Gateway"])
    ):
        cpp = tab.audit(
            tab.ref / ("Kernel-" + name) / "Sources", tab.cpp_ranges(i), True
        )
        assert cpp == r.read(P("experiments/p1015/results/table-vi.json"))[role]["cpp"]
        rust = r.read(P("experiments/p1016/results/table-vi.json"))[role]
        scores[role] = dict(paper=tab.paper[i], cpp=cpp["counts"], rust=rust["counts"])
    r.write(out / "assembly.json", scores)
    rows = []
    for x in r.read(out / "p9.json")["results"]:
        if x["variant"] != "p9":
            continue
        role = x["role"]
        t = x["target"]
        p = w / "target" / t / "release" / role
        assert r.sha(p) == x["sha256"]
        with p.open("rb") as f:
            e = ELFFile(f)
            symbols = e.get_section_by_name(".symtab")
            assert not any(
                s.name in ("malloc", "free", "__rust_alloc", "__rust_realloc")
                for s in symbols.iter_symbols()
            )
            if role != "gateway":
                addr = symbols.get_symbol_by_name("tt_stacks")[0]["st_value"] + (
                    16 if t.startswith("thumb") else 0
                )
                assert addr == int.from_bytes(bytes.fromhex(x["rx"])[4:8], "little")
            rows.append(
                dict(
                    role=role,
                    target=t,
                    sha256=x["sha256"],
                    stack_base=addr if role != "gateway" else None,
                    alloc_symbols=[],
                )
            )
    r.write(out / "symbols.json", rows)
    for p in out.glob("*.txt"):
        p.write_text(p.read_text().rstrip() + "\n", newline="\n")
    sp.run([sys.executable, "-B", "experiments/p1016/report.py"], check=True, env=r.env)
