"""Archive per-section RAM overlaps and ELF loads for offline checking."""

from loop import r, roles, w, image
from elftools.elf.elffile import ELFFile

out = w / "out"
table = {}
for role in roles:
    extra = ["word"] if role == "gateway" and (w / "word.elf").exists() else []
    for system in ["original", "cpp", "rust", "freertos", "zephyr", *extra]:
        p = (
            w / "results/2026-12-18" / ("cpp-" + role + ".elf")
            if system == "original"
            else image(system, role)
        )
        key = ("p9" if system == "rust" else system) + "-" + role
        stacks = {}
        if system != "original":
            meta = r.read(out / (key + ".json"))["meta"]
            assert meta["sha256"] == r.sha(p)
            stacks = meta["stacks"]
        with p.open("rb") as f:
            elf = ELFFile(f)
            sections = [
                [s.name, s["sh_addr"], s["sh_size"], s["sh_type"]]
                for s in elf.iter_sections()
                if s["sh_flags"] & 2 and s["sh_size"]
            ]
        flash = ram = 0
        for name, a, n, t in sections:
            if t != "SHT_NOBITS":
                flash += n
            if 0x20000000 <= a < 0x20010000 and name != ".stacks":
                ram += n - sum(
                    max(0, min(a + n, b + l) - max(a, b)) for b, l in stacks.values()
                )
        reserved = (
            sum(l for b, l in stacks.values()) + 16 * (len(stacks) - 1)
            if system in ("cpp", "rust", "word")
            else sum(l for b, l in stacks.values())
        )
        table[key] = dict(
            sha256=r.sha(p),
            sections=sections,
            flash=flash,
            static=ram,
            budget=ram + reserved if stacks else None,
        )
        print(key, flash, ram, table[key]["budget"])
r.write(out / "layout.json", table)
