"""Trace every guest instruction with the QEMU 9.2.4 x64 Windows plugin."""

import argparse, hashlib, json, subprocess as sp
from pathlib import Path
from board import device, message, receive, request, response
from measure import ELFFile, layout, BASE
from rtos_water import symbols, ROLES, exercise

SYSTEMS = ("cpp", "rust", "freertos", "zephyr")
ROOT = Path("target/trace")
DLL = ROOT / "sp.dll"


def build():
    ROOT.mkdir(exist_ok=True)
    sp.run(
        [
            "rustc",
            "--edition",
            "2021",
            "--crate-type",
            "cdylib",
            "-Cpanic=abort",
            "-O",
            "tools/trace_sp.rs",
            "-o",
            DLL,
        ],
        check=True,
    )


def describe(system, role, variant=None):
    image = Path("target", variant or system, role + ".elf")
    sha = hashlib.sha256(image.read_bytes()).hexdigest()
    if system in ("rust", "cpp"):
        reference = json.loads(Path("results/2026-12-18-ia32/summary.json").read_text())
        _, _, kernel, users = layout(image)
        labels = (
            ["shared"]
            if len(users) == 1
            else ["idle", "translator1", "translator2", "translator3"]
        )
        if len(users) == 2:
            labels = ["owner", "worker"]
        if role == "lifecycle":
            labels = ["parent", "child", "unused2", "unused3"]
        regions = {
            k: [BASE + lo, hi - lo]
            for k, (lo, hi) in zip(labels + ["irq"], users + [kernel], strict=True)
        }
    else:
        reference = json.loads(
            Path("results/2026-12-18-ports/summary.json").read_text()
        )
        regions = symbols(image, system, role)[0]
    with image.open("rb") as f:
        elf = ELFFile(f)
        # Thumb-2 STMDB r0!,{r4-r11} in the switcher. Zephyr stores these in the TCB.
        save = []
        for section in elf.iter_sections():
            if section["sh_flags"] & 4:
                b = section.data()
                for pos in range(0, len(b) - 3, 2):
                    if b[pos : pos + 4] == bytes.fromhex("20e9f00f"):
                        save.append(section["sh_addr"] + pos)
        assert len(save) == int(system != "zephyr"), (system, role, save)
    return dict(
        system=system,
        role=role,
        sha256=sha,
        original=role != "lifecycle" and sha == reference[system][role]["sha256"],
        stacks=regions,
        save=save[0] if save else 0xFFFFFFFF,
    )


class Trace:
    def __init__(self, root, meta):
        self.icount = (
            "shift=5,sleep=off" if meta["role"] == "gateway" else "shift=8,sleep=off"
        )
        meta["icount"] = self.icount
        self.snapshot = root / "end.ram"
        self.path = root / "changes.bin"
        self.save = meta["save"]

    def options(self):
        return [
            "-plugin",
            f"{DLL.as_posix()},out={self.path.as_posix()},save={self.save}",
        ]

    def prepare(self):
        pass

    def finish(self, proc):
        # Board.dump has already stopped the CPU. A clean quit flushes the instruction count.
        proc.stdin.write(b'{"execute":"quit"}\n')
        proc.stdin.flush()
        if proc.wait(timeout=10) != 0:
            raise RuntimeError("QEMU exited abnormally")


def run(system, role, root, rebuilt, variant=None, cycles=0):
    meta = describe(system, role, variant)
    if variant:
        meta.update(variant=variant, cycles=cycles)
    if not meta["original"] and not rebuilt:
        raise ValueError(("ELF changed", system, role))
    root.mkdir(parents=True, exist_ok=False)
    tr = Trace(root, meta)
    with device(variant or system, role, probe=tr) as sock:
        sock.settimeout(6 if cycles else 25)
        if role == "lifecycle":
            receive(sock, b"start parent resume exit\n" * 6 + b"PASS\n")
        elif role == "gateway":
            for i in range(1000):
                sock.sendall(request(i))
                receive(sock, response(i))
        elif role == "monitor":
            receive(sock, message(0, next(iter(meta["stacks"].values()))[0]))
            receive(sock, message(5))
            for v, k in [(65, 6), (25, 5), (65, 6)]:
                sock.sendall(message(3, v))
                receive(sock, message(k))
        elif cycles:
            import time

            receive(sock, message(1, meta["stacks"]["shared"][0]))
            for cycle in range(cycles):
                sock.sendall(message(5))
                time.sleep(0.06)
                sock.sendall(message(6))
                # Only for the separate endurance test. A pending PL011 IRQ
                # can wait for another message. Never retry a partial response.
                sock.settimeout(0.5)
                for attempt in range(4):
                    try:
                        first = sock.recv(1)
                    except TimeoutError:
                        if attempt == 3:
                            raise
                        sock.sendall(bytes(8))
                        meta.setdefault("padding", []).append(cycle + 1)
                        continue
                    if first != message(7)[:1]:
                        raise ValueError(first)
                    receive(sock, message(7)[1:])
                    break
                time.sleep(0.06)
        else:
            exercise(sock, role, next(iter(meta["stacks"].values()))[0])
    raw = tr.path.read_bytes()
    assert len(raw) > 40 and len(raw) % 32 == 8
    meta.update(instructions=int.from_bytes(raw[-8:], "little"), records=len(raw) // 32)
    (root / "meta.json").write_text(json.dumps(meta, indent=2))
    print(root, meta["instructions"], meta["records"], "PASS", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "runs")
    p.add_argument("--systems", nargs="+", choices=SYSTEMS, default=SYSTEMS)
    p.add_argument("--roles", nargs="+", choices=list(ROLES), default=list(ROLES))
    p.add_argument("--rebuilt", action="store_true")
    p.add_argument("--built", action="store_true")
    p.add_argument(
        "--series",
        action="store_true",
        help="Collect 3 successful boots per case, up to 12 attempts",
    )
    args = p.parse_args()
    if args.series:
        args.out.mkdir(parents=True, exist_ok=False)
        selected = {}
    if not args.built:
        build()
    for system in args.systems:
        for role in args.roles:
            name = f"{system}-{role}"
            if not args.series:
                run(system, role, args.out / name, args.rebuilt)
                continue
            selected[name] = []
            for i in range(1, 13):
                folder = f"boot-{i}"
                try:
                    run(system, role, args.out / folder / name, args.rebuilt)
                except TimeoutError:
                    print(name, folder, "timeout", flush=True)
                    continue
                selected[name].append(folder)
                (args.out / "selection.json").write_text(json.dumps(selected, indent=2))
                if len(selected[name]) == 3:
                    break
            else:
                raise TimeoutError(name)
