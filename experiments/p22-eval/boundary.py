"""Run P10.11's expanded-source scan and LLVM line metric on P22 binaries."""

from pathlib import Path as P
import tempfile, shutil, sys, json, subprocess as sp, os

if not __debug__:
    raise RuntimeError
w = P(sys.argv[1]).resolve()
# Reuse the exact IR location parser. The old CLI stages retired package names.
ns = {}
exec(P("experiments/p1011/audit.py").read_text().split("def audit(")[0], ns)
ELFFile = ns["ELFFile"]
roles = "monitor actuator gateway pipeline lifecycle thermal edge sampler".split()


def run(root, arch):
    env = dict(ns["env"], CARGO_TARGET_DIR=str(root))

    def cargo(*args, expanded=False):
        e = dict(env, RUSTC_BOOTSTRAP="1") if expanded else env
        return sp.check_output(["cargo", *args], cwd=w, env=e).decode()

    meta = json.loads(
        cargo(
            "metadata",
            "--format-version=1",
            "--frozen",
            "--filter-platform",
            arch,
            "--all-features",
        )
    )
    crates = {p["name"]: p for p in meta["packages"]}
    assert not crates["tt-startup"]["dependencies"]
    paths = {
        P(p["manifest_path"]).parent.relative_to(w).as_posix(): name
        for name, p in crates.items()
    }
    hits = {}
    images = {}
    for name, p in crates.items():
        assert not p["source"]
        for t in p["targets"]:
            binary = t["kind"] == ["bin"]
            if not binary and t["kind"] != ["lib"]:
                continue
            n = t["name"]
            if binary and n not in roles:
                continue
            for mode in (
                ["boot", "boot,batch"]
                if binary and n == "gateway"
                else (
                    ["boot"]
                    if binary
                    else ["machine"] if name == "tt-composition" else [""]
                )
            ):
                key = (
                    ("word" if mode == "boot" and n == "gateway" else n)
                    if binary
                    else name
                )
                args = [
                    "rustc",
                    "--release",
                    "--quiet",
                    "--frozen",
                    "--target",
                    arch,
                    "-p",
                    name,
                ]
                args += ["--bin", n] if binary else ["--lib"]
                if mode:
                    args += ["--features", mode]
                body = cargo(*args, "--", "-Zunpretty=expanded", expanded=True)
                import re

                hits[key] = len(
                    re.findall(
                        r"\bunsafe\b|\b(?:global_asm|asm)!|#\s*\[\s*(?:link_section|export_name|no_mangle)\b",
                        body,
                    )
                )
                assert body and bool(hits[key]) == (name == "tt-startup"), (
                    key,
                    hits[key],
                )
                if not binary:
                    continue
                assert "static INSTALL" in body and "bind::<" in body
                release = root / arch / "release"
                prev = set((release / "deps").glob(n + "-*.ll"))
                cargo(*args, "--", "--emit=llvm-ir,link")
                (ir,) = set((release / "deps").glob(n + "-*.ll")) - prev
                files = ns["locations"](ir.read_text(encoding="utf8"))
                by = {}
                for path, num in files.items():
                    owner = next(
                        (v for k, v in paths.items() if path.startswith(k + "/")), None
                    )
                    if not owner and path in (
                        "systems/shared/event_port.rs",
                        "systems/shared/alarm.rs",
                    ):
                        owner = name
                    assert owner, (path, name)
                    by[owner] = by.get(owner, 0) + num
                with (release / n).open("rb") as f:
                    syms = {
                        s.name
                        for s in ELFFile(f)
                        .get_section_by_name(".symtab")
                        .iter_symbols()
                    }
                    assert {"tt_boot", "tt_trap", "tt_state", "tt_stacks"} <= syms
                    assert not any(
                        "__rust_alloc" in k
                        or "7INSTALL" in k
                        or "4bind17h" in k
                        or k in ("malloc", "free")
                        for k in syms
                    )
                assert by["tt-startup"] and by[name]
                images[key] = dict(
                    files=files,
                    bycrate=by,
                    tcb=by["tt-startup"],
                    total=sum(by.values()),
                )
                print(arch, key, images[key]["tcb"], images[key]["total"], flush=True)
    assert len(images) == 9
    return dict(expanded=hits, images=images)


with tempfile.TemporaryDirectory(prefix="p22-lcs-", dir=P.home()) as tmp:
    data = {t: run(P(tmp), t) for t in ns["targets"]}
(w / "out/boundary.json").write_text(json.dumps(data, indent=2) + "\n", newline="\n")
