"""One intervention per copy. Match each post-LTO file to the executed ELF."""

from pathlib import Path as P
import sys, json, gzip, subprocess as sp, shutil, re
import relations as lab

m = lab.m
base = "e1a74cb83e6f1c78709a001b2ef680e66b2de819"
out = P("results/open-assembly/n29/factors")
fixed = "components/fixed/src/lib.rs"
mods = "src/system/modules.rs"
app = "apps/pipeline/src/lib.rs"
files = [fixed, mods, app]
cases = {
    "n28": [],
    "current": [],
    "fmt-app": [],
    "fmt-tasks": [],
    "fmt-rollback": [],
    "fmt-return": [],
    "fmt-refusal": [],
    "outline": [],
    "inline-old": ["inline-stage"],
    "inline": ["inline-stage"],
    "inline-outline": ["inline-stage"],
    "dynamic": ["dynamic"],
    "dynamic-old": ["dynamic"],
    "fmt-dynamic": ["dynamic"],
}


def versions():
    now = {f: lab.read(f) for f in files}
    old = {
        f: sp.check_output(["git", "show", base + ":" + f])
        .decode()
        .replace("\r\n", "\n")
        for f in files
    }
    return now, old


def edit(name, now, old):
    v = now.copy()
    if name in ("n28", "inline-old", "dynamic-old"):
        v = old.copy()
    if name == "fmt-app":
        v[app] = old[app]
    if name == "fmt-tasks":
        v[fixed] = old[fixed]
    if name in ("fmt-rollback", "fmt-return", "fmt-refusal", "fmt-dynamic"):
        needle = {
            "fmt-rollback": "self.pool.take(k)",
            "fmt-return": "self.port.give_back(token)",
            "fmt-refusal": "self.start()",
            "fmt-dynamic": "self.wake(1)",
        }[name]
        x = v[mods].splitlines(True)
        y = old[mods].splitlines(True)
        assert len(x) == len(y)
        hits = [i for i, l in enumerate(x) if needle in l and l != y[i]]
        assert len(hits) == 1
        i = hits[0]
        x[i] = y[i]
        v[mods] = "".join(x)
    if "outline" in name:
        anchor = (
            "impl<C: Tasks> Step for Inline"
            if name == "inline-outline"
            else "impl<C: Tasks> Step\n"
        )
        i = v[mods].index("    fn process", v[mods].index(anchor))
        v[mods] = v[mods][:i] + "    #[inline(never)]\n" + v[mods][i:]
    return v


def stats(data, ir):
    import io

    e = m.board.ELFFile(io.BytesIO(data))
    funcs = [
        s
        for s in e.get_section_by_name(".symtab").iter_symbols()
        if s["st_info"]["type"] == "STT_FUNC"
    ]
    fmt = {s.name: s["st_size"] for s in funcs if "3fmt" in s.name}
    return dict(
        fmt=sum(fmt.values()),
        fmt_functions=fmt,
        functions=len(funcs),
        ir_defs=len(re.findall(rb"^define ", ir, re.M)),
        copies=len(re.findall(rb"call void @llvm.memcpy", ir)),
        fills=len(re.findall(rb"call void @llvm.memset", ir)),
    )


def run(a, prefix="cost29-"):
    root = P("target") / (prefix + a)
    source = root.resolve() / "source"
    for f in [
        "src",
        "components",
        "apps/pipeline",
        "assembly",
        "systems",
        "platforms",
        "examples/n15",
    ]:
        shutil.copytree(
            f,
            source / f,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target", "cargo-home", "downstream"),
        )
    for f in ("Cargo.toml", "board.ld"):
        shutil.copyfile(f, source / f)
    out.mkdir(exist_ok=True, parents=True)
    now, old = versions()
    cache = root.resolve() / "cache"
    t = m.ext.targets[a]
    d = cache / t / "release"
    rec = {}
    for name, flags in cases.items():
        for k, v in edit(name, now, old).items():
            (source / k).write_text(v, encoding="utf8", newline="\n")
        args = ["--features", ",".join(flags)] if flags else []
        m.ext.cargo(
            source / "examples/n15/pipeline",
            "rustc",
            "--frozen",
            "--release",
            "--target",
            t,
            *args,
            "--",
            "--emit=llvm-ir,link",
            extra={"CARGO_TARGET_DIR": str(cache)}
        )
        f = root / "monitor.elf"
        shutil.copyfile(d / "node", f)
        ir = max((d / "deps").glob("node-*.ll"), key=lambda x: x.stat().st_mtime_ns)
        with (
            m.board.device(root.name, "monitor")
            if a == "arm"
            else m.board.pc("pipeline", f)
        ) as sock:
            sock.settimeout(40)
            frames = m.board.exercise_role(
                sock, "pipeline", m.board.stack(f, a) if a == "arm" else None
            )
        sizes = m.measure(f, a)
        key = a + "-" + name
        for suffix, p in [(".elf", f), (".ll", ir)] + (
            [(".ram", f.with_suffix(".ram"))] if a == "arm" else []
        ):
            (out / (key + suffix + ".gz")).write_bytes(
                gzip.compress(p.read_bytes(), mtime=0)
            )
        rec[name] = dict(
            flags=flags,
            sizes=sizes,
            frames=frames,
            sha=m.sha(f),
            loaded=m.digest(f),
            ir=m.sha(ir),
            stats=stats(f.read_bytes(), ir.read_bytes()),
        )
        print(key, sizes, rec[name]["stats"]["fmt"], flush=True)
        lab.put(out / (a + ".json"), json.dumps(rec, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    run(sys.argv[1])
