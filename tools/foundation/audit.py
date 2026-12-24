"""Read-only R36 checks plus repeatable R37 inventory and ELF probes."""

from measure import (
    BASE,
    ROOT,
    HERE,
    OUT,
    WORK,
    TARGETS,
    EMU,
    ELFFile,
    table,
    sha,
    dump,
    u,
)
import csv, json, subprocess as sp, sys, os, re, hashlib, importlib.metadata
from pathlib import Path


def git(*args):
    return sp.check_output(["git", *args], encoding="utf8").strip()


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def freeze():
    assert git("rev-parse", BASE) == BASE
    scope = "src apps components platforms sdk Cargo.toml Cargo.lock board.ld firmware.ld".split()
    assert not git("diff", BASE, "--", *scope)
    ids = {
        s.split("\t")[1]: s.split()[2]
        for s in git("ls-tree", "-r", BASE, "--", *scope).splitlines()
    }
    meta = json.loads(
        sp.check_output(
            [
                "cargo",
                "metadata",
                "--offline",
                "--locked",
                "--format-version",
                "1",
                "--all-features",
            ]
        )
    )
    names = {p["id"]: p["name"] for p in meta["packages"]}
    deps = {
        names[n["id"]]: sorted(names[d] for d in n["dependencies"])
        for n in meta["resolve"]["nodes"]
    }
    crates = {}
    for p in sorted(ROOT.glob("components/*/Cargo.toml")) + sorted(
        ROOT.glob("apps/*/Cargo.toml")
    ):
        import tomllib

        t = tomllib.loads(p.read_text(encoding="utf8"))
        crates[p.relative_to(ROOT).as_posix()] = sorted(t.get("dependencies", {}))
    dump(
        "baseline.json",
        dict(
            base=BASE,
            tree=git("rev-parse", BASE + "^{tree}"),
            blobs=ids,
            cargo_all_features=deps,
            client_manifests=crates,
            targets=TARGETS,
            archive=digest(ROOT / "results/paper/r36/sha256.json"),
            unicorn=u.__version__,
            elftools=importlib.metadata.version("pyelftools"),
            python=sys.version.split()[0],
            rustc=sp.check_output(["rustc", "-Vv"], encoding="utf8").splitlines(),
            cargo=sp.check_output(["cargo", "-V"], encoding="utf8").strip(),
        ),
    )
    return ids


# R36 anchored review. Each unsafe occurrence must have an owner.
def inventory(ids):
    arms = "platforms/arm/board/machine.rs"
    pc = "platforms/ia32/pc.rs"
    x = "platforms/ia32/machine.rs"
    heap = "platforms/shared/arena.rs"
    reviewed = {
        arms: {
            "io": [34, 100, 103, 134],
            "test": [54],
            "arena": [81],
            "frame": [160, 283, 302, 303],
            "payload": [175, 197, 234, 324],
            "rx": [264, 274],
            "vectors": [361, 364, 378],
        },
        pc: {"io": [7, 17, 63, 69, 73], "vectors": [22, 24]},
        x: {
            "frame": [56, 143, 145, 147, 159, 168],
            "payload": [74, 90, 93, 181],
            "rx": [131, 140],
        },
        heap: {
            "lock": [45, 49, 53, 56, 59],
            "heap": [95, 112, 113, 119, 121],
            "test": [146, 149],
        },
    }
    sources = []
    sites = []
    totals = [0] * 5
    for p in sorted(ids):
        if (
            not p.endswith((".rs", ".s"))
            or p.startswith(("sdk/", "apps/reference/"))
            or "/tests/" in p
            or p in ("platforms/ia32/kernel.rs", "platforms/arm/firmware.rs")
        ):
            continue
        raw = Path(p).read_text(encoding="utf8")
        lines = raw.splitlines()
        valid = lambda l: bool(l.strip()) and not l.lstrip().startswith(
            ("//", "/*", "*/", "@", ";") if p.endswith(".s") else ("//", "/*", "*/")
        )
        # Only for these pinned files, not a generic Rust parser.
        clean = re.sub(r'//[^\n]*|"(?:\\.|[^"\\])*"', lambda m: " " * len(m[0]), raw)
        lengths = [0] * 5
        explicit = set()
        broad = set()
        for m in re.finditer(r"\bunsafe\b", clean):
            line = clean.count("\n", 0, m.start()) + 1
            (owner,) = [k for k, ls in reviewed[p].items() if line in ls]
            kind = next(
                i
                for i, prefix in enumerate(("{", "impl", "fn", "extern"))
                if clean[m.end() :].lstrip().startswith(prefix)
            )
            if kind == 3:
                kind = 3 if "Option<unsafe" in lines[line - 1] else 2
            sites.append([p, line, owner, ["block", "impl", "fn", "type"][kind]])
            if kind == 3:
                continue
            lengths[kind] += 1
            end = clean.index("{", m.end()) + 1
            depth = 1
            while depth:
                depth += (clean[end] == "{") - (clean[end] == "}")
                end += 1
            used = {
                i
                for i in range(line - 1, clean.count("\n", 0, end) + 1)
                if valid(lines[i])
            }
            broad.update(used)
            if kind == 0:
                explicit.update(used)
        lengths[3:] = len(explicit), len(broad)
        totals = [i + j for i, j in zip(totals, lengths)]
        sources.append([p, len(lines), sum(map(valid, lines)), *lengths])
    assert totals == [43, 1, 6, 57, 89], totals
    table(
        "inventory.csv",
        "path lines code blocks impl functions block_lines broad_lines",
        sources,
    )
    table("sites.csv", "path line owner kind", sites)
    print("source inventory", len(sources), sum(s[2] for s in sources), totals)


