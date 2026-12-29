"""P5 offline measurement only. Run from the workspace root."""
import json
from pathlib import Path
import shutil
import struct
import subprocess as sp
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from target_table import table_bytes


results = {"rustc": sp.check_output(["rustc", "-V"], text=True).strip(),
           "bytes": ["scan", "multi", "assembled", "fifo", "sliced_fifo"],
           "negative": {}}
cases = {"missing_higher": "Tick", "missing_keep": "Tick", "missing_scan": "Tick",
         "unranked": "Priority", "too_small": "Fits"}
with tempfile.TemporaryDirectory(dir=Path.home(), prefix="tt-p5-") as work:
    root = Path(work)
    for name in ("client.rs", "scan.rs"):
        shutil.copy(Path("experiments/p5") / name, root)
    for target in ("host", "thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
        cc = ["rustc", "--edition=2021"]
        if target != "host":
            cc.extend(["--target", target])
        sp.run(cc + ["--crate-name", "tt_modules", "--crate-type=rlib",
                     Path("modules/src/lib.rs").resolve()], cwd=root, check=True)
        cc += ["--extern", "tt_modules=libtt_modules.rlib"]
        if target != "host":
            sp.run(cc + ["--crate-type=lib", "--emit=obj", "client.rs", "-o", "layout.o"],
                   cwd=root, check=True)
            results[target] = struct.unpack("<5I", table_bytes(root / "layout.o", b"P5_LAYOUT"))
            continue
        sp.run(cc + ["--test", "client.rs", "-o", "client.exe"], cwd=root, check=True)
        sp.run([root / "client.exe"], cwd=root, check=True, stdout=sp.PIPE)
        results["host_current"] = {"higher": 1, "keep": 0, "scan": 1}
        for key, bound in cases.items():
            p = sp.run(cc + ["--crate-type=lib", "--emit=metadata", "--cfg", key, "client.rs"],
                       cwd=root, text=True, stderr=sp.PIPE)
            code = "E0599" if key == "too_small" else "E0277"
            if not p.returncode or f"error[{code}]" not in p.stderr or bound not in p.stderr:
                raise RuntimeError(key + p.stderr)
            results["negative"][key] = code + " " + bound
print(json.dumps(results, indent=2))
