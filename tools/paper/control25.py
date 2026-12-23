"""R24 fault control. Only replace the provider import in a disposable snapshot."""

import io, json, shutil, subprocess as sp, sys, tempfile, time, zipfile
from pathlib import Path
from matrix25 import OUT, e

PIN = "0e76bee80ff2e419a80061b197f55780bde128d4"
CHECK = "--check" in sys.argv
FILES = [
    "Cargo.toml",
    "Cargo.lock",
    "board.ld",
    "src",
    "sdk",
    "components/control",
    "apps/edge",
    "platforms",
]
IMPORT = "use tinkertoy_rs::{interfaces::Pool, modules::Slots};"
BIND = """use tinkertoy_rs::interfaces::Pool;
#[path="fault.rs"]
mod injected;
use injected::Storage as Slots;"""


def run(fw, arch, kind, folder):
    work = Path("target/control25")
    image = work / "monitor.elf"
    sp.run(
        [
            sys.executable,
            fw / "sdk/compose.py",
            "build",
            fw / "apps/edge",
            "--platform",
            arch,
            "-o",
            image,
        ],
        check=True,
    )
    console = work / (kind + ".txt")
    log = []
    with (
        e.device(work.name, "monitor", console)
        if arch == "arm"
        else e.pc("edge", image)
    ) as sock:
        e.receive(sock, e.message(0, e.stack(image, arch)))
        for op, v in [(1, 0), (2, 78), (3, 0), (4, 0), (5, 0), (7, 0), (8, 0)]:
            tx = e.word(op, 1, v)
            sock.sendall(tx)
            if op == 7 and kind == "refuse":
                if arch == "ia32":
                    actual = e.receive(sock, b"PANIC")
                else:
                    for _ in range(100):
                        if console.exists() and b"PANIC" in console.read_bytes():
                            break
                        time.sleep(0.02)
                    actual = console.read_bytes()
                assert actual == b"PANIC"
                log.append([tx.hex(), actual.hex()])
                break
            expected = {7: e.word(41, 1, 78) + e.word(42, 1), 8: e.word(46, 1)}.get(
                op, e.word(128 | op, 1, op)
            )
            log.append([tx.hex(), e.receive(sock, expected).hex()])
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(image, folder / image.name)
    (folder / "uart.json").write_text(json.dumps(log) + "\n")


def main():
    with tempfile.TemporaryDirectory(dir="target") as d:
        fw = Path(d).resolve()
        if not CHECK:
            with zipfile.ZipFile(
                io.BytesIO(
                    sp.check_output(["git", "archive", "--format=zip", PIN, *FILES])
                )
            ) as z:
                z.extractall(fw)
            edge = fw / "platforms/shared/edge.rs"
            code = edge.read_text()
            assert code.count(IMPORT) == 1
            edge.write_text(code.replace(IMPORT, BIND))
        for kind in ("refuse", "corrupt"):
            for arch in e.ARCHES:
                case = OUT / arch / ("preempt-Ring-" + kind)
                folder = OUT / "r24" / arch / kind
                if not CHECK:
                    provider = (case / "provider.rs").read_text()
                    (fw / "platforms/shared/fault.rs").write_text(
                        provider.replace(
                            "tt_interfaces::Pool", "tinkertoy_rs::interfaces::Pool"
                        )
                    )
                    run(fw, arch, kind, folder)
                old, new = [
                    json.loads((f / "uart.json").read_bytes()) for f in (folder, case)
                ]
                i = 5 if kind == "refuse" else 6
                assert old[:i] == new[:i] and old[i][0] == new[i][0]
                assert old[i][1] == (b"PANIC" if i == 5 else e.word(46, 1)).hex()
                assert new[i][1] == e.word(255, 1, i + 2).hex()
                print(arch, kind, "first divergence", i + 1, "PASS")


if __name__ == "__main__":
    assert __debug__
    main()
