"""Additional operation probes, run in the independent checkout; --check replays the archives."""

from pathlib import Path
import sys, struct, csv, shutil, subprocess as sp, tempfile, io

sys.path[:0] = [".emu", "tools/r35"]
import unicorn as u
from unicorn import arm_const as a
from elftools.elf.elffile import ELFFile
import frames35

HERE = Path(__file__).resolve().parent


def table(path, header, items, record):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header.split())
    w.writerows(items)
    if record:
        path.write_text(buf.getvalue(), newline="\n")
    assert path.read_text() == buf.getvalue(), path


def compile_arm(out, case, backend, guard):
    from run35 import copy

    with tempfile.TemporaryDirectory(dir="target") as tmp:
        d = Path(tmp).resolve()
        control = copy(d, case)
        dep = lambda p: Path(p).resolve().as_posix()
        (d / "Cargo.toml").write_text(
            f"""[package]
name="tt-probe"
version="0.1.0"
edition="2021"
[dependencies]
tt-resource-guards={{path="{dep('components/resource-guards')}"}}
tinkertoy-rs={{path="{dep('.')}"}}
tt-control={{path="components/control"}}
tt-contracts={{path="src/contracts"}}
[profile.release]
panic="abort"
lto=true
opt-level="s"
codegen-units=1
""",
            encoding="utf8",
        )
        s = (HERE / "queue.rs").read_text()
        for k, v in {
            "PROVIDER": "Lazy<4,4,Levels>" if backend == "lazy" else "Linked<4,4>",
            "KEY": "tt_contracts::identity::Ticket" if case == "E" else "u16",
            "SELECTED": "CheckedReady<Raw,4,4>" if guard else "Raw",
            "CONSTRUCTOR": ("CheckedReady::new({})" if guard else "{}").format(
                "Lazy::new(Levels)" if backend == "lazy" else "Linked::default()"
            ),
        }.items():
            s = s.replace(k, v)
        (d / "src/main.rs").write_text(s)
        # Link only the exact entry points called by our small emulator.
        sp.run(
            [
                "cargo",
                "rustc",
                "--offline",
                "--release",
                "--target",
                "thumbv7m-none-eabi",
                "--bin",
                "tt-probe",
                "--",
                "-C",
                "link-arg=--entry=initialize",
                *[
                    f"-Clink-arg=--undefined={name}"
                    for name in ("enqueue", "select_head", "withdraw", "SIZES")
                ],
            ],
            cwd=d,
            check=True,
        )
        shutil.copyfile(d / "target/thumbv7m-none-eabi/release/tt-probe", out)


def run_arm(path):
    cpu = u.Uc(u.UC_ARCH_ARM, u.UC_MODE_THUMB | u.UC_MODE_MCLASS)
    cpu.mem_map(0, 0x200000)
    cpu.mem_map(0x20000000, 0x10000)
    with path.open("rb") as f:
        elf = ELFFile(f)
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD":
                cpu.mem_write(seg["p_vaddr"], seg.data())
        sym = {
            s.name: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }
    sizes = struct.unpack("<8I", cpu.mem_read(sym["SIZES"], 32))
    counter = [0]

    def tick(*args):
        counter[0] += 1

    cpu.hook_add(u.UC_HOOK_CODE, tick)

    def call(name, l=0, i=0):
        counter[0] = 0
        for r, v in [
            (a.UC_ARM_REG_SP, 0x2000F000),
            (a.UC_ARM_REG_LR, 0x1F0001),
            (a.UC_ARM_REG_R0, 0x20000100),
            (a.UC_ARM_REG_R1, l),
            (a.UC_ARM_REG_R2, i),
        ]:
            cpu.reg_write(r, v)
        cpu.emu_start(sym[name] | 1, 0x1F0000, count=10000)
        assert cpu.reg_read(a.UC_ARM_REG_PC) == 0x1F0000, name
        return cpu.reg_read(a.UC_ARM_REG_R0), counter[0]

    rows = []
    from itertools import permutations

    for order in permutations(range(4)):
        assert call("initialize")[0] == sizes[2]
        queue = []
        for i in order:
            rank = [1, 3, 2, 3][i]
            _, n = call("enqueue", rank, i)
            rows.append(["push", len(queue), n])
            queue.append((rank, i))
            queue.sort(key=lambda x: -x[0])
        while queue:
            rank, i = queue[0]
            result, n = call("select_head")
            assert result == 1 + i + rank * 4
            rows.append(["top", len(queue), n])
            call("withdraw", rank, i)
            queue.pop(0)
        assert call("select_head")[0] == 0
    return sizes, rows


def queues(dst, record):
    sizes = []
    work = []
    for c, q, g in [
        ("Q", "lazy", 0),
        ("T", "lazy", 1),
        ("E", "linked", 0),
        ("P", "linked", 1),
    ]:
        path = dst / (c + ".elf")
        if record:
            compile_arm(path, c, q, g)
        fields, rows = run_arm(path)
        sizes.append([c, q, g, *fields])
        work.extend([[q, g, *r] for r in rows])
    table(
        dst / "layout.csv",
        "control queue guard dual queue_raw queue_actual free checked_free buddy checked_buddy ring",
        sizes,
        record,
    )
    table(
        dst / "queue.csv", "queue guard operation occupied instructions", work, record
    )


if __name__ == "__main__":
    assert __debug__
    dst = Path("target/probes36")
    dst.mkdir(exist_ok=True)
    queues(dst, "--record" in sys.argv)
