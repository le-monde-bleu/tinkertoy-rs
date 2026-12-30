"""Same external project. Default P10.5 vs P10.6, --p107 compares P10.6 vs current."""

import hashlib, io, json, os, shutil, subprocess as sp, sys, tarfile
from pathlib import Path as P

sys.path[:0] = ["../tinkertoy-rs-open/.emu", "experiments/tools/n21"]
from elftools.elf.elffile import ELFFile
from scope import metrics

PIN = "eebf551c9f4f742e8132283ae5c9a2623d1b7445"
here = P("experiments/p106")
base = P("experiments/p10/results")
deps = P("../tinkertoy-rs-open/target").resolve()
root = P(sys.argv[1]).resolve()
assert not root.is_relative_to(P.cwd())
root.mkdir(exist_ok=False)
work, field = root / "sdk", root / "downstream"
out = work / "out"
out.mkdir(parents=True)
inputs = set(json.loads((base / "inputs.json").read_bytes()))
if sys.argv[2:] not in ([], ["--p107"]):
    raise ValueError("expected an empty scratch path and optional --p107")
migration = bool(sys.argv[2:])
results = (here.parent / "p107" if migration else here) / "results"
paths = [
    *sorted(inputs),
    "experiments/machine.mjs",
    "experiments/p7/check.mjs",
    "experiments/p2/check.mjs",
    "experiments/p9/check.mjs",
    "experiments/p1/baseline.json",
]
blob = sp.check_output(["git", "archive", PIN, *paths])
with tarfile.open(fileobj=io.BytesIO(blob)) as archive:
    for f in archive:
        if f.isfile():
            p = work / f.name
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(archive.extractfile(f).read().replace(b"\r\n", b"\n"))
(work / here).mkdir(parents=True)
shutil.copy(here / "field.mjs", work / here)
(field / "src").mkdir(parents=True)
shutil.copytree(work / ".cargo", field / ".cargo")
sample = P("experiments/p3/downstream")
shutil.copy(sample / "Cargo.lock", field)
manifest = (
    (sample / "Cargo.toml")
    .read_text()
    .replace("../../../", work.as_posix() + "/")
    .replace("[features]", "[features]\ntyped = []")
)
(field / "Cargo.toml").write_text(manifest, encoding="utf8")
for f in here.glob("*.rs"):
    shutil.copy(f, field / "src" / ("main.rs" if f.stem == "node" else f.name))

env = dict(
    os.environ, CARGO_INCREMENTAL="0", P9_ONLY="arm,pc,p9,gateway,monitor,actuator"
)


def node(script, *args):
    return json.loads(sp.check_output(["node", script, deps, *args], cwd=work, env=env))


def sha(b):
    return hashlib.sha256(b).hexdigest()


# Retain small loadable sections in memory, never instrument the measured firmware.
images, calls = {}, {}


def measure(p, row):
    assert sha(p.read_bytes()) == row["sha256"]
    with p.open("rb") as stream:
        e = ELFFile(stream)
        secs = [s for s in e.iter_sections() if s["sh_flags"] & 2]
        loads = [s for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]
        syms = list(e.get_section_by_name(".symtab").iter_symbols())
        assert not any("__rust_alloc" in s.name for s in syms)
        if migration:
            images[row["sha256"]] = {
                s.name: (s["sh_addr"], s.data())
                for s in secs
                if s["sh_type"] != "SHT_NOBITS"
            }
            calls[row["sha256"]] = sorted(
                [s["st_value"], s["st_size"]]
                for s in syms
                if "FnOnce9call_once" in s.name
                and s["st_info"]["type"] == "STT_FUNC"
                and s["st_size"] > 8
            )
        data = [
            (
                s.name,
                s["sh_addr"],
                s["sh_size"],
                sha(s.data()) if s["sh_type"] != "SHT_NOBITS" else None,
            )
            for s in secs
        ]
        return dict(
            elf=row["sha256"],
            allocated=sha(json.dumps(data).encode()),
            code=(
                sum(s["sh_size"] for s in secs if s["sh_type"] != "SHT_NOBITS")
                if row["target"].startswith("thumb")
                else sum(s["p_filesz"] for s in loads)
            ),
            bss=e.get_section_by_name(".bss")["sh_size"],
            memory=sum(s["p_memsz"] for s in loads),
            state=sum(s["st_size"] for s in syms if "machine5STATE" in s.name),
            stacks=sum(s["st_size"] for s in syms if "machine6STACKS" in s.name),
        )


