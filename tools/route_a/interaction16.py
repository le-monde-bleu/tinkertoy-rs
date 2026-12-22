"""R16 downstream ARM matrix and deterministic UART peer. Run from repository root."""

import csv, itertools, json, struct, subprocess as sp, sys, os, tempfile
from pathlib import Path
import stage as archive_stage
from transfers import compile_lib
from run import FLAGS

sys.path.insert(0, "tools")
from board import device, receive, message
from measure import report, layout, BASE

OUT = archive_stage.OUT / "uart"
CASES = list(
    itertools.product(
        ["Shift", "Ring"], ["Tagged", "OneShot", "Draining"], [False, True], [1, 2]
    )
)


def recipe(case):
    q, p, m, b = case
    return f"""type Link = tinkertoy_rs::interaction::Endpoint<
    tinkertoy_rs::transfer::{p},
    tinkertoy_rs::request::{q}<tinkertoy_rs::interaction::Message>,
    {str(m).lower()}, {b}>;
"""


def exercise(sock, mode, shared, buffers):
    tagged = mode == "Tagged"
    drain = mode == "Draining"
    log = []

    def cmd(op, client=0, n=0, v=0, expect=5, serial=0, data=0, bad=False):
        packet = struct.pack(
            "<BBBHBBB",
            165,
            op,
            client,
            n,
            v,
            op ^ client ^ (n & 255) ^ (n >> 8) ^ v ^ bad,
            90,
        )
        match = struct.pack("<BHB", expect, serial, data)
        if bad:
            sock.sendall(packet[:3])
            sock.sendall(packet[3:])
        else:
            sock.sendall(packet)
        try:
            reply = receive(sock, match)
        except Exception:
            print("command", packet.hex(), "after", log[-3:], flush=True)
            raise
        log.append([packet.hex(), reply.hex()])

    def start(client, i, ticks=65535):
        cmd(1, client, ticks, expect=1, serial=i)

    def busy(client=0):
        cmd(1, client, 65535, expect=2)

    def read(code, i=0, v=0):
        cmd(5, expect=code, serial=i, data=v)

    def finish(i, x):
        cmd(2, n=i if tagged else 0, v=x)
        if drain:
            cmd(2, v=x, expect=6)
            busy()
            cmd(4, n=i)

    def retire(i):
        if tagged:
            return
        busy()
        cmd(4, n=i + 1, expect=6)
        cmd(2, v=99, expect=6)
        if drain:
            busy()
            cmd(4, n=i)

    cmd(1, n=100, expect=8, bad=True)
    cmd(1, 2, 100, expect=3)
    cmd(1, expect=3)
    start(0, 1)
    busy()
    cmd(3, 1, 1, expect=6)
    cmd(3, 0, 1)
    read(18, 1)
    retire(1)
    owner = int(shared)
    start(owner, 2)
    if tagged:
        cmd(2, n=1, v=99, expect=6)
    finish(2, 42)
    cmd(3, owner, 2, expect=6)
    read(16 + owner, 2, 42)
    read(7)
    # The real SysTick handler is the only source of timeout.
    start(0, 3, 8)
    cmd(5, v=16, expect=20, serial=3)
    cmd(5, v=3, expect=7)
    retire(3)
    start(0, 4)
    if tagged:
        cmd(2, n=3, v=9, expect=6)
    finish(4, 44)
    read(16, 4, 44)
    # Two published messages plus B retained completions.
    for i in range(5, 7 + buffers):
        start(0, i)
        finish(i, i)
    busy()
    for i in range(5, 7 + buffers):
        read(16, i, i)
    read(7)
    i = 7 + buffers
    start(0, i)
    if shared and buffers == 2:
        start(1, i + 1)
        finish(i + 1, 55)
        finish(i, 66)
        read(17, i + 1, 55)
    else:
        if shared:
            busy(1)
        finish(i, 66)
    read(16, i, 66)
    read(7)
    return log


def run(case, base):
    q, p, m, b = case
    name = f"{q}-{p}-{int(m)}-{b}"
    folder = OUT / name
    folder.mkdir(exist_ok=True, parents=True)
    config = folder / "assembly.rs"
    config.write_text(recipe(case), newline="\n")
    image = folder / "monitor.elf"
    cmd = base + [
        "--cfg",
        "route_interaction",
        "tools/route_a/interaction/client.rs",
        "-Clto",
        "-Clink-arg=-Tboard.ld",
        "-o",
        image,
    ]
    r = sp.run(
        cmd, capture_output=True, env=dict(os.environ, ASSEMBLY=str(config.resolve()))
    )
    if m and b == 2 and p != "Tagged":
        assert (
            r.returncode
            and b"E0080" in r.stderr
            and b"overlapping clients require wire tags" in r.stderr
        ), r.stderr
        return [*case, "reject", "E0080: two untagged waits", 0, "", "", "", "", ""]
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors="replace"))
    # board.device expects images under target, keep QMP output there.
    import shutil

    work = Path("target") / ("r16-" + name)
    work.mkdir(exist_ok=True)
    temp = work / image.name
    shutil.copyfile(image, temp)
    with device(work.name, "monitor") as sock:
        header = receive(sock, message(0, BASE + layout(image)[3][0][0]))
        log = exercise(sock, p, m, b)
    shutil.copyfile(temp.with_suffix(".ram"), image.with_suffix(".ram"))
    stats = report(image)
    assert 0 < stats["kernel"] < 2048 and 0 < stats["users"][0] < 1024
    (folder / "trace.json").write_text(
        json.dumps(dict(header=header.hex(), frames=log), indent=2) + "\n"
    )
    reason = {
        "OneShot": "one terminal then reuse",
        "Draining": "ordered peer barrier",
        "Tagged": "session serial",
    }[p]
    return [
        *case,
        "allow",
        reason,
        len(log),
        stats["flash"],
        stats["static_ram"],
        stats["kernel"],
        stats["users"][0],
        stats["sha256"],
    ]


def main():
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        lib = Path(tmp) / "libtinkertoy_rs.rlib"
        compile_lib(Path("."), FLAGS, lib)
        base = FLAGS + ["-Dwarnings", "--extern", f"tinkertoy_rs={lib}"]
        OUT.mkdir(parents=True, exist_ok=True)
        with (OUT / "matrix.csv").open("w", newline="") as fp:
            w = csv.writer(fp, lineterminator="\n")
            w.writerow(
                "queue,protocol,shared,buffers,decision,reason,commands,flash,static_ram,msp,task,sha256".split(
                    ","
                )
            )
            for case in CASES:
                row = run(case, base)
                print(row[:-1], flush=True)
                w.writerow(row)
                fp.flush()


if __name__ == "__main__":
    main()
