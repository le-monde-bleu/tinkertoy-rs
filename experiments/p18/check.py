"""External client, one frozen reference suite per build. Run at repository root."""

from pathlib import Path
import hashlib, json, re, shutil, subprocess as sp, tempfile, time

if not __debug__:
    raise RuntimeError("assertions required")
base = Path(__file__).resolve().parent
repo = base.parents[1]
out = base / "results"
out.mkdir(exist_ok=True)


def read(p):
    return p.read_text(encoding="utf8")


def save(name, x):
    (out / name).write_text(
        json.dumps(x, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


g = json.loads(read(base / "ledger.json"))
manual = json.loads(read(base / "manual.json"))
mutations = {
    "producer": ("w.byte(byte)", "w.byte(byte ^ 1)"),
    "storage": ("self.0.get(i)?", "self.0.get(1-i)?"),
    "queue": (
        "let index = r.slot();",
        "if r.slot()==1{return None} let index=r.slot();",
    ),
    "consumer": ("ready && s.accept(value, true)", "s.accept(value,true)"),
    "service": ("t.sequence() == k.2", "t.sequence() >= k.2"),
}


def select(before, after, all_cases):
    def parse(s):
        return dict(
            (name, path)
            for path, name in re.findall(r'#\[path = "(\w+)\.rs"\]\s+pub mod (\w+);', s)
        )

    a, b = parse(before), parse(after)

    def fallback():
        return sorted(all_cases), [], [], True

    if set(a) != set(b) or set(a) != set(g["bindings"]):
        return fallback()
    facts = set()
    for name, (old, new, needs) in g["bindings"].items():
        if a[name] != old or b[name] not in (old, new):
            return fallback()
        if b[name] != old:
            facts.update(needs)
            before = before.replace('"' + old + '.rs"', '"' + new + '.rs"')
    if before != after or not facts:
        return fallback()
    try:
        inv = {v for f in facts for v in g["facts"][f]}
        tests = {x for v in inv for x in g["obligations"][v]}
    except KeyError:
        return fallback()
    if (
        not tests
        or not tests <= all_cases
        or {x for cases in g["obligations"].values() for x in cases} != all_cases
    ):
        return fallback()
    return sorted(tests), sorted(facts), sorted(inv), False


def run(*args, fail=False):
    t = time.perf_counter_ns()
    p = sp.run(
        args, cwd=w, text=True, encoding="utf8", errors="replace", capture_output=True
    )
    ms = round((time.perf_counter_ns() - t) / 1e6, 3)
    if not fail and p.returncode:
        raise RuntimeError(p.stderr + p.stdout)
    return p, ms


def execute(subset=None, bad=False):
    options = [] if subset is None else ["--exact", *["checks::" + x for x in subset]]
    p, ms = run(str(w / "suite.exe"), "--test-threads=1", *options, fail=bad)
    rows = dict(re.findall(r"test checks::(\w+) \.\.\. (ok|FAILED)", p.stdout))
    failures = sorted(k for k, v in rows.items() if v == "FAILED")
    assert rows and bool(failures) == bad and (not bad or p.returncode == 101), p.stdout
    if subset is not None:
        assert set(rows) == set(subset)
    return set(rows), failures, ms


def study():
    source = read(repo / "experiments/p11/strong.rs")
    events = source.split("for (op, t, ok) in [")[1].split("] {")[0]
    states = re.findall(
        r", (\w+), commits=(\d+)", read(repo / "experiments/p15/results/replay.txt")
    )
    assert events.count("(") == len(states) == 19
    (w / "events.rs").write_text("[" + events + "]")
    (w / "states.rs").write_text("[" + ",".join(f"({s},{n})" for s, n in states) + "]")
    rust = ["rustc", "--edition=2021"]
    _, build = run(
        *rust,
        "--crate-type=lib",
        "--crate-name",
        "tt_modules",
        str(repo / "modules/src/lib.rs"),
    )
    rust += ["--extern", "tt_modules=libtt_modules.rlib"]
    binding = read(w / "binding.rs")
    log = []
    cases = set()
    for name in ["base", *g["bindings"]]:
        after = binding
        if name != "base":
            old, new, _ = g["bindings"][name]
            after = binding.replace('"' + old + '.rs"', '"' + new + '.rs"')
            assert after != binding
        (w / "binding.rs").write_text(after)
        tests, facts, inv, fallback = select(binding, after, cases)
        _, lib_ms = run(*rust, "--crate-type=lib", "lib.rs")
        for fault in [False] if name == "base" else [False, True]:
            if fault:
                file = w / (new + ".rs")
                original = read(file)
                a, b = mutations[name]
                assert original.count(a) == 1
                file.write_text(original.replace(a, b))
            _, compile_ms = run(*rust, "--test", "lib.rs", "-o", "suite.exe")
            current, failed, ms = execute(bad=fault)
            if name == "base":
                cases = current
                assert len(cases) == 10
                continue
            assert cases == current and not fallback
            gold = set(manual[name].split())
            kept = set(tests)
            record = dict(
                binding=name,
                fault=fault,
                build_ms=compile_ms,
                full_ms=ms,
                failed=failed,
                missed=sorted(set(failed) - kept),
                manual_missed=sorted(set(failed) - gold),
                dependency=tests,
                manual=sorted(gold),
                extra=sorted(kept - gold),
                omitted=sorted(gold - kept),
                facts=facts,
                invariants=inv,
            )
            if fault:
                file.write_text(original)
            else:
                record.update(
                    lib_ms=lib_ms,
                    changed=["binding.rs", new + ".rs"],
                    added_loc=sum(
                        bool(l.strip()) and not l.lstrip().startswith("//")
                        for l in read(w / (new + ".rs")).splitlines()
                    ),
                )
                if name in ("storage", "consumer", "service"):
                    record["selected_ms"] = execute(tests)[2]
            log.append(record)
            print(name, fault, len(tests), failed, flush=True)
            save("runs.json", log)
    for unexpected in [
        binding.replace("packed", "unknown"),
        binding + "// untracked adapter",
        binding.replace("pub mod queue;", ""),
    ]:
        assert select(binding, unexpected, cases) == (sorted(cases), [], [], True)
    save(
        "reference.json",
        dict(
            tests=sorted(cases),
            dependency_build_ms=build,
            toolchain=run("rustc", "-Vv")[0].stdout,
            unknown_full=3,
            mutations=mutations,
            hashes={
                p.name: hashlib.sha256(read(p).encode()).hexdigest()
                for p in [
                    base / "ledger.json",
                    base / "manual.json",
                    *sorted((base / "client").glob("*.rs")),
                ]
            },
        ),
    )
    assert all(not v[k] for v in log for k in ("missed", "manual_missed", "omitted"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="tt-p18-", dir=Path.home()) as temp:
        w = Path(temp)
        assert repo not in w.parents
        shutil.copytree(base / "client", w, dirs_exist_ok=True)
        study()