ARCHIVE = ROOT / "results/paper/r36/rebuild"


def stack_image(arch, role, img):
    arm = arch == "arm"
    with img.open("rb") as f:
        e = ELFFile(f)
        syms = {
            s.name: s
            for s in e.get_section_by_name(".symtab").iter_symbols()
            if s["st_value"]
        }

        def get(name, length):
            s = syms[name]
            sec = e.get_section(s["st_shndx"])
            pos = (s["st_value"] & ~int(arm)) - sec["sh_addr"]
            return sec.data()[pos : pos + length]

        if arm:
            # MRS r0, PSP followed by STMDB r0!, {r4-r11}
            sig = get("switch", 40)
            assert bytes.fromhex("eff3098020e9f00f") in sig and "handle" in syms
            size = e.get_section_by_name(".stacks")["sh_size"]
            assert size % 1040 == 0
            regions = size // 1040
            task, handler, hardware, asm = 1024, 2048, 32, 32
        else:
            sig = get("stub32", 7) + get("enter", 23)
            assert sig.startswith(bytes.fromhex("fa60")) and get(
                "enter", 5
            ) == bytes.fromhex("fc89e08d25")
            assert "route" in syms
            handler = syms["kernel_top"]["st_value"] - syms["ring0_top"]["st_value"]
            task, hardware, asm = 4096, 12, 32
            (stack,) = [
                v for k, v in syms.items() if "STACKS" in k and v["st_size"] >= 4096
            ]
            assert stack["st_size"] % task == 0
            regions = stack["st_size"] // task
        funcs = {
            s["st_value"] for s in syms.values() if s["st_info"]["type"] == "STT_FUNC"
        }
        return [
            arch,
            role,
            sha(img),
            regions,
            task,
            handler,
            hardware,
            asm,
            len(funcs),
            int(e.get_section_by_name(".stack_sizes") is not None),
            sig.hex(),
        ]


def stacks():
    rows = [
        stack_image("arm", role, ROOT / "target/rust" / (role + ".elf"))
        for role in ("monitor", "actuator", "gateway")
    ]
    for arch in TARGETS:
        for role, name in [("default", "lifecycle"), ("edge", "monitor")]:
            p = ARCHIVE / "comparison" / arch / role / "full" / (name + ".elf")
            rows.append(stack_image(arch, role + "-archive", p))
    table(
        "stacks.csv",
        "arch role elf slots task handler hardware_min saved func_addresses stack_sizes entry_bytes",
        rows,
    )
    # Necessary inequality only. No full-machine call graph inference.
    tests = []

    def admit(depth, limit, reserve):
        if depth is None:
            return "unknown"
        return "fits" if depth + reserve <= limit else "reject"

    for arch, role, _, slots, task, handler, hw, saved, *_ in rows:
        for context, size, reserve in [
            ("task", task, hw + saved),
            ("handler", handler, 0),
        ]:
            for extra, expect in [
                (-8, "fits"),
                (0, "fits"),
                (8, "reject"),
                (None, "unknown"),
            ]:
                depth = size - reserve + extra if extra is not None else None
                result = admit(depth, size, reserve)
                assert result == expect
                tests.append([arch, role, context, size, reserve, depth, result])
    table(
        "budget.csv",
        "arch role stack capacity entry_min assumed_other_bytes inequality",
        tests,
    )


def replay():
    sys.path.insert(0, str(ROOT / "tools/r36"))
    import ops

    ops.services(ARCHIVE, WORK, True)
    assert (WORK / "services.csv").read_text() == (
        ROOT / "results/paper/r36/probes/services.csv"
    ).read_text()
    runs = json.loads((ARCHIVE / "frames.json").read_bytes())["runs"]
    assert len(runs) == 48
    rows = []
    for r in runs:
        assert len(r["events"]) == 6
        for i, v in enumerate(r["events"]):
            rows.append(
                [
                    r["arch"],
                    r["case"],
                    i,
                    v["blocked"],
                    *v["last_access"][:4],
                    v["release"][0][1],
                    v["release"][1][1],
                    v["resume"],
                ]
            )
    table(
        "frames.csv",
        "arch case run blocked last_op pc address bytes free_pc return_pc resume",
        rows,
    )
    print("replay", len(rows))


def host():
    log = sp.check_output(
        ["cargo", "test", "--offline", "--locked", "--lib", "--tests"], encoding="utf8"
    )
    stats = re.findall(
        r"test result: ok. (\d+) passed; (\d+) failed; (\d+) ignored", log
    )
    assert stats and all(int(s[1]) == 0 for s in stats)
    dump(
        "host.json",
        dict(
            passed=sum(int(s[0]) for s in stats),
            ignored=sum(int(s[2]) for s in stats),
            tests=sorted(re.findall(r"^test (\S+) \.\.\. ok", log, re.M)),
        ),
    )


if __name__ == "__main__":
    assert __debug__ and Path.cwd() == HERE.parents[1] and len(sys.argv) == 1
    WORK.mkdir(parents=True, exist_ok=True)
    inventory(freeze())
    sp.run(
        [sys.executable, "-B", "tools/build.py"],
        check=True,
        env=dict(os.environ, CARGO_NET_OFFLINE="true"),
    )
    stacks()
    replay()
    host()
    print("R37 checks PASS")
