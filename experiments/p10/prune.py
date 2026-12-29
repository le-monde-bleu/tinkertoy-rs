"""Differential reachability probes, confined to a disposable source copy."""

import hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path as P

clean, field = map(lambda x: P(x).resolve(), sys.argv[1:])
out = clean / "out"
targets = ["thumbv7m-none-eabi", "i686-unknown-linux-gnu"]


def build(target, name):
    local = name in ("queue", "scan", "pool", "buddy")
    args = (
        ["--features", "boot" if name == "queue" else "boot," + name]
        if local
        else ["-p", "tt-irrigation", "--bin", name, "--features", "boot"]
    )
    cwd = root / "air" if local else root
    subprocess.run(
        ["cargo", "build", "-q", "--release", "--target", target, "--frozen", *args],
        cwd=cwd,
        check=True,
    )
    return hashlib.sha256(
        (
            cwd / "target" / target / "release" / ("field" if local else name)
        ).read_bytes()
    ).hexdigest()


def probe(label, path, pattern, yes, no, index=0):
    file = root / path
    original = file.read_bytes().replace(b"\r\n", b"\n")
    parts = original.split(pattern.encode())
    assert len(parts) > index + 1
    parts[index + 1] = b" core::hint::black_box(7181u32);" + parts[index + 1]
    file.write_bytes(pattern.encode().join(parts))
    row = {}
    for name in [yes, no]:
        actual = build(target, name)
        row[name] = dict(control=base[name], probe=actual, changed=actual != base[name])
    file.write_bytes(original)
    results[target][label] = row
    print(target, label, [v["changed"] for v in row.values()], flush=True)


results = {}
with tempfile.TemporaryDirectory(dir=P.home(), prefix="p10-trim-") as tmp:
    root = P(tmp)
    for name in (".cargo", "foundation", "modules", "composition", "systems", "apps"):
        shutil.copytree(
            clean / name, root / name, ignore=shutil.ignore_patterns("target")
        )
    for name in ("Cargo.lock", "Cargo.toml"):
        shutil.copy(clean / name, root)
    shutil.copytree(
        field,
        root / "air",
        ignore=shutil.ignore_patterns(".cargo", "target", "thumb*", "i686*"),
    )
    manifest = root / "air/Cargo.toml"
    manifest.write_text(manifest.read_text().replace(clean.as_posix(), root.as_posix()))
    for i, target in enumerate(targets):
        results[target] = {}
        base = {
            name: build(target, name)
            for name in "queue scan pool buddy actuator monitor".split()
        }
        probe(
            "linked",
            "modules/src/scheduler/mod.rs",
            "before: fn(usize, usize, usize) -> bool) {",
            "queue",
            "scan",
        )
        for j, name in enumerate(("pool", "buddy")):
            probe(
                name,
                "modules/src/memory/mod.rs",
                "fn take(&mut self, size: usize) -> Option<Extent> {",
                name,
                "buddy" if not j else "pool",
                j,
            )
        f = ["foundation/arm/mod.rs", "foundation/ia32/pc.rs"][i]
        probe("rx", f, ["if receive {\n", "if rx {"][i], "actuator", "queue")
        probe("timer", f, ["if periodic {", "if timer {"][i], "monitor", "actuator")
(out / "prune.json").write_text(json.dumps(results, indent=2) + "\n")
assert all(
    [x["changed"] for x in pair.values()] == [True, False]
    for t in results.values()
    for pair in t.values()
)
