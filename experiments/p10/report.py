"""Run from the repository with clean checkout and independent project as arguments."""

import gzip, hashlib, json, re, sys, subprocess
from pathlib import Path as P

sys.path[:0] = ["experiments/tools", "experiments/tools/n21", "../tinkertoy-rs-open/.emu"]
import scope, active_report as ar
from elftools.elf.elffile import ELFFile

clean, field = map(P, sys.argv[1:3])
out = clean / "out"


def read(p):
    return json.loads(P(p).read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def count(files):
    data = {str(p): b.replace(b"\r\n", b"\n") for p, b in files.items()}
    s = "\n".join(b.decode("utf8", "replace") for b in data.values())
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"//.*", "", s)
    m = (
        scope.metrics(data)
        if not any(p.endswith((".cpp", ".hpp")) for p in data)
        else {}
    )
    m.update(
        files=len(data),
        code=sum(bool(l.strip()) for l in s.splitlines()),
        decisions=len(
            re.findall(
                r"\b(?:if|switch|match|while|loop)\b|\bfor\s*(?:\(|[^;{}\n]+? in )|&&|\|\|",
                s,
            )
        ),
        public_types=len(re.findall(r"\bpub\s+(?:enum|struct|type|union)\s", s)),
        inputs={p: sha(b) for p, b in sorted(data.items())},
    )
    return m


pin = read("experiments/p1/baseline.json")["n30"]
old = set(read("results/open-assembly/n21/scope.json")["sources"])
keys = old & (
    set(read("results/open-assembly/n20/scope.json")["inputs"])
    | {"components/bounded.rs", "systems/common/node.rs", "systems/common/session.rs"}
)


def git(p):
    return subprocess.check_output(["git", "show", pin["base"] + ":" + p])


n30 = count({p: git(p) for p in keys})
assert all(n30[k] == v for k, v in pin["metrics"]["framework"].items())


def rust(paths):
    return count(
        {
            p.relative_to(clean).as_posix(): p.read_bytes().split(b"#[cfg(test)]")[0]
            for name in paths.split()
            for p in (clean / name).rglob("*")
            if p.suffix in (".rs", ".s") and "tests" not in p.parts
        }
    )


cpp = P("../tinkertoy-rs/target/ref")


def original(paths):
    return count(
        {
            p.relative_to(cpp).as_posix(): p.read_bytes()
            for name in paths.split()
            for p in (cpp / name).rglob("*")
            if p.suffix.lower() in (".c", ".cpp", ".hpp", ".h", ".s")
            and not {"Dependencies", "CMSIS"} & set(p.parts)
        }
    )


counts = dict(
    n30=n30,
    core=rust("foundation modules composition"),
    machine=rust("foundation"),
    wiring=rust("systems/irrigation/src"),
    apps=rust("apps/protocol/src apps/monitor/src apps/actuator/src apps/gateway/src"),
    cpp=original(
        "Architecture Execution/Sources MemoryAllocator/Sources Runtime Scheduler/Sources TinkerLibrary/TinkerLibrary"
    ),
    cpp_nodes=original(
        "Kernel-Moisture/Sources Kernel-Actuator/Sources Kernel-Gateway/Sources"
    ),
)
images = {}


def elf(k, p, h=None):
    digest = sha(p.read_bytes())
    assert h is None or h == digest, (k, h, digest)
    with p.open("rb") as stream:
        e = ELFFile(stream)
        sections = [s for s in e.iter_sections() if s["sh_flags"] & 2]
        loads = [s for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]
        symbols = list(e.get_section_by_name(".symtab").iter_symbols())
        assert not any(
            re.search(r"__rust_(?:alloc|dealloc|realloc)|^malloc$|^free$", s.name)
            for s in symbols
        )
        d = images[k] = dict(
            sha256=digest,
            sections={
                s.name: [s["sh_addr"], s["sh_size"], s["sh_type"]] for s in sections
            },
            image=sum(s["sh_size"] for s in sections if s["sh_type"] != "SHT_NOBITS"),
            sram_sections=sum(
                s["sh_size"]
                for s in sections
                if 0x20000000 <= s["sh_addr"] < 0x20002000
            ),
            writable=sum(s["sh_size"] for s in sections if s["sh_flags"] & 1),
            file=sum(s["p_filesz"] for s in loads),
            memory=sum(s["p_memsz"] for s in loads),
            state=sum(s["st_size"] for s in symbols if "machine5STATE" in s.name),
            stacks=sum(s["st_size"] for s in symbols if "machine6STACKS" in s.name),
        )
        if k.startswith("arm/") and k.count("/") == 2:
            v, role = k.split("/")[1:]
            if v == "original":
                return
            key = (
                ("cpp" if v == "fixed" else "p9" if v == "current" else v) + "-" + role
            )
            r = read(out / (key + ".json"))
            raw = gzip.decompress((out / (key + ".gz")).read_bytes())
            assert (
                digest == r["meta"]["sha256"]
                and json.loads(json.dumps(ar.replay(r["meta"], raw))) == r["active"]
            )
            lo, size = r["meta"]["stacks"]["irq"]
            used, pc = max(
                (lo + size - msp, pc)
                for seq, prev, pc, sp, msp, psp, x in ar.RECORD.iter_unpack(raw[:-8])
                if seq < r["active"]["first"] and lo <= msp <= lo + size
            )
            d.update(
                startup=used,
                pc=hex(pc),
                at=[
                    s.name
                    for s in symbols
                    if s["st_value"] & ~1 <= pc < (s["st_value"] & ~1) + s["st_size"]
                    and s["st_info"]["type"] == "STT_FUNC"
                ],
                water=r["water"],
                active=[r["active"][i] for i in ("kernel", "user", "joint")],
            )


def arch(t):
    return "arm/" if t.startswith("thumb") else "ia/"


for r in read(out / "p9.json")["results"]:
    t, v, name = r["target"], r["variant"], r["role"]
    if v == "p9":
        path = clean / "target" / t / "release" / name
        v = "current"
    elif v == "n30":
        path = clean / "target" / ("p9-" + name) / t / "release/node"
    else:
        path = clean / "results/2026-12-18-acceptance/accept-apps" / v
        v = "fixed"
        elf("arm/original/" + name, P("results/2026-12-18") / ("cpp-" + name + ".elf"))
    elf(arch(t) + v + "/" + name, path, r["sha256"])
for r in read(out / "field.json") + read(out / "routes.json"):
    t, name = r["target"], r["variant"]
    folder = (
        P(sys.argv[3]) if name in ("direct", "table", "hooks", "compact") else field
    )
    elf(arch(t) + name, folder / (t + "-" + name), r["sha256"])
for key, r in read(out / "after.json")["images"].items():
    t, name = key.split("/")
    if name not in ("monitor", "actuator", "gateway"):
        elf(arch(t) + name, clean / "target" / t / "release" / name, r["sha256"])
for k, v in counts.items():
    print(
        k,
        *[
            v.get(i)
            for i in "files code decisions branches loops short_circuit traits macros public_types".split()
        ]
    )
for k, v in images.items():
    print(
        k,
        *[
            v[i]
            for i in (
                ["image", "writable"] if k.startswith("arm") else ["file", "memory"]
            )
        ],
        v["state"],
        v["stacks"],
        v.get("startup", ""),
        str(v.get("at", ""))[:48]
    )
(out / "report.json").write_text(
    json.dumps(dict(counts=counts, images=images), indent=2) + "\n"
)
