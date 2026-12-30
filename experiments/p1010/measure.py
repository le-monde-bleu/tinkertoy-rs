"""Run at repo root. Isolate the builds in fresh directories."""

import hashlib, json, os, shutil, subprocess as sp, sys, tempfile
from pathlib import Path as P

sys.path[:0] = ["../tinkertoy-rs-open/.emu", "experiments/tools/n21"]
from elftools.elf.elffile import ELFFile
from scope import metrics

here = P("experiments/p1010")
if sys.argv[1:2] == ["--p1011"]:
    here = here.parent / "p1011"
    sys.argv.pop(1)
deps = P("../tinkertoy-rs-open/target").resolve()
os.environ["CARGO_INCREMENTAL"] = "0"
for variant in sys.argv[1:] or ["before", "after"]:
    assert variant in ("before", "after")
    with tempfile.TemporaryDirectory(prefix="tt-deps-", dir=P.home()) as tmp:
        w = P(tmp) / "sdk"
        for name in (
            ".cargo",
            "foundation",
            "modules",
            "composition",
            "systems",
            "apps/monitor",
            "apps/actuator",
            "apps/gateway",
        ):
            shutil.copytree(name, w / name, ignore=shutil.ignore_patterns("target"))
        for name in (
            "Cargo.toml",
            "Cargo.lock",
            "experiments/machine.mjs",
            "experiments/p1/baseline.json",
            "experiments/p106/field.mjs",
            "experiments/p7/check.mjs",
        ):
            (w / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(name, w / name)
        patches = [] if here.name == "p1011" else [here.parent / "p1011/before.patch"]
        if variant == "before":
            patches.append(here / "before.patch")
        for patch in patches:
            sp.run(
                ["git", "apply", "--no-index", "--unidiff-zero", "-"],
                input=patch.read_bytes().replace(b"\r\n", b"\n"),
                cwd=w,
                check=True,
            )
        src = {
            p.relative_to(w).as_posix(): p.read_bytes().replace(b"\r\n", b"\n")
            for d in ("foundation", "modules/src", "composition/src")
            for p in (w / d).rglob("*")
            if p.suffix in (".rs", ".s")
        }
        stats = dict(
            core=metrics({k: v.split(b"#[cfg(test)]")[0] for k, v in src.items()}),
            sources={k: hashlib.sha256(v).hexdigest() for k, v in src.items()},
        )
        archive = here / (variant + ".json")
        if archive.is_file():
            assert (
                stats["sources"] == json.loads(archive.read_bytes())["sources"]
            ), "use the P10.10 source snapshot"
        field = P(tmp) / "downstream"
        (field / "src").mkdir(parents=True)
        shutil.copytree(".cargo", field / ".cargo")
        sample = P("experiments/p3/downstream")
        shutil.copy(sample / "Cargo.lock", field)
        (field / "Cargo.toml").write_text(
            (sample / "Cargo.toml")
            .read_text()
            .replace("../../../", w.as_posix() + "/")
            .replace("[features]", "[features]\ntyped = []")
        )
        for p in P("experiments/p106").glob("*.rs"):
            shutil.copy(p, field / "src" / ("main.rs" if p.stem == "node" else p.name))

        def node(name, *args):
            return json.loads(
                sp.check_output(
                    ["node", "experiments/" + name + ".mjs", deps, *args], cwd=w
                )
            )

        rows = node("p106/field", field, "typed") + node("p7/check")
        assert len(rows) == 6
        for r in rows:
            name = r.get("bin", "field")
            image = (
                (field if name == "field" else w)
                / "target"
                / r["target"]
                / "release"
                / name
            )
            assert hashlib.sha256(image.read_bytes()).hexdigest() == r["sha256"]
            with image.open("rb") as f:
                e = ELFFile(f)
                alloc = [s for s in e.iter_sections() if s["sh_flags"] & 2]
                loads = [s for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]
                syms = list(e.get_section_by_name(".symtab").iter_symbols())
                assert not any("__rust_alloc" in s.name for s in syms)
                r.update(
                    code=(
                        sum(s["sh_size"] for s in alloc if s["sh_type"] != "SHT_NOBITS")
                        if r["target"].startswith("thumb")
                        else sum(s["p_filesz"] for s in loads)
                    ),
                    bss=e.get_section_by_name(".bss")["sh_size"],
                    memory=sum(s["p_memsz"] for s in loads),
                    state=sum(
                        s["st_size"]
                        for s in syms
                        if "machine5STATE" in s.name or s.name == "tt_state"
                    ),
                    stacks=sum(
                        s["st_size"]
                        for s in syms
                        if "machine6STACKS" in s.name or s.name == "tt_stacks"
                    ),
                )
        if variant == "after" and os.getenv("CHECK_TRIM"):
            sp.run(
                [sys.executable, "-B", "experiments/p107/prune.py", tmp, here],
                check=True,
            )
        stats["runs"] = rows
        (here / (variant + ".json")).write_text(
            json.dumps(stats, indent=2) + "\n", newline="\n"
        )

if __name__ == "__main__" and not sys.argv[1:]:
    before, after = [
        json.loads((here / (key + ".json")).read_bytes()) for key in ("before", "after")
    ]
    print(before["core"], after["core"])
    for left, right in zip(before["runs"], after["runs"], strict=True):
        for key in ("target", "bin", "output", "markers"):
            assert left.get(key) == right.get(key), key
        print(
            left["target"],
            left.get("bin", "field"),
            {
                k: right[k] - left[k]
                for k in ("code", "memory", "bss", "state", "stacks")
            },
        )
