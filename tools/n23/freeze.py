"""Freeze or replay N23. All inputs are relative to repository root."""

import csv, gzip, hashlib, io, json, sys, subprocess as sp
from pathlib import Path as P

sys.path[:0] = ["tools/n10", "tools/n5"]
from boot import board
import run5

assert __debug__
out = P("results/open-assembly/n23")
raw = P("target/n23")
base = out.parent / "n22"
live = "--record" in sys.argv
if live:
    out = raw / "capture"
    out.mkdir(parents=True, exist_ok=False)
else:
    manifest = json.loads((out / "integrity.json").read_bytes())
    assert manifest == {
        p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in out.rglob("*")
        if p.is_file() and p.name != "integrity.json"
    }


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def git(*args):
    return sp.check_output(["git", *args]).decode().strip()


def emit(name, obj):
    f = out / name
    if live:
        f.parent.mkdir(exist_ok=True, parents=True)
        f.write_text(
            json.dumps(obj, indent=1, ensure_ascii=False) + "\n",
            encoding="utf8",
            newline="\n",
        )
    assert read(f) == obj, name


def sections(b):
    return {
        s.name: [s["sh_addr"], s.data_size, s["sh_flags"], sha(s.data())]
        for s in board.ELFFile(io.BytesIO(b)).iter_sections()
        if s["sh_flags"] & 2
    }


def norm(row):
    if row["role"] == "edge":
        return [{k: v for k, v in f.items() if k != "us"} for f in row["frames"]]
    return row["frames"]


pin = "4dff93a765636a15e13758604eb0d2ba70cf7c7d"
n22 = "1cc5ddafbd2e625eccaa2f04e23c44f04c2561c0"
roots = "apps components systems assembly examples/n15 src platforms board.ld Cargo.toml results/open-assembly/n22 results/resource-lab tools/resource-lab".split()
trees = {r: git("rev-parse", pin + ":" + r) for r in roots}
assert all(git("rev-parse", n22 + ":" + r) == trees[r] for r in roots[:-2])
emit(
    "baseline.json",
    dict(
        n22=n22,
        lab=pin,
        plan=git("rev-parse", "6d1b10bea37a735c0adbeda57fa4caad4c41bded^{commit}"),
        trees=trees,
        sidebar="e668c06f3f7fb004d294a235b7d22258988d7e3aef58b00425d78d6174286ae9",
    ),
)
if live:
    assert not git("diff", "--name-only", pin, "--", *roots)
    rust = P(sp.check_output(["rustc", "--print", "sysroot"], text=True).strip())
    tools = {
        k: sha((rust / k).read_bytes())
        for k in [
            "bin/rustc.exe",
            "bin/cargo.exe",
            "lib/rustlib/x86_64-pc-windows-msvc/bin/rust-lld.exe",
        ]
    }
    for k in [
        "xpack-qemu-arm-9.2.4-1/bin/qemu-system-arm.exe",
        "ia32/seabios.bin",
        "ia32/node_modules/v86/build/libv86.mjs",
        "ia32/node_modules/v86/build/v86.wasm",
    ]:
        tools[k] = sha((P("target") / k).read_bytes())
    for target in ["thumbv7m-none-eabi", "i686-unknown-linux-gnu"]:
        for lib in sorted((rust / "lib/rustlib" / target / "lib").glob("*.rlib")):
            tools[target + "/" + lib.name] = sha(lib.read_bytes())
    emit(
        "tools.json",
        dict(
            hashes=tools,
            versions=[
                sp.check_output(cmd.split(), text=True).strip()
                for cmd in ["rustc -Vv", "cargo -V", "node -v", "python -V"]
            ],
            config=P("examples/n15/.cargo/config.toml").read_text(),
        ),
    )
    if (raw / "sixth.sha256").exists():
        (out / "sixth.sha256").write_bytes((raw / "sixth.sha256").read_bytes())
    log = sp.check_output(
        [
            "cargo",
            "test",
            "--frozen",
            "--manifest-path",
            "tools/n23/probe/Cargo.toml",
            "--target-dir",
            "target/n23/probe",
            "--lib",
            "--",
            "--test-threads=1",
        ],
        text=True,
    )
    (out / "host.txt").write_text(log.strip() + "\n", newline="\n")
