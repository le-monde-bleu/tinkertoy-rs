"""Rebuild N4 controls and any size mismatches at both original scratch paths. Preserve input fixtures."""

from pathlib import Path as P
import json, shutil, sys, subprocess as sp, os, hashlib

assert __debug__
c = P(sys.argv[1]).resolve()
out = P(os.environ.get("TT_REPLAY_OUT", "results/open-assembly/n11"))
old = json.loads((P("results/open-assembly/n10/n4.json")).read_bytes())
records = {}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save():
    (out / "paths.json").write_text(
        json.dumps(records, indent=2, sort_keys=True) + "\n", newline="\n"
    )


rust = P(sp.check_output(["rustc", "--print", "sysroot"], text=True).strip()) / "bin"
for arch, t, prior in [
    ("arm", "thumbv7m-none-eabi", sys.argv[2]),
    ("ia32", "i686-unknown-linux-gnu", sys.argv[3]),
]:
    now = P((c / f"target/n6prior4{arch}.log").read_text().splitlines()[0])
    path = P(prior).resolve()
    assert (
        path.parent == now.parent == P.home()
        and path.name.startswith("N4 " + arch + " ")
        and now != path
    )
    assert len(str(now)) == len(str(path))
    case = c / "target/n4" / arch
    if not path.exists():
        # Re-create a clean copy when the historical scratch kit is no longer present.
        shutil.copytree(
            now, path, ignore=shutil.ignore_patterns("home", "out", "target")
        )
    scratch = c / "target/n11-paths" / now.name
    scratch.mkdir(parents=True, exist_ok=True)

    src = path / "systems/lifecycle/src/system.rs"
    original = src.read_bytes()
    assert original == (now / src.relative_to(path)).read_bytes()
    assert src.read_text() == P("systems/lifecycle/src/system.rs").read_text().replace(
        "Higher", "Balance"
    )

    def inv(root):
        return {
            str(p.relative_to(root)): sha(p)
            for name in (
                "src",
                "systems",
                "apps",
                "components",
                "platforms",
                "Cargo.toml",
                "board.ld",
            )
            for p in (
                [root / name] if (root / name).is_file() else (root / name).rglob("*")
            )
            if p.is_file()
        }

    assert inv(path) == inv(now)
    names = ["buddy_heap", "retain"]
    # Preserve the original observations when a control is replayed repeatedly.
    for key, reference in old.items():
        if not key.startswith(f"native/{arch}/"):
            continue
        name = key.split("/")[-1]
        path_json = scratch / (name + ".json")
        if not path_json.exists():
            path_json = case / path_json.name
        observed = json.loads(path_json.read_bytes())
        assert observed["trace"] == reference["trace"], key
        if observed["sizes"] != reference["sizes"] and name not in names:
            names.append(name)
    env = dict(
        os.environ,
        CARGO_NET_OFFLINE="true",
        CARGO_INCREMENTAL="0",
        CARGO_HOME=str(path / "home"),
        CARGO_TARGET_DIR=str(scratch / "out"),
        PATH=str(rust) + os.pathsep + os.environ["SystemRoot"] + "/System32",
        RUSTC=str(rust / "rustc.exe"),
    )
    try:
        for line in P("tools/n4/recipes.txt").read_text().splitlines():
            name, features, code = line.split("|")
            if name not in names:
                continue
            for suffix in ["elf", "json"]:
                orig = case / (name + "." + suffix)
                if not (scratch / orig.name).exists():
                    shutil.copyfile(orig, scratch / orig.name)
            src.write_bytes((code + "\n").encode())
            sp.run(
                [
                    rust / "cargo.exe",
                    "build",
                    "--release",
                    "--frozen",
                    "--target",
                    t,
                    "--features",
                    features,
                ],
                cwd=path / "systems/lifecycle",
                env=env,
                check=True,
            )
            rebuilt = scratch / "out" / t / "release/lifecycle"
            shutil.copyfile(rebuilt, scratch / (name + "-fixed.elf"))
    finally:
        src.write_bytes(original)
    assert inv(path) == inv(now)
    for name in names:
        ref = old["native/" + arch + "/" + name]
        fresh = json.loads((scratch / (name + ".json")).read_bytes())
        fixed = scratch / (name + "-fixed.elf")
        assert (
            fresh["sha256"] == sha(scratch / (name + ".elf"))
            and fresh["trace"] == ref["trace"]
        )
        records[arch + "/" + name] = dict(
            baseline=ref,
            random_path={k: fresh[k] for k in ref},
            fixed_sha=sha(fixed),
            source_count=len(inv(path)),
            same_sources=True,
            dirs=[path.name, now.name],
        )
        print(arch, name, sha(fixed) == ref["sha256"], flush=True)
        save()
    for name in names:
        shutil.copyfile(scratch / (name + "-fixed.elf"), case / (name + ".elf"))
    sp.run(
        [
            sys.executable,
            "-B",
            "tools/n4/replay.py",
            arch,
            "native",
            "|".join(names),
        ],
        cwd=c,
        check=True,
    )
    for name in names:
        x = json.loads((case / (name + ".json")).read_bytes())
        rec = records[arch + "/" + name]
        rec["controlled"] = {k: x[k] for k in rec["baseline"]}
        save()
        assert rec["controlled"]["trace"] == rec["baseline"]["trace"]
        assert rec["controlled"]["sizes"] == rec["baseline"]["sizes"]
