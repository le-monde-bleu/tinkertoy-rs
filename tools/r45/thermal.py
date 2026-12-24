"""Invoke from the inner regression checkout after the R44 application build."""

import json, hashlib, time, sys
from pathlib import Path

sys.path.insert(0, "tools/paper")
from downstream23 import device, receive, message, stack

folder = Path("target/thermal44-arm")
elf = folder / "monitor.elf"
expected = json.loads(
    Path("results/paper/r23/downstream/arm/thermal/frames.json").read_bytes()
)[1:]
assert len(expected) == 5
mode = sys.argv[1]
assert mode in ["paced", "burst", "idle"]


class Trace:
    snapshot = elf

    def options(self):
        return [
            "-trace",
            "enable=pl011_fifo_rx_*,file=target/thermal45.trace",
            "-trace",
            "enable=pl011_read_fifo",
        ]

    def prepare(self):
        pass

    def finish(self, proc):
        pass


probe = Trace() if "--trace" in sys.argv else None
out = Path("../" + mode + ".json")
import socket, subprocess, re
from contextlib import contextmanager
from measure import connect_qmp, ELFFile


@contextmanager
def board():
    if mode != "idle":
        with device(folder.name, "monitor", probe=probe) as sock:
            yield sock, lambda: None
        return
    with elf.open("rb") as f:
        (idle,) = [
            x
            for x in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
            if "5board4idle" in x.name and x["st_info"]["type"] == "STT_FUNC"
        ]
        lo = idle["st_value"] & ~1
        hi = lo + idle["st_size"]
    qemu = next(Path("target").glob("xpack-qemu-*/bin/qemu-system-arm.exe"))
    with socket.socket() as srv:
        srv.bind(("127.0.0.1", 0))
        srv.settimeout(8)
        srv.listen(1)
        args = [
            qemu,
            "-M",
            "lm3s811evb",
            "-cpu",
            "cortex-m3",
            "-display",
            "none",
            "-monitor",
            "none",
            "-serial",
            "null",
            "-serial",
            f"tcp:127.0.0.1:{srv.getsockname()[1]}",
            "-kernel",
            elf,
            "-qmp",
            "stdio",
            "-icount",
            "shift=3,sleep=off",
        ]
        with subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as proc:
            try:
                with srv.accept()[0] as sock:
                    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    cmd = connect_qmp(proc)

                    def barrier():
                        deadline = time.monotonic() + 4
                        while time.monotonic() < deadline:
                            regs = cmd(
                                "human-monitor-command",
                                **{"command-line": "info registers"},
                            )
                            m = re.search("R15=([0-9a-fA-F]+)", regs)
                            if m and lo <= int(m[1], 16) < hi:
                                return
                        raise TimeoutError("no idle")

                    yield sock, barrier
            finally:
                proc.terminate()
                proc.wait(timeout=5)


rows = []
for i in range(20):
    row = []
    with board() as (sock, barrier):
        sock.settimeout(4)
        receive(sock, message(15, stack(elf, "arm")))
        for tx, rx in expected:
            data = bytes.fromhex(tx)
            assert len(data) == 32
            barrier()
            if mode != "paced":
                sock.sendall(data)
            else:
                for j in range(0, len(data), 8):
                    if j:
                        time.sleep(0.01)
                    sock.sendall(data[j : j + 8])
            try:
                row.append([tx, receive(sock, bytes.fromhex(rx)).hex()])
            except TimeoutError:
                print("timeout", i, len(row), tx, flush=True)
                raise
    assert row == expected
    rows.append(len(row))
    print(i, len(row), flush=True)
out.write_text(
    json.dumps(
        dict(
            mode=mode,
            sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
            counts=rows,
            frames=expected,
        ),
        indent=2,
    )
    + "\n",
    newline="\n",
)
