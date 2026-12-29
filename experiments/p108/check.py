"""Compare P10.7 UART traffic and independently verify each stack announcement."""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, "../tinkertoy-rs-open/.emu")
from elftools.elf.elffile import ELFFile

here = Path(__file__).parent
baseline = json.loads((here.parent / "p107/results/p107/uart.json").read_bytes())
if len(sys.argv) == 2:
    here = Path(sys.argv[1])
    baseline = json.loads((here.parent / "p108/uart.json").read_bytes())["results"]
previous = {(x["target"], x["role"]): x for x in baseline if "role" in x}
expected = {
    (t, r)
    for t in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu")
    for r in ("monitor", "actuator", "gateway")
}
for row in json.loads((here / "uart.json").read_bytes())["results"]:
    target, role = row["target"], row["role"]
    expected.remove((target, role))
    old = previous[target, role]
    assert all(row[k] == old[k] for k in ("tx", "fragments", "normalized"))
    binary = Path("target") / target / "release" / role
    assert hashlib.sha256(binary.read_bytes()).hexdigest() == row["sha256"]
    data = bytearray.fromhex(row["rx"])
    if role != "gateway":
        with binary.open("rb") as f:
            table = ELFFile(f).get_section_by_name(".symtab")
            (stack,) = (
                s["st_value"]
                for s in table.iter_symbols()
                if "machine6STACKS" in s.name or s.name == "tt_stacks"
            )
        assert int.from_bytes(data[4:8], "little") == stack + (
            16 if target.startswith("thumb") else 0
        )
        data[4:8] = bytes.fromhex(old["rx"])[4:8]
    assert data.hex() == old["rx"]
    print(target, role, "OK")
assert not expected