if not live:
    relations = list(
        csv.DictReader((out / "relations.csv").read_text(encoding="utf8").splitlines())
    )
    assert len(relations) == len({r["id"] for r in relations}) == 16
    assert {r["app"] for r in relations} == set(
        "monitor actuator thermal gateway lifecycle pipeline sampler edge".split()
    )
    for r in relations:
        assert (
            None not in r
            and all(r.values())
            and all(r["RP" + str(i)] for i in range(1, 7))
        )
        assert r["anchor"] in git("show", pin + ":" + r["source"])
assert "6 passed; 0 failed" in (out / "host.txt").read_text()
assert len(read(base / "jobs.json")) == 47 and all(
    j["exit"] == 0 for j in read(base / "jobs.json").values()
)
assert sum(read(base / "miri.json").values()) == 220
matrix = {}
summary = {}
for a in ["arm", "ia32"]:
    candidates = {k: c for k, c, _ in run5.candidates(a)}
    for p in sorted((base / a).glob("*.json")):
        d = read(p)
        matrix[a + "/" + p.stem] = [
            d["features"],
            d["diagnostic"] or "run",
            sha(p.read_text().encode()),
        ]
    for ref in sorted((base / ("defaults-" + a)).glob("*.json")):
        old = read(ref)
        r = old["role"]
        key = a + "-" + r
        b = gzip.decompress((base / "ir" / ("22-" + key + ".elf.gz")).read_bytes())
        assert sha(b) == old["sha256"]
        frozen = sections(b)
        names = ["relocated", "aligned"] + (
            ["F", "R", "off"] if a == "arm" and r in ["edge", "pipeline"] else []
        )
        for variant in names:
            if (
                live
                and variant in ("F", "R", "off")
                and not (raw / "sixth.sha256").exists()
            ):
                continue
            name = variant + "/" + key + ".json"
            if live:
                folder, work = {
                    "relocated": ("", "rebuild23"),
                    "aligned": ("aligned", "aligned23"),
                }.get(variant, (variant + "-run", "arch23" + variant))
                d = read(raw / folder / ref.parent.name / ref.name)
                elf = P("target", work + "-" + a, "default-" + r + ".elf").read_bytes()
                assert sha(elf) == d["sha256"]
                emit(name, dict(run=d, alloc=sections(elf)))
            rec = read(out / name)
            d = rec["run"]
            assert d["features"] == [] and d["no_heap"] and d["key"] == old["key"]
            if r in ("sampler", "edge"):
                run5.check(None, r, candidates[ref.stem], a, d.get("base"), d["frames"])
            if variant == "aligned":
                assert d["sha256"] == old["sha256"] and rec["alloc"] == frozen
                assert d["sizes"] == old["sizes"] and norm(d) == norm(old)
            if variant in ("F", "R", "off"):
                assert (
                    d["sizes"][0]
                    == {"edge": [3446, 2955, 3542], "pipeline": [8322, 6336, 8322]}[r][
                        ["F", "R", "off"].index(variant)
                    ]
                )
                if r == "pipeline":
                    assert norm(d) == norm(old)
            summary[variant + "/" + key] = dict(
                sizes=d["sizes"],
                equal_elf=d["sha256"] == old["sha256"],
                different_sections=sorted(
                    k
                    for k in frozen.keys() | rec["alloc"].keys()
                    if frozen.get(k) != rec["alloc"].get(k)
                ),
                history=norm(d) == norm(old),
            )
assert (
    len(summary) == (32 if live and not (raw / "sixth.sha256").exists() else 38)
    and len(matrix) == 238
    and sum(v[1] == "run" for v in matrix.values()) == 222
)
emit("matrix.json", matrix)
emit("comparison.json", summary)
sp.run(
    [sys.executable, "-B", "tools/resource-lab/check.py", "results/resource-lab"],
    check=True,
)
print(
    "PASS 16 aligned, 16 relocated,",
    len(summary) - 32,
    "historical, 238 configuration records",
)
