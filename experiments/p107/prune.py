"""Track six runtime paths in diagnostic builds only. Input is run.py's private root."""

import json, shutil, subprocess as sp, sys, tempfile
from pathlib import Path as P

sys.path.insert(0, "../tinkertoy-rs-open/.emu")
from elftools.elf.elffile import ELFFile

src = P(sys.argv[1]).resolve()
dest = P(sys.argv[2]) if len(sys.argv) == 3 else P("experiments/p107/results")
expected = {
    "p2": ["scalar", "call"],
    "clock": ["dispatch", "table", "call"],
    "gateway": ["dispatch", "table", "call"],
    "monitor": [],
    "field": ["dispatch", "table", "typed", "serve"],
}
probes = {
    "dispatch": ("dispatcher.rs", "hooks.before(r);"),
    "table": ("dispatcher.rs", "self.find(id).map(|e| e.handle)"),
    "scalar": ("dispatcher.rs", "self.find(id).map(|entry|"),
    "call": ("syscall.rs", "(self.0)(ID, value)"),
    "typed": ("syscall.rs", "let word = (self.0)"),
    "serve": ("services/typed.rs", "let r = Request {"),
}


def observe(root, target, args, names):
    sp.run(
        ["cargo", "build", "--frozen", "--release", "--target", target, *args],
        cwd=root,
        check=True,
    )
    for name in names:
        with (root / "target" / target / "release" / name).open("rb") as f:
            symbols = ELFFile(f).get_section_by_name(".symtab").iter_symbols()
            selected = [
                s.name for s in symbols if "p107_path_" in s.name and s["st_size"] > 0
            ]
            found = [k for k in probes if any("p107_path_" + k in s for s in selected)]
            assert found == expected[name], (name, found, selected)
            result[target][name] = found


result = {}
with tempfile.TemporaryDirectory(prefix="p107-trim-", dir=P.home()) as tmp:
    sdk = P(tmp) / "sdk"
    field = P(tmp) / "downstream"
    for folder in (sdk, field):
        shutil.copytree(
            src / folder.name,
            folder,
            ignore=shutil.ignore_patterns(
                "target", "out", "trace", "*.dll", "*.lib", "*.exp"
            ),
        )
    manifest = field / "Cargo.toml"
    original = manifest.read_text(encoding="utf8")
    assert (src / "sdk").as_posix() in original
    manifest.write_text(
        original.replace((src / "sdk").as_posix(), sdk.as_posix()), encoding="utf8"
    )
    for i, (name, (file, needle)) in enumerate(probes.items()):
        path = sdk / "modules/src" / file
        s = path.read_text(encoding="utf8")
        assert s.count(needle) == 1
        marker = "p107_path_" + name
        s = s.replace(needle, marker + "(); " + needle)
        s += (
            "\n#[inline(never)] fn "
            + marker
            + "(){core::hint::black_box("
            + str(23001 + i)
            + "u32);}\n"
        )
        path.write_text(s, encoding="utf8")
    for t in ["thumbv7m-none-eabi", "i686-unknown-linux-gnu"]:
        result[t] = {}
        observe(
            sdk,
            t,
            ["-p", "tt-smoke", "--features", "probe", "--bin", "p2", "--bin", "clock"],
            ["p2", "clock"],
        )
        observe(
            sdk,
            t,
            [
                "-p",
                "tt-irrigation",
                "--features",
                "boot",
                "--bin",
                "gateway",
                "--bin",
                "monitor",
            ],
            ["gateway", "monitor"],
        )
        observe(field, t, ["--features", "boot,typed"], ["field"])
for key in probes:
    assert 0 < sum(key in v for v in expected.values()) < len(expected)
(dest / "prune.json").write_text(json.dumps(result, indent=2) + "\n", newline="\n")
