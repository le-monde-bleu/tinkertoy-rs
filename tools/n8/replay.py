"""Offline consumer. Only verified ELFs are passed to the emulator."""

import sys, csv, json, hashlib, shutil, gzip, struct, statistics, time
from pathlib import Path as P

sys.path[:0] = ["tools", "tools/route_a", "tools/paper", "sdk"]
import platform20 as board, edge24, active_trace, active_report
from interaction16 import exercise
from compare23 import measure
from measure import layout, BASE

assert __debug__
A = P("../tinkertoy-rs-n8test")
B = P("target/n8/result")
C = P("../tinkertoy-rs-n8work")
D = P("results/native/n8")
D.mkdir(exist_ok=True, parents=True)


def load(p):
    return json.loads(p.read_bytes())


def save(p, x):
    p.write_text(json.dumps(x, indent=2, sort_keys=True) + "\n", newline="\n")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def reference(a, r, mode):
    if r == "fmt":
        p = C / "target/n7" / a / "sdk-fmt.elf"
        return p, load(p.with_suffix(".json"))["sha256"]
    rec = next(
        row
        for row in csv.DictReader((A / "results/native/n1/baseline.csv").open())
        if (row["arch"], row["role"], row["mode"]) == (a, r, mode)
    )
    return (
        A
        / "target"
        / f"n1-{r}-{a}-{mode}"
        / ("lifecycle.elf" if r == "lifecycle" else "monitor.elf"),
        rec["sha256"],
    )


def image(a, key, source, tag):
    r = key.split("-")[0]
    if key.endswith("-proof"):
        r = "lifecycle"
    name = "lifecycle" if r == "lifecycle" else "monitor"
    mode = key.split("-")[-1] if "-" in key else "default"
    if key.endswith("-proof") or (r == "lifecycle" and mode == "default"):
        mode = "full"
    if source == "A":
        f, h = reference(a, r, mode)
    else:
        f = B / a / (key + ".elf")
        h, n = f.with_suffix(".sha").read_text().split()
        assert n == f.name
    assert sha(f) == h
    w = P("target") / f"n8-{tag}-{a}"
    w.mkdir(exist_ok=True)
    dst = w / (name + ".elf")
    shutil.copyfile(f, dst)
    assert sha(dst) == h
    return dst, h, ("gateway" if r == "fmt" else r), mode


def describe(p, a):
    with p.open("rb") as stream:
        e = board.ELFFile(stream)
        assert e.elfclass == 32 and e.header.e_machine == (
            "EM_ARM" if a == "arm" else "EM_386"
        )
        sections = {s.name: s.data_size for s in e.iter_sections() if s["sh_flags"] & 2}
        loads = [
            [s[k] for k in ("p_paddr", "p_vaddr", "p_filesz", "p_memsz", "p_flags")]
            for s in e.iter_segments()
            if s["p_type"] == "PT_LOAD"
        ]
        code = {s.name: s.data().hex() for s in e.iter_sections() if s.name == ".text"}
        return dict(
            sections=sections,
            loads=loads,
            text=hashlib.sha256(bytes.fromhex(code[".text"])).hexdigest(),
        )


def run(a, key, src="B", tag="boot", trace=False):
    p, h, r, m = image(a, key, src, tag)
    addr = (
        None
        if r == "gateway" or (a == "ia32" and r == "pipeline")
        else board.stack(p, a)
    )
    info = describe(p, a)
    probe = None
    if trace:
        assert a == "arm"
        meta = active_trace.describe("rust", p.stem, p.parent.name)
        if r == "pipeline":
            meta["role"] = r  # SVC, no UART input IRQ
        probe = active_trace.Trace(p.parent, meta)
        probe.icount = "shift=3,sleep=off"
        probe.startup_delay = 0.5 if r == "gateway" else 0.02
    history = []
    with (
        board.device(p.parent.name, p.stem, probe=probe)
        if a == "arm"
        else board.pc(r, p)
    ) as sock:
        sock.settimeout(40)
        if r in ("edge", "sampler", "thermal"):
            head = board.receive(sock, board.message(15 if r == "thermal" else 0, addr))
            if r == "edge":
                edge24.drive(
                    sock, addr, 1024 if a == "arm" else 4096, True, True, history
                )
            elif r == "sampler":
                history = exercise(sock, "Tagged", True, 2)
            else:
                history = [["", head.hex()]]
                for tx, rx in load(
                    P("results/paper/r23/downstream") / a / "thermal/frames.json"
                )[1:]:
                    sock.sendall(bytes.fromhex(tx))
                    history.append([tx, board.receive(sock, bytes.fromhex(rx)).hex()])
        elif r == "lifecycle":
            history = board.receive(sock, b"SCT*W" * 6 + b"PASS\n").decode()
        else:
            history = board.exercise_role(sock, r, addr)
    if probe:
        shutil.copyfile(probe.snapshot, p.with_suffix(".ram"))
        raw = probe.path.read_bytes()
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        stats = active_report.replay(meta, raw)
        info.update(meta=meta, active=stats)
        (D / f"{src}-{key}.bin.gz").write_bytes(gzip.compress(raw, mtime=0))
    if a == "arm":
        _, _, irq, users = layout(p)
        info["reserved"] = dict(
            irq=irq[1] - irq[0],
            tasks=sum(y - x for x, y in users),
            region=info["sections"].get(".stacks"),
        )
    assert sha(p) == h
    info.update(sizes=measure(p, a), sha256=h, trace=history, role=r, mode=m, sp=addr)
    return info


def group(a, phase):
    keys = {
        "default": "edge lifecycle pipeline monitor actuator gateway sampler thermal fmt",
        "proof": "default-proof linked-proof buddy-proof kill-proof",
        "checked": "edge-full edge-auto edge-manual lifecycle-full lifecycle-auto lifecycle-manual sampler-full sampler-auto sampler-manual",
    }[phase].split()
    records = {}
    for k in keys:
        records[k] = run(a, k)
        print(a, k, records[k]["sizes"], flush=True)
    save(D / f"{phase}-{a}.json", records)


if __name__ == "__main__":
    if sys.argv[1] == "trace":
        records = load(D / "active.json") if (D / "active.json").exists() else {}
        for key in sys.argv[2:]:
            for src in ["A", "B"]:
                rec = run("arm", key, src, "trace8", True)
                print(
                    src,
                    key,
                    rec["active"]["joint"],
                    rec["meta"]["instructions"],
                    flush=True,
                )
                records[src + "-" + key] = rec
                save(D / "active.json", records)
    else:
        group(*sys.argv[1:])
