"""Check release binaries, not symbol names alone. Supply clean, air, routes and ARM objdump."""

from pathlib import Path as P
import hashlib, json, re, sys, subprocess

sys.path.insert(0, "../tinkertoy-rs-open/.emu")
from elftools.elf.elffile import ELFFile

clean, air, routes, armdump = map(P, sys.argv[1:])
out = clean / "out"
images = json.loads((out / "report.json").read_bytes())["images"]


def digest(b):
    return hashlib.sha256(b).hexdigest()


def inspect(image, tool):
    with image.open("rb") as f:
        e = ELFFile(f)
        alloc = [
            (
                s.name,
                s["sh_addr"],
                s["sh_size"],
                digest(s.data()) if s["sh_type"] != "SHT_NOBITS" else None,
            )
            for s in e.iter_sections()
            if s["sh_flags"] & 2
        ]
        funcs = {
            s.name: s["st_size"]
            for s in e.get_section_by_name(".symtab").iter_symbols()
            if s["st_info"]["type"] == "STT_FUNC"
        }
    dis = subprocess.check_output([tool, "-d", image]).split(
        b"Disassembly of section .text:"
    )[-1]
    assert dis.strip() and not re.search(
        rb"<(?:__rust_(?:alloc|dealloc)|malloc|free)>", dis
    )
    return dict(
        sha256=digest(image.read_bytes()),
        mapped=digest(json.dumps(alloc).encode()),
        asm=digest(dis),
        top=sorted(funcs.items(), key=lambda x: -x[1])[:8],
        copy={k: v for k, v in funcs.items() if "memmove" in k or "copy_within" in k},
    )


audit = {}
for arch, t, tool in [
    ("arm", "thumbv7m-none-eabi", armdump),
    ("ia", "i686-unknown-linux-gnu", "objdump"),
]:
    items = audit[arch] = {}
    for k, d in images.items():
        if not k.startswith(arch + "/"):
            continue
        name = k.split("/")[-1]
        if k.count("/") == 2 and "/current/" not in k:
            continue
        if name in (
            "monitor",
            "actuator",
            "gateway",
            "p7",
            "clock",
            "p2",
            "events",
            "threads",
        ):
            image = clean / "target" / t / "release" / name
        else:
            image = (
                routes if name in ("hooks", "table", "direct", "compact") else air
            ) / (t + "-" + name)
        items[name] = inspect(image, tool)
        assert items[name]["sha256"] == d["sha256"]
    for name in ("monitor", "actuator"):
        old = clean / "target-initial" / t / "release" / name
        if old.exists():
            items["before-" + name] = inspect(old, tool)
            assert items["before-" + name]["copy"] and not items[name]["copy"]
    print(
        arch,
        "direct/table identical loaded sections",
        items["direct"]["mapped"] == items["table"]["mapped"],
    )
    print(
        arch,
        "queue/local identical loaded sections",
        items["queue"]["mapped"] == items["local"]["mapped"],
    )
(out / "disassembly.json").write_text(json.dumps(audit, indent=2) + "\n")
