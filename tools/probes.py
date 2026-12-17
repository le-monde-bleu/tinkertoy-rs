from board import device, receive, message
from measure import layout
from pathlib import Path

console = Path("target/probes/print.txt")
with device("probes", "lifecycle", console.as_posix()) as sock:
    receive(sock, b"start parent resume exit\n" * 6 + b"PASS\n")
    print("SVC rollback, preempt, block, wake, retire and reuse x6 PASS")
lines = console.read_bytes().splitlines(keepends=True)
if len(lines) != 8 or lines[::2] != lines[1::2]:
    raise ValueError(lines)
print("AAPCS32 Print.c vs Rust", lines[::2])
for variant in ["eval", "stack-exp"]:
    for i, role in enumerate(["monitor", "actuator", "gateway"]):
        with device(variant, role) as sock:
            addresses = layout(Path("target", variant, role + ".elf"))[3]
            for start, _ in addresses:
                receive(sock, message(i, 0x20000000 + start))
            print(variant, role, "stack bases PASS", addresses)
