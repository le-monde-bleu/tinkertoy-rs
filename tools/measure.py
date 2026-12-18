"""Section sizes and stack watermarks. All addresses are from the loaded ELF."""

from pathlib import Path
import sys, json, statistics, hashlib

sys.path.insert(0, str(Path(".emu").resolve()))
from elftools.elf.elffile import ELFFile

BASE = 0x20000000


def layout(image):
    with image.open("rb") as stream:
        elf = ELFFile(stream)
        sections = [s for s in elf.iter_sections() if s["sh_flags"] & 2]
        flash = sum(s.data_size for s in sections if s["sh_addr"] < 65536)
        ram = sum(
            s.data_size
            for s in sections
            if s["sh_addr"] >= BASE and s.name != ".stacks"
        )
        stacks = elf.get_section_by_name(".stacks")
        if stacks is not None:
            kernel = (6144, 8192)
            stride = 1040 if stacks.data_size % 1040 == 0 else 1024
            start = stacks["sh_addr"] - BASE
            users = [
                (i + stride - 1024, i + stride)
                for i in range(start, start + stacks.data_size, stride)
            ]
        else:
            sym = elf.get_section_by_name(".symtab")

            def addr(n):
                return sym.get_symbol_by_name(n)[0]["st_value"] - BASE

            kernel = addr("gKernelStackStart"), addr("gKernelStackEnd")
            # ARM MemoryHeader is 16 bytes. Consecutive allocations in initThreads.
            begin = addr("sram") + 16
            users = [
                (begin + i * 1040, begin + i * 1040 + 1024)
                for i in range(4 if image.stem.split("-")[-1] == "gateway" else 1)
            ]
        return flash, ram, kernel, users


def connect_qmp(proc):
    def reply():
        while True:
            data = json.loads(proc.stdout.readline())
            if "error" in data:
                raise RuntimeError(data)
            if "return" in data or "QMP" in data:
                return data

    def command(action, **params):
        proc.stdin.write(
            (json.dumps({"execute": action, "arguments": params}) + "\n").encode()
        )
        proc.stdin.flush()
        return reply()["return"]

    reply()
    command("qmp_capabilities")
    return command


def dump(proc, image, size=8192, command=None):
    if command is None:
        command = connect_qmp(proc)
    command("stop")
    path = image.with_suffix(".ram")
    command("pmemsave", val=BASE, size=size, filename=path.as_posix())
    image.with_suffix(".regs").write_text(
        command("human-monitor-command", **{"command-line": "info registers"})
    )


def report(image):
    flash, ram, kernel, users = layout(image)
    data = image.with_suffix(".ram").read_bytes()
    assert len(data) == 8192

    def peak(pair):
        start, end = pair
        region = data[start:end]
        return len(region.lstrip(b"\xa5"))

    return dict(
        flash=flash,
        static_ram=ram,
        kernel=peak(kernel),
        users=list(map(peak, users)),
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    results = {}
    for version in [
        "cpp-uart-idle" if "--corrected" in sys.argv else "cpp",
        "rust",
        "fmt",
    ]:
        root = Path("target", version)
        roles = ["gateway"] if version == "fmt" else ["monitor", "actuator", "gateway"]
        summary = {role: report(root / (role + ".elf")) for role in roles}
        t = json.loads((root / "times.json").read_text())
        summary["time_ms"] = dict(
            n=len(t),
            min=min(t),
            max=max(t),
            median=statistics.median(t),
            mean=statistics.mean(t),
            sd=statistics.pstdev(t),
        )
        results[version] = summary
    print(json.dumps(results, indent=2))
