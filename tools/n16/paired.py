"""Run after the other suites, from a clean N16 transfer area."""

import json, sys, shutil, time
from receive import base, out, P, digest

sys.path.insert(0, "tools/n15")
from pairs import board, edge24, summary

assert __debug__
manifest = json.loads((out / "handoff.json").read_bytes())


def sample(a, phase, key):
    source = base / "transfer" / phase / "result" / a / (key + ".elf")
    h = manifest[phase + "/" + a]["images"][key]["sha"]
    d = P("target") / ("bench16-" + a)
    d.mkdir(exist_ok=True)
    f = d / "monitor.elf"
    shutil.copyfile(source, f)
    assert digest(f.read_bytes()) == h
    port = "edge" if key == "edge" else "pipeline"
    if key == "edge":
        sp = board.stack(f, a)
    with board.device(d.name, "monitor") if a == "arm" else board.pc(port, f) as s:
        s.settimeout(20)
        if key == "edge":
            board.receive(s, board.message(0, sp))
            log = []
            t = time.perf_counter_ns()
            edge24.drive(s, sp, 1024 if a == "arm" else 4096, True, True, log)
            elapsed = time.perf_counter_ns() - t
            assert len(log) == 116
        else:
            board.receive(s, b"\x73\x03")
            t = time.perf_counter_ns()
            for i, v in enumerate([29, 28, 30, 29, 31, 29], 1):
                s.sendall(bytes([v]))
                board.receive(s, bytes([161 if i in (1, 4, 6) else 160, i, i + 3]))
            elapsed = time.perf_counter_ns() - t
    return elapsed


for arch in ("arm", "ia32"):
    for name, inputs in {
        "edge": [("n8", "edge"), ("open", "edge")],
        "held": [("client", "held"), ("client", "held,queue,pool")],
    }.items():
        f = out / f"{arch}-{name}.json"
        times = []
        sha = [manifest[p + "/" + arch]["images"][k]["sha"] for p, k in inputs]
        for i in range(31):
            pair = [0, 0]
            for j in [1, 0] if i % 2 else [0, 1]:
                pair[j] = sample(arch, *inputs[j])
            times.append(pair)
            print(arch, name, i, pair, flush=True)
        f.write_text(
            json.dumps(
                dict(sha256=sha, pairs_ns=times, stats_ns=summary(times)), indent=2
            )
            + "\n",
            newline="\n",
        )
