"""Single-client UART pairs. Keep invalid ablations outside applications."""

import csv, json, os, shutil, subprocess as sp, time
from pathlib import Path
from interaction16 import (
    FLAGS,
    compile_lib,
    recipe,
    exercise,
    device,
    receive,
    message,
    BASE,
    layout,
    report,
)
from stage import ATTR_ROOT

SRC = Path("tools/route_a/attribution")
OUT = ATTR_ROOT / "pairs18"
WORK = Path("target/attribute18")
TABLE = {
    (
        q,
        p,
    ): f"tinkertoy_rs::interaction::Endpoint<tinkertoy_rs::transfer::{p},tinkertoy_rs::request::{q}<tinkertoy_rs::interaction::Message>,false,1>"
    for q, p in [
        ("Shift", "Tagged"),
        ("Shift", "OneShot"),
        ("Shift", "Draining"),
        ("Ring", "Tagged"),
        ("Ring", "OneShot"),
        ("Ring", "Draining"),
    ]
}
VARIANTS = {
    "manual": "false,false,false",
    "dynamic": "true,false,false",
    "checked": "false,false,true",
    "early": "false,true,false",
}


def assembly(q, p, v):
    if v == "endpoint":
        return recipe((q, p, False, 1))
    if v == "table":
        return f"type Link = {TABLE[q,p]};\n"
    return f"""#[path=r"../../tools/route_a/attribution/owner.rs"] mod owner;
type Link=owner::Owner<tinkertoy_rs::transfer::{p},tinkertoy_rs::request::{q}<tinkertoy_rs::interaction::Message>,{VARIANTS[v]}>;
"""


def main():
    WORK.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True, parents=True)
    lib = WORK / "libtinkertoy_rs.rlib"
    compile_lib(Path("."), FLAGS, lib)
    config = WORK / "assembly.rs"
    image = WORK / "monitor.elf"
    with (OUT / "cost.csv").open("w", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(
            "queue protocol version flash static_ram msp task build_us accepted busy data cancelled timeout lost sha256".split()
        )
        for q, p in TABLE:
            for v in ["endpoint", "table", *VARIANTS]:
                if v == "early" and p == "Tagged":
                    continue
                folder = OUT / f"{q}-{p}-{v}"
                folder.mkdir(exist_ok=True)
                config.write_text(assembly(q, p, v))
                start = time.perf_counter_ns()
                sp.run(
                    FLAGS
                    + [
                        "-Dwarnings",
                        "--extern",
                        f"tinkertoy_rs={lib}",
                        "--cfg",
                        "route_interaction",
                        "tools/route_a/interaction/client.rs",
                        "-Clto",
                        "-Clink-arg=-Tboard.ld",
                        "-o",
                        image,
                    ],
                    env=dict(os.environ, ASSEMBLY=str(config.resolve())),
                    check=True,
                )
                elapsed = (time.perf_counter_ns() - start) // 1000
                with device(WORK.name, "monitor") as sock:
                    receive(sock, message(0, BASE + layout(image)[3][0][0]))
                    log = exercise(sock, p, False, 1) if v != "early" else stale(sock)
                s = report(image)
                for ext in [".elf", ".ram"]:
                    shutil.copyfile(image.with_suffix(ext), folder / ("monitor" + ext))
                (folder / "frames.json").write_text(json.dumps(log) + "\n")
                if v == "manual" and p != "Tagged":
                    with device(WORK.name, "monitor") as sock:
                        receive(sock, message(0, BASE + layout(image)[3][0][0]))
                        protected = stale(sock, p)
                    (folder / "protected.json").write_text(json.dumps(protected) + "\n")
                codes = [bytes.fromhex(b)[0] for a, b in log]
                n, busy, data, c, t = map(codes.count, [1, 2, 16, 18, 20])
                row = [
                    q,
                    p,
                    v,
                    s["flash"],
                    s["static_ram"],
                    s["kernel"],
                    s["users"][0],
                    elapsed,
                    n,
                    busy,
                    data,
                    c,
                    t,
                    n - data - c - t,
                    s["sha256"],
                ]
                print(row[:-1], flush=True)
                w.writerow(row)
                fp.flush()


def stale(sock, protected=None):
    import struct

    log = []
    seq = [
        (1, 65535, 0, 1, 1, 0),
        (3, 1, 0, 5, 0, 0),
        (5, 0, 0, 18, 1, 0),
        (1, 65535, 0, 1, 2, 0),
        (2, 0, 99, 5, 0, 0),
        (5, 0, 0, 16, 2, 99),
    ]
    if protected:
        seq[3:] = [(1, 65535, 0, 2, 0, 0), (2, 0, 99, 6, 0, 0), (5, 0, 0, 7, 0, 0)]
        if protected == "Draining":
            seq.append((4, 1, 0, 5, 0, 0))
        seq.extend([(1, 65535, 0, 1, 2, 0), (2, 0, 42, 5, 0, 0), (5, 0, 0, 16, 2, 42)])
    for op, n, v, code, i, data in seq:
        packet = struct.pack(
            "<BBBHBBB", 165, op, 0, n, v, op ^ (n & 255) ^ (n >> 8) ^ v, 90
        )
        sock.sendall(packet)
        reply = receive(sock, struct.pack("<BHB", code, i, data))
        log.append([packet.hex(), reply.hex()])
    return log


if __name__ == "__main__":
    main()
