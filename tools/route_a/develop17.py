"""Clean SDK export, downstream development tasks and diagnostics. Run at repository root."""

import csv, difflib, hashlib, json, os, shutil, subprocess as sp, sys, tempfile, tomllib
from pathlib import Path

from stage import R17, R18

OUT = (R18 if os.getenv("ROUTE_R18") else R17) / "sdk"
ROOT = Path.cwd()
ROLES = ["monitor", "actuator", "gateway", "sampler"]
BUILD = Path("target/r17-sdk").resolve()


def table(name, keys, rows):
    with (OUT / name).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(keys.split(","))
        w.writerows(rows)


def snapshot(root):
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts
    }


def export(root):
    # A disposable index and object database. No commit or staging in the user's repository.
    sp.run(["git", "init", "-q", root], check=True)
    git = ["git", "--git-dir", root / ".git", "-c", "core.autocrlf=false"]
    sp.run(
        git
        + [
            "--work-tree",
            ROOT,
            "add",
            "--",
            "Cargo.toml",
            "Cargo.lock",
            "board.ld",
            "src",
            "examples",
            "apps",
            "sdk",
            "tools/route_a/interaction/client.rs",
        ],
        check=True,
    )
    sp.run(git + ["--work-tree", root, "checkout-index", "-a"], cwd=root, check=True)
    assert not (root / "target").exists()
    return snapshot(root)


def sloc(path):
    return sum(
        bool(l.strip()) and not l.strip().startswith("//")
        for l in path.read_text().splitlines()
    )


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        base = Path(tmp).resolve()
        fw = base / "framework"
        before = export(fw)
        (OUT / "source.json").write_text(json.dumps(before, indent=2) + "\n")

        def cli(*args, fail=None):
            r = sp.run(
                [sys.executable, fw / "sdk/compose.py", *args],
                cwd=base,
                capture_output=True,
                env=dict(os.environ, PYTHONUTF8="1"),
            )
            text = r.stderr.decode("utf8", errors="replace")
            if fail is None:
                if r.returncode:
                    raise RuntimeError(text)
            else:
                assert r.returncode and fail in text, (fail, text)
                return next(line.strip() for line in text.splitlines() if fail in line)

        def build(d, label):
            print("building", label, flush=True)
            cli("check", d)
            cli("build", d, "-o", BUILD / (label + ".elf"))

        changes = []

        def compare(label, d, snap, old_config, src):
            current = snapshot(d)
            changed = [k for k in current if current[k] != snap[k]]
            new_config = (
                tomllib.loads((d / "system.toml").read_text()) if old_config else {}
            )
            fields = sorted(
                k
                for k in new_config.keys() | old_config.keys()
                if new_config.get(k) != old_config.get(k)
            )
            delta = list(
                difflib.ndiff(
                    src.splitlines(), (d / "src/lib.rs").read_text().splitlines()
                )
            )
            changes.append(
                [
                    label,
                    len(current),
                    len(changed),
                    " ".join(changed),
                    len(fields),
                    " ".join(fields),
                    sloc(d / "src/lib.rs"),
                    sum(l.startswith("+ ") for l in delta),
                    sum(l.startswith("- ") for l in delta),
                ]
            )

        for role in ROLES:
            d = base / ("app-" + role)
            cli("new", role, d)
            cfg = d / "system.toml"
            old = tomllib.loads(cfg.read_text())
            snap = snapshot(d)
            src = (d / "src/lib.rs").read_text()
            build(d, role)
            compare(role, d, snap, old, src)
            if role == "sampler":
                continue
            setting = {"monitor": "replace", "actuator": "fixed", "gateway": "fmt"}[
                role
            ]
            cfg.write_text(
                cfg.read_text()
                .replace('"full"', f'"{setting}"')
                .replace('"compact"', '"fmt"')
            )
            build(d, role + "-alt")
            compare(role + "-alt", d, snap, old, src)
        d = base / "peak"
        store = base / "bitmap"
        for pkg, kind in [(d, "sampler"), (store, "pool")]:
            cli("new", kind, pkg)
            snap = snapshot(pkg)
            src = (pkg / "src/lib.rs").read_text()
            shutil.copyfile(
                fw / ("sdk/extensions/" + pkg.name + ".rs"), pkg / "src/lib.rs"
            )
            old = {}
            if pkg == d:
                cfg = d / "system.toml"
                old = tomllib.loads(cfg.read_text())
                cfg.write_text(
                    cfg.read_text().replace('"slots"', '"external"')
                    + 'backend = "../bitmap"\n'
                )
            compare(pkg.name, pkg, snap, old, src)
        build(d, "peak")
        cfg = d / "system.toml"
        original = cfg.read_text()
        # Same application, alternate backend, no source changes.
        cfg.write_text((base / "app-sampler/system.toml").read_text())
        build(d, "peak-slots")
        negatives = []
        for label, content, expect in [
            ("field", original + "extra = true\n", "unexpected fields"),
            (
                "type",
                original.replace("buffers = 2", "buffers = true"),
                "sampler.buffers",
            ),
            ("no-pool", original.split("backend =")[0], "requires backend path"),
            ("overlap", original.replace("Tagged", "OneShot"), "overlapping clients"),
            ("role", 'role = "monitor"\nregistry = "fixed"\n', "monitor.registry"),
            ("queue", original.replace("Ring", "unknown"), "sampler.queue"),
        ]:
            cfg.write_text(content)
            negatives.append([label, "manifest", cli("check", d, fail=expect)])
        cfg.write_text(original)
        (store / "src/lib.rs").write_text(
            "#![no_std]\n#[derive(Default)] pub struct Storage;\n"
        )
        negatives.append(["missing trait", "rustc", cli("build", d, fail="E0277")])
        assert before == snapshot(fw)
        table(
            "edits.csv",
            "task,files,changed,paths,fields,keys,source_sloc,added,deleted",
            changes,
        )
        table("negative.csv", "case,stage,message", negatives)
        print("SDK clean development PASS", len(before), "files unchanged")


if __name__ == "__main__":
    main()