def run(name, variant):
    print(name, flush=True)
    dest = results / name
    core = sorted(
        p.relative_to(work).as_posix()
        for folder in ("foundation", "modules/src", "composition/src")
        for p in (work / folder).rglob("*")
        if p.suffix in (".rs", ".s")
    )
    dest.mkdir(parents=True, exist_ok=True)
    stats = {
        "core": metrics(
            {k: (work / k).read_bytes().split(b"#[cfg(test)]")[0] for k in core}
        ),
        "binding": metrics(
            {variant + ".rs": (field / "src" / (variant + ".rs")).read_bytes()}
        ),
    }
    stats["sources"] = {k: sha((work / k).read_bytes()) for k in core}
    for f in [field / "src/main.rs", field / "src" / (variant + ".rs")]:
        stats["sources"]["field/" + f.name] = sha(
            f.read_bytes().replace(b"\r\n", b"\n")
        )
    if name == "p106":
        ref = json.loads((here / "results/p106/stats.json").read_bytes())
        assert stats["sources"] == ref["sources"] and stats["core"] == ref["core"]
    if migration:
        stats["systems"] = metrics(
            {
                k: (work / k).read_bytes()
                for k in sorted(inputs)
                if k.startswith("systems/") and "/src/" in k and k.endswith(".rs")
            }
        )
        stats["composition"] = metrics(
            {
                k: (work / k).read_bytes().split(b"#[cfg(test)]")[0]
                for k in core
                if k.startswith("composition/")
            }
        )
    rows = node(here / "field.mjs", field, variant)
    for r in rows:
        t = r["target"]
        image = field / "target" / t / "release/field"
        stats[t] = {"jobs": measure(image, r)}
        if t.startswith("thumb"):
            jobs = work / "target" / t / "release/jobs"
            jobs.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(image, jobs)
            fixture = dict(
                r,
                role="jobs",
                variant="p9",
                rx=r["output"].encode().hex(),
                tx=[],
                fragments=[],
            )
            (out / "p9.json").write_text(json.dumps(dict(results=[fixture])))
            sp.run([sys.executable, "-B", "experiments/p10/trace.py", work], check=True)
            for suffix in ["gz", "json"]:
                shutil.copy(out / ("p9-jobs." + suffix), dest / ("stack." + suffix))
            trace = json.loads((dest / "stack.json").read_bytes())
            assert trace["meta"]["sha256"] == r["sha256"]
            assert trace["active"]["exception_entries"] == {"11": 13}
            assert trace["active"]["saves"] == 13
    probe = node("experiments/p7/check.mjs")
    apps = node("experiments/p9/check.mjs")["results"]
    assert len(rows) == 2 and len(probe) == 4 and len(apps) == 6
    if migration:
        boot = node("experiments/p2/check.mjs")["results"]
        # Last build per target is the uninstrumented scalar port.
        assert len(boot) == 4
        probe.extend(dict(r, bin="p2") for r in boot if r["mode"] == "boot")
        assert len(probe) == 6
    for r in probe + apps:
        t = r["target"]
        binary = r.get("bin", r.get("role"))
        stats[t][binary] = measure(work / "target" / t / "release" / binary, r)
    for key, data in [("stats", stats), ("uart", rows + probe + apps)]:
        (dest / (key + ".json")).write_text(
            json.dumps(data, indent=2) + "\n", newline="\n"
        )
    return stats, rows + probe + apps


