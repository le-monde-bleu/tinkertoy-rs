from pathlib import Path as P
import sys, subprocess as sp, json, shutil, tempfile

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
from elftools.elf.elffile import ELFFile
import run as r

if not __debug__:
    raise RuntimeError
dest = P("experiments/p19/results")
dest.mkdir(exist_ok=True)
pin = "ab93e24e207ec990ec222806253cd86b63eb82a4"
arm = "thumbv7m-none-eabi"


def inspect(path, row):
    assert row["sha256"] == r.sha(path)
    with path.open("rb") as f:
        elf = ELFFile(f)
        names = {
            s.name: s["st_size"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }
        assert not any(
            "__rust_alloc" in n or n in ("malloc", "free", "__rust_realloc")
            for n in names
        )
        seg = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        row.update(
            load=r.hashlib.sha256(b"".join(s.data() for s in seg)).hexdigest(),
            file=sum(s["p_filesz"] for s in seg),
            memory=sum(s["p_memsz"] for s in seg),
            sections={
                s.name: s["sh_size"] for s in elf.iter_sections() if s["sh_flags"] & 2
            },
            state=names.get("tt_state", 0),
            stacks=names["tt_stacks"],
            pool={n: v for n, v in names.items() if "4PIPE" in n or "4POOL" in n},
        )
        if row["target"] == arm:
            row["flash"] = sum(
                s["sh_size"]
                for s in elf.iter_sections()
                if s["sh_flags"] & 2 and s["sh_type"] != "SHT_NOBITS"
            )
    print(row.get("role"), row["target"], row["file"], flush=True)
