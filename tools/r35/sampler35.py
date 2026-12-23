"""Boot independent Sampler providers and replay the ordered byte protocol."""

import sys, struct, subprocess as sp, tempfile, json, shutil
from pathlib import Path
from run35 import ROOT
import edge24 as e
from matrix25 import FAULTS
from compare23 import measure


def drive(fault, sock=None):
    log = []

    def send(op, c, n, v, reply):
        frame = struct.pack(
            "<BBBHBBB", 165, op, c, n, v, op ^ c ^ (n & 255) ^ (n >> 8) ^ v, 90
        )
        if sock is not None:
            sock.sendall(frame)
            reply = e.receive(sock, reply)
        log.append([frame.hex(), reply.hex()])

    for i, v in [(1, 78), (2, 79)]:
        send(1, 0, 65535, 0, e.word(1, i))
        if i == 2:
            send(2, 0, 1, 78, e.word(6, 0))
        send(2, 0, i, v, e.word(5, 0))
        send(5, 0, 0, 0, e.word(254, i) if fault == "corrupt" else e.word(16, i, v))
        send(5, 0, 0, 0, e.word(7, 0))
    return log


def run(fault, arch, record):
    d = ROOT / "sampler" / arch / fault
    if record:
        d.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            app = Path(tmp).resolve() / "client"
            pool = app.parent / "provider"
            sdk = [sys.executable, "sdk/compose.py"]
            for role, folder in [("sampler", app), ("pool", pool)]:
                sp.run(sdk + ["new", role, folder], check=True)
            cfg = (
                Path("apps/sampler/system.toml")
                .read_text()
                .replace('"slots"', '"external"')
                + 'backend = "../provider"\n'
            )
            (app / "system.toml").write_text(cfg)
            provider = (
                Path("sdk/extensions/bitmap.rs")
                .read_text()
                .replace("let slot =", FAULTS.get(fault, "") + "let slot =")
            )
            if fault == "tail":
                provider = Path("tools/r35/tail.rs").read_text()
                # Regular SDK admits a new provider. R34 must still fail closed.
                deny = sdk + ["check", app, "--platform", arch, "--contracts", "auto"]
                (pool / "src/lib.rs").write_text(provider)
                status = sp.run(deny, capture_output=True, text=True)
                assert (
                    status.returncode
                    and "stale evidence bitmap" in status.stderr + status.stdout
                ), status
                (d / "admission.txt").write_text("R34 auto: stale evidence bitmap\n")
            (pool / "src/lib.rs").write_text(provider)
            work = Path("target/sampler35")
            image = work / "monitor.elf"
            sp.run(sdk + ["build", app, "--platform", arch, "-o", image], check=True)
            with (
                e.device(work.name, "monitor")
                if arch == "arm"
                else e.pc("sampler", image)
            ) as sock:
                sock.settimeout(30)
                e.receive(sock, e.message(0, e.stack(image, arch)))
                log = drive(fault, sock)
            for f in [image, app / "system.toml", pool / "src/lib.rs"] + (
                [image.with_suffix(".ram")] if arch == "arm" else []
            ):
                shutil.copyfile(f, d / f.name)
            (d / "uart.json").write_text(json.dumps(log) + "\n", newline="\n")
    assert json.loads((d / "uart.json").read_bytes()) == drive(fault)
    print(arch, fault, measure(d / "monitor.elf", arch), flush=True)


if __name__ == "__main__":
    assert __debug__
    for fault in ["bitmap", "refuse", "corrupt", "tail"]:
        for arch in e.ARCHES:
            run(fault, arch, "--record" in sys.argv)
