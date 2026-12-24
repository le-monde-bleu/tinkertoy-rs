"""Additional external Thermal and EdgeControl checks from the regression sandbox."""

from pathlib import Path
import sys, json, tempfile, subprocess as sp, csv

sys.path.insert(0, "tools/paper")
from downstream23 import stack, pc, device, message, receive
from edge24 import capture
from compare23 import measure, sha

out = Path("../../results/foundation/r44")
out.mkdir(exist_ok=True, parents=True)
rows = []
results = {}
with tempfile.TemporaryDirectory(dir="target") as tmp:
    for role in ("thermal", "edge"):
        app = Path(tmp).resolve() / role
        sp.run([sys.executable, "sdk/compose.py", "new", role, app], check=True)
        for arch in ("arm", "ia32"):
            folder = Path(tmp) / arch / role
            image = folder / "monitor.elf"
            if role == "thermal":
                folder = Path("target") / ("thermal44-" + arch)
                folder.mkdir(exist_ok=True)
                image = folder / "monitor.elf"
                sp.run(
                    [
                        sys.executable,
                        "sdk/compose.py",
                        "build",
                        app,
                        "--platform",
                        arch,
                        "-o",
                        image,
                    ],
                    check=True,
                )
                expected = json.loads(
                    Path(
                        "results/paper/r23/downstream", arch, role, "frames.json"
                    ).read_bytes()
                )[1:]
                with (
                    pc(role, image)
                    if arch == "ia32"
                    else device(folder.name, "monitor")
                ) as sock:
                    sock.settimeout(12)
                    receive(sock, message(15, stack(image, arch)))
                    log = []
                    for tx, rx in expected:
                        print(arch, len(log), flush=True)
                        sock.sendall(bytes.fromhex(tx))
                        log.append([tx, receive(sock, bytes.fromhex(rx)).hex()])
                assert log == expected and log
            else:
                capture(Path.cwd(), app, folder, arch, True, True)
                log = json.loads((folder / "uart.json").read_bytes())
                assert log
            rows.append([role, arch, len(log), *measure(image, arch), sha(image)])
            results[role + "-" + arch] = log
            print(rows[-1], flush=True)
with (out / "applications.csv").open("w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        "role arch exchanges initialized static_or_loaded msp task sha256".split()
    )
    w.writerows(rows)
(out / "applications.json").write_text(
    json.dumps(results, indent=2) + "\n", newline="\n"
)
