"""Snapshot a completed comparison and parity run into a NEW results directory."""

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from measure import report

if len(sys.argv) != 2 or not re.fullmatch(r"[a-zA-Z0-9_-]+", sys.argv[1]):
    raise SystemExit("usage: python tools/archive.py RUN_NAME")
out = Path("results") / sys.argv[1]
base = Path("target/results")
logs = {}
for name, marker in [
    ("compare", "PASS - target/results"),
    ("parity", "extended checks PASS"),
]:
    text = Path("target", name + ".log").read_text(encoding="utf8", errors="replace")
    if not text.strip().endswith(marker):
        raise ValueError(name + " run not complete")
    logs[name] = re.sub(r"(?m)^.*?python.exe tools/", "python tools/", text)
summary = json.loads((base / "summary.json").read_text())
for version, group in summary.items():
    for role, metrics in group.items():
        if (
            role != "time_ms"
            and report(Path("target", version, role + ".elf")) != metrics
        ):
            raise ValueError((version, role, "image changed since measurement"))
out.mkdir()
for name in (
    "summary.json",
    "rtt.csv",
    "eval_flash_ram.json",
    "lines.csv",
    "table-vi.csv",
    "buddy.csv",
    "stack-exp.json",
):
    shutil.copyfile(base / name, out / name)
for version, roles in {
    "demo": ["monitor","actuator","gateway"],
    "cpp": ["monitor", "actuator", "gateway"],
    "rust": ["monitor", "actuator", "gateway"],
    "fmt": ["gateway"],
    "stack-exp": ["monitor", "actuator", "gateway"],
    "eval": ["monitor", "actuator", "gateway"],
    "probes": ["lifecycle"],
    "ia32": ["kernel"],
}.items():
    for role in roles:
        for ext in ["elf"] if version == "ia32" else ["elf", "regs", "ram"]:
            shutil.copyfile(
                Path("target", version, role + "." + ext),
                out / (version + "-" + role + "." + ext),
            )
shutil.copyfile(Path("target/ref/Kernel-Gateway/LICENSE"), out / "UPSTREAM-LICENSE.txt")
notice = Path("target/ref/TinkerLibrary/TinkerLibrary/Print.c").read_text(encoding="utf8").splitlines()
(out/"PRINT-LICENSE.txt").write_text("\n".join(notice[:23])+"\n",encoding="utf8")
shutil.copyfile(Path("target/probes/print.txt"),out/"print.bin")
for name, log in logs.items():
    lines = [
        s
        for s in log.splitlines()
        if not any(
            w in s
            for w in ("Users", "Compiling ", "Finished ", "Blocking ", "sandbox.")
        )
    ]
    (out / (name + ".log")).write_text("\n".join(lines) + "\n", encoding="utf8")
hashes = {
    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
    for p in sorted(out.iterdir())
    if p.suffix in (".elf", ".ram", ".bin")
}
(out / "hashes.json").write_text(json.dumps(hashes, indent=2))
print("archived", out)
