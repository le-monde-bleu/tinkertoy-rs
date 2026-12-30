"""Paint inactive stacks in QEMU, without recompiling the fourth-round ELFs."""

import hashlib, json, socket, subprocess as sp, sys, time
from pathlib import Path
from board import device, message, receive, request, response
from measure import BASE, ELFFile

ROLES = {
    "monitor": ["input", "reader", "dry", "wet"],
    "actuator": ["input", "open", "empty", "close"],
    "gateway": ["input", "translator1", "translator2", "translator3"],
}
PATTERNS = [0xA5, 0x5A, 0xC3]
ROOT = Path("target/rtos-water")
REFERENCE = Path("results/2026-12-18-ports/summary.json")


def symbols(image, system, role):
    with image.open("rb") as stream:
        elf = ELFFile(stream)
        table = elf.get_section_by_name(".symtab")

        def sym(name):
            (item,) = table.get_symbol_by_name(name)
            return item["st_value"], item["st_size"]

        def code(name):
            return sym(name)[0] & ~1

        start, size = sym("stacks")
        assert size == 4096
        regions = {name: (start + 1024 * i, 1024) for i, name in enumerate(ROLES[role])}
        if system == "freertos":
            # free.ld reserves the upper 1 KiB, outside .bss, for MSP.
            msp = int.from_bytes(
                elf.get_section_by_name(".vectors").data()[:4], "little"
            )
            assert msp == BASE + 8192 and sym("__ebss")[0] <= msp - 1024
            regions.update(idle=sym("idle"), irq=(msp - 1024, 1024))
            init = code("xEventGroupCreateStatic")
            idle = code("prvIdleTask")
        else:
            regions.update(
                idle=sym("z_idle_stacks"),
                main=sym("z_main_stack"),
                irq=sym("z_interrupt_stacks"),
            )
            init = None
            idle = code("idle")
        return regions, init, code("run_task"), idle


class Probe:
    def __init__(self, system, role, pattern, trial):
        self.image = Path("target", system, role + ".elf")
        self.root = ROOT / f"{system}-{role}-{pattern:02x}-{trial}"
        self.root.mkdir(exist_ok=True, parents=True)
        if (self.root / "manifest.json").exists():
            raise FileExistsError(
                f"{self.root} is a finished run, select a new --out directory"
            )
        self.snapshot = self.root / "final.ram"
        self.size = 8192 if system == "freertos" else 65536
        self.regions, self.init, self.entry, self.idle = symbols(
            self.image, system, role
        )
        self.pattern = pattern
        self.digest = hashlib.sha256(self.image.read_bytes()).hexdigest()
        ref = json.loads(REFERENCE.read_text())[system][role]["sha256"]
        if self.digest != ref and "--rebuilt" not in sys.argv:
            raise ValueError(
                f"{self.image}: different build, use --rebuilt to label it separately"
            )
        self.original = self.digest == ref

    def options(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        return ["-S", "-gdb", f"tcp:127.0.0.1:{self.port}"]

    def prepare(self):
        # Break only before task creation or in thread mode. Never paint a live stack.
        cmds = [
            "set pagination off",
            "set confirm off",
            f"target remote 127.0.0.1:{self.port}",
        ]

        def paint(name):
            addr, n = self.regions[name]
            data = self.root / f"pattern-{n}.bin"
            data.write_bytes(bytes([self.pattern]) * n)
            cmds.append(f"restore {data.as_posix()} binary {addr:#x}")

        def stop(pc):
            cmds.extend(
                [f"tbreak *{pc:#x}", "continue", f"if $pc != {pc:#x}", "quit 2", "end"]
            )

        def snapshot(stage):
            file = self.root / (stage + ".ram")
            cmds.append(
                f"dump binary memory {file.as_posix()} {BASE:#x} {BASE+self.size:#x}"
            )

        paint("irq")
        if self.init is not None:
            stop(self.init)
        for name in self.regions:
            if name != "irq":
                paint(name)
        snapshot("seed")
        stop(self.entry)
        # MSP is inactive now. PSP belongs to an application task.
        start = self.regions["input"][0]
        cmds.extend(
            [
                f"if ($sp < {start:#x}) || ($sp > {start+4096:#x}) || (($xpsr & 511) != 0)",
                "quit 3",
                "end",
            ]
        )
        snapshot("boot")
        paint("irq")
        snapshot("reset")
        stop(self.idle)
        snapshot("ready")
        cmds.extend(["detach", "quit"])
        script = self.root / "probe.gdb"
        script.write_text("\n".join(cmds) + "\n")
        gdb = next(Path("target").glob("xpack-arm-*/bin/arm-none-eabi-gdb.exe"))
        with (self.root / "debug.log").open("w") as log:
            sp.run(
                [gdb, "-nx", "-batch", "-x", script],
                stdout=log,
                stderr=sp.STDOUT,
                check=True,
                timeout=40,
            )


def exercise(sock, role, start):
    if role == "gateway":
        sock.sendall(bytes(32))
        for i in range(3):
            for j in range(0, 32, 8):
                sock.sendall(request(i)[j : j + 8])
                time.sleep(0.01)
            receive(sock, response(i))
        sock.sendall(b"".join(request(i) for i in range(3, 6)))
        receive(sock, b"".join(response(i) for i in range(3, 6)))
        for i in range(1000):
            sock.sendall(request(i))
            receive(sock, response(i))
        return
    receive(sock, message(int(role == "actuator"), start))
    if role == "monitor":
        receive(sock, message(5))
        for level, event in [(50, None), (51, 6), (30, None), (29, 5), (65, 6)]:
            sock.sendall(message(3, level))
            if event:
                receive(sock, message(event))
            else:
                sock.settimeout(0.35)
                try:
                    raise ValueError(("unexpected threshold response", sock.recv(8)))
                except TimeoutError:
                    pass
                finally:
                    sock.settimeout(14)
    else:
        for kind, value, event in [
            (5, 0, None),
            (6, 0, 7),
            (4, 0, None),
            (5, 0, 8),
            (4, 1, None),
            (5, 0, None),
            (6, 0, 7),
        ]:
            sock.sendall(message(kind, value))
            if event:
                receive(sock, message(event))
            else:
                time.sleep(0.05)


def measure(system, role, pattern, trial):
    p = Probe(system, role, pattern, trial)
    with device(system, role, probe=p) as sock:
        exercise(sock, role, p.regions["input"][0])
    info = dict(
        trial=trial,
        system=system,
        role=role,
        marker=pattern,
        regions=p.regions,
        sha256=p.digest,
        original=p.original,
    )
    (p.root / "manifest.json").write_text(json.dumps(info, indent=2))
    print(p.root, "workload PASS", flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT)
    parser.add_argument("--rebuilt", action="store_true")
    parser.add_argument("--trial", type=int, choices=[1, 2])
    args = parser.parse_args()
    ROOT = args.out
    for trial in [args.trial] if args.trial else [1, 2]:
        for pattern in PATTERNS:
            for system in ("freertos", "zephyr"):
                for role in ROLES:
                    measure(system, role, pattern, trial)