if not migration:
    a, left = run("p105", "manual")
sp.run(
    ["git", "-c", "core.autocrlf=false", "apply", "--no-index", "--unidiff-zero", "-"],
    input=(here / "from-p105.patch").read_bytes().replace(b"\r\n", b"\n"),
    cwd=work,
    check=True,
)
b, right = run("p106", "typed")
if migration:
    a, left = b, right
    for name in ("composition/src/dispatch.rs", "composition/src/typed.rs"):
        (work / name).unlink()
    for root_dir in (
        "modules/src",
        "composition/src",
        "systems/smoke/src",
        "systems/irrigation/src",
    ):
        for p in P(root_dir).rglob("*.rs"):
            # Replay P10.7 with its original module path and pinned application sources.
            if root_dir == "systems/irrigation/src" and p.name != "gateway.rs":
                continue
            target = work / (
                "modules/src/services.rs"
                if p.as_posix() == "modules/src/services/mod.rs"
                else p
            )
            current = p.read_bytes().replace(b"\r\n", b"\n")
            if not target.exists() or target.read_bytes() != current:
                target.write_bytes(current)
    for patch in ("p1010/before.patch", "p107/restore.patch"):
        sp.run(
            ["git", "-c", "core.autocrlf=false", "apply", "--no-index", "--unidiff-zero", "-"],
            input=(here.parent / patch).read_bytes().replace(b"\r\n", b"\n"),
            cwd=work, check=True,
        )
    # Historical replay uses the pinned foundation, including its original entry ABI.
    pinned = json.loads((here.parent / "p107/results/p107/stats.json").read_bytes())
    for k, digest in pinned["sources"].items():
        if k.startswith("foundation/"):
            assert sha((work / k).read_bytes()) == digest, k
    for k in inputs:
        if k.startswith(("modules/Cargo", "composition/Cargo", ".cargo/", "systems/smoke/Cargo")):
            assert (work / k).read_bytes() == P(k).read_bytes().replace(
                b"\r\n", b"\n"
            ), k
    b, right = run("p107", "typed")
changes = {}
for x, y in zip(left, right, strict=True):
    for k in ("target", "output", "rx", "tx", "fragments", "markers", "role", "bin"):
        assert x.get(k) == y.get(k), k
    t = x["target"]
    key = x.get("bin", x.get("role", "jobs"))
    if migration:
        for metric in ("code", "memory", "bss", "state", "stacks"):
            assert a[t][key][metric] == b[t][key][metric], (t, key, metric)
        old, new = x["sha256"], y["sha256"]
        if a[t][key]["allocated"] != b[t][key]["allocated"]:
            delta = changes[t + "/" + key] = {}
            assert images[old].keys() == images[new].keys()
            for label, (addr, prev) in images[old].items():
                base_addr, curr = images[new][label]
                assert (addr, len(prev)) == (base_addr, len(curr))
                diff = [(i, l, r) for i, (l, r) in enumerate(zip(prev, curr)) if l != r]
                if diff:
                    delta[label] = dict(
                        address=addr, count=len(diff), offset_old_new=diff[:12]
                    )
            if key == "jobs":
                delta.update(p106_call_once=calls[old], p107_call_once=calls[new])
    elif key != "jobs":
        assert a[t][key]["allocated"] == b[t][key]["allocated"], (t, key)
    else:
        for metric in ["state", "bss", "stacks"]:
            assert a[t][key][metric] == b[t][key][metric]
    print(
        t,
        key,
        a[t][key]["code"],
        b[t][key]["code"],
        a[t][key]["allocated"] == b[t][key]["allocated"],
    )

if migration:
    (results / "sections.json").write_text(
        json.dumps(changes, indent=2) + "\n", newline="\n"
    )
