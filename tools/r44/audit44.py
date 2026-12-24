"""Replay R43 file counting rules, with R44 site ownership."""

from pathlib import Path
import csv, re, json, subprocess as sp, hashlib

OUT = Path("results/foundation/r44")
OUT.mkdir(exist_ok=True, parents=True)
OLD = OUT.parent / "r43"


def read(p):
    with p.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def table(name, h, rows):
    with (OUT / name).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(h.split())
        w.writerows(rows)


def graph(manifest):
    data = json.loads(
        sp.check_output(
            [
                "cargo",
                "metadata",
                "--offline",
                "--locked",
                "--format-version",
                "1",
                "--all-features",
                "--manifest-path",
                manifest,
            ]
        )
    )
    names = {p["id"]: p["name"] for p in data["packages"]}
    if manifest.startswith("src/"):
        assert len(names) == 1 and [
            t["kind"] for t in data["packages"][0]["targets"]
        ] == [["lib"]]
    return {
        names[n["id"]]: sorted(names[d] for d in n["dependencies"])
        for n in data["resolve"]["nodes"]
    }


def inventory():
    deps = {p: graph(p) for p in ("Cargo.toml", "src/foundation/Cargo.toml")}
    assert (
        deps["src/foundation/Cargo.toml"] == {"tt-foundation": []}
        and "tt-foundation" in deps["Cargo.toml"]["tinkertoy-rs"]
    )
    (OUT / "graphs.json").write_text(
        json.dumps(deps, sort_keys=True, indent=2) + "\n", newline="\n"
    )
    ids = sp.check_output(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            "src",
            "apps",
            "components",
            "platforms",
        ],
        encoding="utf8",
    ).splitlines()
    ids = [p for p in ids if Path(p).is_file()]
    reviewed = {}
    for r in read(OLD / "sites.csv"):
        p = r["path"]
        i = int(r["line"])
        if p == "src/foundation/runtime.rs" and i > 141:
            i += 4
        reviewed.setdefault(p, {}).setdefault(r["owner"], []).append(i)
    reviewed["platforms/arm/board/machine.rs"] = {
        "test": [54],
        "arena": [65],
        "io": [105],
        "stop": [123],
        "frame": [133, 267, 295, 296],
        "payload": [148, 170, 207, 323],
        "rx": [239, 257],
        "vectors": [362, 365, 379],
    }
    reviewed["platforms/ia32/machine.rs"] = {
        "frame": [65, 154, 157, 159, 172, 181],
        "payload": [83, 99, 102, 206],
        "rx": [142, 151],
    }
    reviewed["platforms/ia32/pc.rs"]["stop"] = [72]
    reviewed["platforms/shared/arena.rs"] = {
        "lock": [45, 49, 55, 58, 70],
        "heap": [99, 116, 117, 123, 125],
        "test": [151, 154],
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
    assert len(sites) == len(read(OLD / "sites.csv"))
    table(
        "inventory.csv",
        "path lines code blocks impl functions block_lines broad_lines",
        sources,
    )
    table("sites.csv", "path line owner kind", sites)
    print("source inventory", len(sources), sum(s[2] for s in sources), totals)

    legacy = {
        "platforms/arm/board/machine.rs",
        "platforms/ia32/pc.rs",
        "platforms/ia32/machine.rs",
        "platforms/shared/arena.rs",
    }
    support = {
        "src/tasks/task.rs",
        "src/system/runtime.rs",
        "src/storage/heap.rs",
        "src/storage/memory.rs",
        "platforms/shared/buddy.rs",
    }
    rows = []
    for version in (OLD, OUT):
        files = read(version / "inventory.csv")
        for group in [
            "all",
            "foundation",
            "legacy",
            "machine",
            "expanded",
            "stack_path",
            "expanded_with_stacks",
            "authority",
            "placement",
        ]:

            def include(p):
                base = p.startswith("src/foundation/")
                if group in ("stack_path", "expanded_with_stacks"):
                    stack = p in {
                        "src/foundation/stacks.rs",
                        "src/tasks/controller.rs",
                        "src/system/runtime.rs",
                        "platforms/arm/board/machine.rs",
                        "platforms/ia32/machine.rs",
                        "platforms/shared/lifecycle.rs",
                        "platforms/arm/lifecycle.rs",
                        "platforms/ia32/app_lifecycle.rs",
                    }
                    if group == "stack_path":
                        return stack
                    return (
                        stack
                        or base
                        or p in legacy | support | {"src/system/port.rs"}
                        or p.endswith(".s")
                    )
                if group == "authority":
                    return p in ("platforms/shared/arena.rs", "src/foundation/grant.rs")
                if group == "placement":
                    return p == "src/storage/placement.rs"
                if group == "all":
                    return True
                if group == "foundation":
                    return base
                if group == "legacy":
                    return p in legacy
                if group == "expanded":
                    return (
                        base
                        or p in legacy | support | {"src/system/port.rs"}
                        or p.endswith(".s")
                    )
                return (
                    p in legacy
                    or p.endswith(".s")
                    or (base and p.endswith(("runtime.rs", "arm.rs", "pc_io.rs")))
                )

            pick = [f for f in files if include(f["path"])]
            rows.append(
                [
                    version.name,
                    group,
                    len(pick),
                    *[
                        sum(int(f[key]) for f in pick)
                        for key in "code blocks block_lines broad_lines".split()
                    ],
                ]
            )
    table("scope.csv", "version scope files code blocks block_lines broad_lines", rows)
    table(
        "inputs.csv",
        "path lf_sha256",
        [
            [
                n,
                hashlib.sha256(
                    Path(n).read_bytes().replace(b"\r\n", b"\n")
                ).hexdigest(),
            ]
            for n in sorted(
                set(
                    ids
                    + [
                        "Cargo.toml",
                        "Cargo.lock",
                        "board.ld",
                        "tests/resource30.rs",
                        "tools/assembly/run.py",
                        "tools/r39/compare.rs",
                        "sdk/catalog.py",
                        "sdk/component_model.py",
                        "tools/route_a/model21.py",
                        "tools/route_a/boundary.py",
                        "tools/route_a/owners.py",
                        "tools/route_a/stage.py",
                        "tools/r38/image.py",
                        "tools/r38/external.py",
                        "tools/r38/clients/event.rs",
                        "tools/r38/clients/thread.rs",
                    ]
                )
            )
            if n.endswith((".s", ".rs", ".toml", ".ld", ".lock", ".py"))
        ],
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    inventory()
