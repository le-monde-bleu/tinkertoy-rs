"""Replay identical ARM images with a task-mode instruction counter. No guest patches."""

from pathlib import Path as P
import gzip, json, struct, subprocess as sp, sys, hashlib

assert __debug__
base = P("results/open-assembly/n29")
out = P("target/meter30")
names = [
    "n28",
    "current",
    "inline-old",
    "inline",
    "queue",
    "close",
    "debug",
    "central",
    "full",
    "plain",
]


def plugin():
    src = P("tools/trace_sp.rs").read_text().replace('"msp"', '"r0"')
    src = (
        src[: src.index("    t.count += 1;")]
        + """
    // SP == PSP and thread mode. Record task instruction count at each SVC
    // and at the next task instruction, with request and return values in R0.
    if state[3]==0 && state[0]==state[2] && state[2]!=0 {
        if t.pc==1 {
            t.file.write_all(&state[1].to_le_bytes()).unwrap();
            t.pc=0;
        }
        t.count+=1;
        t.last[1]=state[1];
    } else if state[3]==11 && t.pc==0 && t.count!=0 {
        t.file.write_all(&t.count.to_le_bytes()).unwrap();
        t.file.write_all(&t.last[1].to_le_bytes()).unwrap();
        t.pc=1;
    }
}
"""
        + src[src.index('unsafe extern "C" fn translate') :]
    )
    src = src.replace(
        "let pc = addr as usize as u32;", "let _pc = addr as usize as u32;"
    ).replace("save: ", "_save: ")
    path = out / "meter.rs"
    path.write_text(src, encoding="utf8")
    sp.run(
        [
            "rustc",
            "--edition",
            "2021",
            "--crate-type",
            "cdylib",
            "-Cpanic=abort",
            "-O",
            path,
            "-o",
            out / "meter.dll",
        ],
        check=True,
    )


def inputs(name, read):
    def data(k):
        return json.loads(read(k + ".json"))

    edge = name in ("queue", "close")
    if edge:
        prefix = name + "-arm/edge-12"
        row = data(prefix)
        pairs = [[v["tx"], v["rx"]] for v in row["frames"][:8]]
    else:
        group = "factors" if name in names[:4] else "relations"
        row = data(group + "/arm")[name]
        prefix = group + "/arm-" + name
        pairs = row.get("pairs", row.get("frames"))
    elf = gzip.decompress(read(prefix + ".elf.gz"))
    assert hashlib.sha256(elf).hexdigest() == row.get("sha", row.get("sha256"))
    return pairs, elf


def score(pairs, raw):
    # QEMU flush may stop inside the next poll. Only completed exchanges are used.
    assert len(raw) % 16 in (4, 8)
    calls = list(struct.iter_unpack("<QII", raw[: (len(raw) - 8) // 16 * 16]))
    if not pairs[0][0]:
        assert calls and calls[0][1] == 4
        return [calls[0][0]]
    values = []
    for i, (count, svc, ret) in enumerate(calls):
        if svc != 19 or not ret:
            continue
        assert ret.to_bytes(4, "little").hex() == pairs[len(values)][0]
        end, op, _ = calls[i + 1]
        assert op == 4 and end > count
        values.append(end - count)
    assert len(values) == len(pairs)
    return values


def run():
    sys.path[:0] = ["tools/n12", "tools/n10"]
    import observe as obs
    from boot import board

    out.mkdir(exist_ok=True, parents=True)
    plugin()
    obs.at.DLL = out / "meter.dll"
    for name in names:
        pairs, elf = inputs(name, lambda k: (base / k).read_bytes())
        image = out / "monitor.elf"
        image.write_bytes(elf)
        for n in range(3):
            probe = obs.at.Trace(out, dict(role="monitor", save=0))
            probe.icount = "shift=3,sleep=off"
            probe.startup_delay = 0.02
            with board.device(out.name, "monitor", probe=probe) as sock:
                sock.settimeout(35)
                if name in ("queue", "close"):
                    board.receive(sock, board.message(0, board.stack(image, "arm")))
                elif pairs[0][0]:
                    board.receive(sock, b"N27!")
                for tx, rx in pairs:
                    if tx:
                        sock.sendall(bytes.fromhex(tx))
                    board.receive(sock, bytes.fromhex(rx))
            raw = probe.path.read_bytes()
            (out / f"{name}-{n}.gz").write_bytes(gzip.compress(raw, mtime=0))
            vals = score(pairs, raw)
            print(name, n, len(vals), sum(vals), flush=True)


if __name__ == "__main__":
    run()
