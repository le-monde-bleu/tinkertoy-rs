"""Measure source footprints and ARM allocated sections on the frozen checkout."""

import re
from run import P, sys, sha, read, write, cpp, deps, hashlib

sys.path.insert(0, str(deps.parent / ".emu"))
from elftools.elf.elffile import ELFFile

w = P(sys.argv[1])
out = w / "out"
old = read(w / "experiments/p10/results/report.json")["counts"]


def count(root, paths):
    inputs = {}
    lines = 0
    for name in sorted(paths):
        data = (root / name).read_bytes().replace(b"\r\n", b"\n")
        inputs[name] = hashlib.sha256(data).hexdigest()
        s = data.decode("utf8", "replace")
        if name.endswith(".rs"):
            s = s.split("#[cfg(test)]")[0]
            s = re.sub(r"(?ms)^#\[test\].*?^\}", "", s)
        s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
        lines += sum(bool(line.strip()) for line in re.sub(r"//.*", "", s).splitlines())
    return dict(files=len(inputs), code=lines, inputs=inputs)


counts = {}
for k in ("cpp", "cpp_nodes"):
    counts[k] = count(cpp, old[k]["inputs"])
    assert counts[k]["inputs"] == old[k]["inputs"]
for k, dirs in dict(
    core="foundation modules/src composition/src",
    wiring="systems/irrigation/src",
    apps="apps/monitor/src apps/actuator/src apps/gateway/src",
).items():
    counts[k] = count(
        w,
        [
            p.relative_to(w).as_posix()
            for d in dirs.split()
            for p in (w / d).rglob("*")
            if p.suffix in (".rs", ".s") and "tests" not in p.parts
        ],
    )
print({k: v["code"] for k, v in counts.items()})
images = {}


def measure(key, p, digest):
    assert sha(p) == digest
    with p.open("rb") as f:
        elf = ELFFile(f)
        secs = {
            s.name: [s["sh_addr"], s["sh_size"], s["sh_type"]]
            for s in elf.iter_sections()
            if s["sh_flags"] & 2
        }
        flash = sum(n for a, n, t in secs.values() if t != "SHT_NOBITS")
        ram = sum(
            n
            for name, (a, n, t) in secs.items()
            if 0x20000000 <= a < 0x20002000 and name != ".stacks"
        )
        images[key] = dict(sha256=digest, flash=flash, static=ram, sections=secs)
        print(key, flash, ram, list(secs))


for role in ("monitor", "actuator", "gateway"):
    name = f"cpp-{role}.elf"
    measure(
        "original-" + role,
        w / "results/2026-12-18" / name,
        read(out / "cpp-build.json")[name]["rebuilt"],
    )
for v in read(out / "p9.json")["results"]:
    if v["target"].startswith("thumb"):
        rust = v["variant"] == "p9"
        p = (
            w / "target" / v["target"] / "release" / v["role"]
            if rust
            else w / "results/2026-12-18-acceptance/accept-apps" / v["variant"]
        )
        measure(("p9-" if rust else "cpp-") + v["role"], p, v["sha256"])
write(out / "report.json", dict(images=images, counts=counts))
