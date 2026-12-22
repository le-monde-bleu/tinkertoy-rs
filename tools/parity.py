"""Run the additional checks after the standard comparison. No writes to archived runs."""

from pathlib import Path
import subprocess as sp
import sys, json, hashlib
from measure import layout


def script(name, *args):
    sp.run([sys.executable, "tools/" + name + ".py", *args], check=True, timeout=300)


corrected = "--corrected" in sys.argv
if "--built" not in sys.argv:
    script("cpp", "--demo", *(["--uart", "--resume-idle"] if corrected else []))
    script("build", "--probes")
    script("build", "--stack-exp")

script("board", "demo-corrected" if corrected else "demo", "10")
script("probes")
script("console", "--test")
script("ia32")
out = Path("target/results")
out.mkdir(exist_ok=True)
sizes = {}
for version in ("eval", "stack-exp"):
    sizes[version] = {}
    for role in ("monitor", "actuator", "gateway"):
        elf = Path("target", version, role + ".elf")
        flash, ram, kernel, users = layout(elf)
        sizes[version][role] = dict(
            flash=flash,
            static_ram=ram,
            stack_offsets=[a for a, b in users],
            sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
        )
(out / "stack-exp.json").write_text(json.dumps(sizes, indent=2))
print("extended checks PASS")
