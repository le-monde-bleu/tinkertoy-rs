"""Check the recorded byte streams, provenance and paired ELF markers."""
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

def load(name):
    return json.loads(Path(name).read_text(encoding="utf8"))

def digest(data):
    return hashlib.sha256(data).hexdigest()

if not __debug__:
    raise RuntimeError("do not disable assertions")
target = Path(json.loads(subprocess.check_output(
    ["cargo", "metadata", "--frozen", "--no-deps", "--format-version=1"]))["target_directory"])
roles = ["monitor", "actuator", "gateway"]
arm, pc = "thumbv7m-none-eabi", "i686-unknown-linux-gnu"
records = load(sys.argv[1] if len(sys.argv)>1 else "experiments/p9/results.json")["results"]
assert len(records) == 15
report = {"traces": {}, "elf_markers": {}}
for role in roles:
    rows = [r for r in records if r["role"] == role]
    variants = {(arm, "cpp-uart-" + ("idle-" if role == "actuator" else "") + role + ".elf")}
    variants.update((t, v) for t in (arm, pc) for v in ("n30", "p9"))
    assert {(r["target"],r["variant"]) for r in rows} == variants
    for r in rows:
        assert r["tx"] == rows[0]["tx"] and r["fragments"] == rows[0]["fragments"]
        raw = bytearray.fromhex(r["rx"])
        if role != "gateway":
            raw[4:8] = bytes(4)
        assert raw.hex() == r["normalized"] == rows[0]["normalized"]
        v = r["variant"]
        if v == "p9":
            path = target / r["target"] / "release" / role
        elif v == "n30":
            path = target / ("p9-" + role) / r["target"] / "release/node"
        else:
            path = Path("results/2026-12-18-acceptance/accept-apps") / v
        image = path.read_bytes()
        assert digest(image) == r["sha256"], path
        if v == "p9":
            markers = {s: s.encode() in image for s in
                       ["9execution27Events", "9scheduler38Multi", "6worker17h", "HTTP/1.1"]}
            assert markers["9execution27Events"] == (role != "gateway")
            assert all(markers[k] == (role == "gateway") for k in list(markers)[1:])
            report["elf_markers"][r["target"] + "/" + role] = markers
    report["traces"][role] = dict(images=len(rows), input_frames=len(r["tx"]),
                                  output_bytes=len(raw), normalized_sha256=digest(raw))

# Keep the historical fix dimensions separate from this run.
stack = load("results/2026-12-18-stack/summary.json")
report["historical_idle"] = {
    k: {field: stack[k][0][field] for field in ("original", "sha256", "cycles", "user")}
    for k in ("cpp-actuator-4", "cpp-fixed-actuator-16")}
assert digest(Path("results/2026-12-18/cpp-actuator.elf").read_bytes()) == stack["cpp-actuator-4"][0]["sha256"]
uart = load("results/2026-12-18-uart/summary.json")
report["historical_uart"] = {key: dict(Counter(row["result"] for row in uart
    if row["name"].rsplit("-",1)[0] == key)) for key in ["cpp-split","cpp-uart-split"]}
source = Path("experiments/tools/cpp.py").read_text(encoding="utf8")
report["patch_sha256_lf"] = {n.name: digest(ast.get_source_segment(source,n).encode())
    for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name.startswith("patch_")}
report["patch_sha256_lf"]["uart_rx.hpp"] = digest(Path("experiments/tools/uart_rx.hpp").read_text(encoding="utf8").encode())
print(json.dumps(report,indent=2))
