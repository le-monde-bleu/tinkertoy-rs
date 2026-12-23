"""Extend the R24 oracle with paired queue/pool changes and fault injections."""

import csv, io, json, shutil, subprocess as sp, sys, tempfile
from pathlib import Path
import edge24 as e
from compare23 import measure, sha

ROOT = Path("results/paper/r25")
OUT = ROOT / "switch"
CHECK = "--check" in sys.argv
FAULTS = {
    "refuse": """if self.used==0 {self.used=128;return None;}""",
    "corrupt": "let value=value ^ 1;",
}


def inject(sock, kind, log):
    i = 0

    def step(op, v=0, reject=False, expected=None):
        nonlocal i
        tx = e.word(op, 1, v)
        rx = expected or e.word(255 if reject else 128 | op, 1, op)
        if sock:
            sock.sendall(tx)
            log.append([tx.hex(), e.receive(sock, rx).hex()])
        assert log[i] == [tx.hex(), rx.hex()]
        i += 1

    for op, v in [(1, 0), (2, 78), (3, 0), (4, 0), (5, 0)]:
        step(op, v)
    if kind == "refuse":
        step(7, reject=True)
    step(7, expected=e.word(41, 1, 78) + e.word(42, 1, 0))
    if kind == "refuse":
        step(8, expected=e.word(46, 1, 0))
    else:
        step(8, reject=True)
    step(8, reject=True)
    assert i == len(log)


def matrix():
    text = io.StringIO()
    w = csv.writer(text, lineterminator="\n")
    w.writerow(
        "arch scheduler queue pool frames file static msp task delta_file delta_static delta_msp delta_task sha256".split()
    )
    with tempfile.TemporaryDirectory(dir="target") as d:
        base = Path(d).resolve()
        fw = base / "fw"
        app = base / "client"
        backend = base / "provider"
        sdk = [sys.executable, fw / "sdk/compose.py"]
        template = Path("apps/edge/system.toml").read_text()
        bitmap = Path("sdk/extensions/bitmap.rs").read_text()
        if not CHECK:
            for p in ("src", "sdk", "apps/edge", "components/control", "platforms"):
                shutil.copytree(
                    p, fw / p, ignore=shutil.ignore_patterns("target", "__pycache__")
                )
            for p in ("Cargo.toml", "Cargo.lock", "board.ld"):
                shutil.copyfile(p, fw / p)
            for role, path in [("edge", app), ("pool", backend)]:
                sp.run(sdk + ["new", role, path], check=True)
            shutil.rmtree(fw / "apps")
            for field, x, y in [
                ("protocol", "Tagged", "Draining"),
                ("queue", "Ring", "Lifo"),
                ("pool", "slots", "external"),
                ("scheduler", "preempt", "other"),
            ]:
                (app / "system.toml").write_text(template.replace(x, y))
                bad = sp.run(sdk + ["check", app], capture_output=True)
                assert bad.returncode and field.encode() in bad.stderr, bad.stderr
        for mode in ("cooperative", "preempt"):
            for q in ("Ring", "Shift"):
                for pool in ("slots", "bitmap", "refuse", "corrupt"):
                    if pool in FAULTS and (q != "Ring" or mode != "preempt"):
                        continue
                    cfg = template.replace("preempt", mode).replace("Ring", q)
                    provider = bitmap.replace(
                        "let slot =", FAULTS.get(pool, "") + "let slot ="
                    )
                    if pool != "slots":
                        cfg = (
                            cfg.replace('"slots"', '"external"')
                            + 'backend = "../provider"\n'
                        )
                    for arch in e.ARCHES:
                        folder = OUT / arch / f"{mode}-{q}-{pool}"
                        elf = folder / "monitor.elf"
                        if not CHECK and not (
                            "--resume" in sys.argv
                            and elf.exists()
                            and (folder / "uart.json").exists()
                        ):
                            (app / "system.toml").write_text(cfg)
                            (backend / "src/lib.rs").write_text(provider)
                            if pool not in FAULTS:
                                e.capture(
                                    fw, app, folder, arch, True, mode == "preempt"
                                )
                            else:
                                folder.mkdir(parents=True, exist_ok=True)
                                work = Path("target/edge25-fault")
                                image = work / "monitor.elf"
                                sp.run(
                                    sdk
                                    + ["build", app, "--platform", arch, "-o", image],
                                    check=True,
                                )
                                log = []
                                with (
                                    e.device(work.name, "monitor")
                                    if arch == "arm"
                                    else e.pc("edge", image)
                                ) as sock:
                                    e.receive(sock, e.message(0, e.stack(image, arch)))
                                    inject(sock, pool, log)
                                for p in [image, app / "system.toml"] + (
                                    [image.with_suffix(".ram")] if arch == "arm" else []
                                ):
                                    shutil.copyfile(p, folder / p.name)
                                (folder / "uart.json").write_text(
                                    json.dumps(log) + "\n"
                                )
                            if pool != "slots":
                                (folder / "provider.rs").write_text(provider)
                        assert (folder / "system.toml").read_text() == cfg
                        if pool != "slots":
                            assert (folder / "provider.rs").read_text() == provider
                        log = json.loads((folder / "uart.json").read_bytes())
                        if pool in FAULTS:
                            inject(None, pool, log)
                        else:
                            e.drive(
                                None,
                                e.stack(elf, arch),
                                1024 if arch == "arm" else 4096,
                                True,
                                mode == "preempt",
                                log,
                            )
                        old = measure(
                            OUT / arch / f"{mode}-Ring-slots" / "monitor.elf", arch
                        )
                        new = measure(elf, arch)
                        w.writerow(
                            [
                                arch,
                                mode,
                                q,
                                pool,
                                len(log),
                                *new,
                                *[y - x if x != "" else "" for x, y in zip(old, new)],
                                sha(elf),
                            ]
                        )
                        print("PASS", folder, flush=True)
    if not CHECK:
        (OUT / "matrix.csv").write_text(text.getvalue(), newline="\n")
    assert (OUT / "matrix.csv").read_text() == text.getvalue()


if __name__ == "__main__":
    assert __debug__
    matrix()
