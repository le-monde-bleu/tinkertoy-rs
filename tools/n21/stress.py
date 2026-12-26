"""Unpaced UART regression. Use the original wire oracle for every trial."""

from pathlib import Path as P
import sys, json, shutil, hashlib

sys.path[:0] = ["tools/n10", "tools/n5", "tools/n4"]
import external, run5

assert __debug__
board = run5.board
cfg = next(c for k, c, _ in run5.candidates("arm") if k == "edge-12")
out = P("results/open-assembly/n21")
record = {}
for role, n in [("edge", 96), ("thermal", 32)]:
    w = P("target/stress21-" + role)
    w.mkdir(exist_ok=True)
    f = w / "monitor.elf"
    shutil.copyfile("target/defaults21-arm/default-" + role + ".elf", f)
    sp = board.stack(f, "arm")
    for trial in range(n):
        with board.device(w.name, "monitor") as s:
            s.settimeout(12)
            board.receive(s, board.message(0 if role == "edge" else 15, sp))
            if role == "edge":
                run5.check(s, "edge", cfg, "arm", sp)
            else:
                for tx, rx in json.loads(
                    P(
                        "results/paper/r23/downstream/arm/thermal/frames.json"
                    ).read_bytes()
                )[1:]:
                    s.sendall(bytes.fromhex(tx))
                    board.receive(s, bytes.fromhex(rx))
    record[role] = dict(sha256=hashlib.sha256(f.read_bytes()).hexdigest(), runs=n)
    print(role, n, flush=True)
(out / "stress.json").write_text(json.dumps(record, indent=2) + "\n", newline="\n")
