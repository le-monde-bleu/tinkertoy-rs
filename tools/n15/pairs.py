"""Fresh boot per sample. Time only the fixed serial exchanges."""

import json, random, sys, shutil, time, math, statistics
from pathlib import Path as P

sys.path[:0] = ["tools/n10", "tools/n5"]
from boot import board, sha
from run5 import edge24

out = P("results/open-assembly/n15")
assert __debug__


def stats(xs):
    return {
        "median": statistics.median(xs),
        "p95": sorted(xs)[math.ceil(0.95 * len(xs)) - 1],
    }


def summary(pairs):
    assert len(pairs) == 31
    x, y = zip(*pairs[1:])
    d = [v - u for u, v in zip(x, y)]
    rng = random.Random(15)
    boot = sorted(statistics.median(rng.choices(d, k=30)) for _ in range(10000))
    return dict(
        left=stats(x), right=stats(y), paired=stats(d), ci95=[boot[249], boot[9749]]
    )


def sample(a, kind, which):
    d = P("target") / ("bench15-" + a)
    d.mkdir(exist_ok=True)
    image = d / "monitor.elf"
    edge = kind == "edge"
    if edge:
        src = P("target") / ("twins-" + a) / ("before.elf", "after.elf")[which]
    else:
        src = (
            P("target")
            / ("river-" + a + "-" + ("held", "held-queue-pool")[which])
            / "monitor.elf"
        )
    shutil.copyfile(src, image)
    if edge:
        header = board.stack(image, a)
    with (
        board.device(d.name, "monitor")
        if a == "arm"
        else board.pc("edge" if edge else "pipeline", image)
    ) as sock:
        sock.settimeout(20)
        if edge:
            board.receive(sock, board.message(0, header))
            log = []
            start = time.perf_counter_ns()
            edge24.drive(sock, header, 1024 if a == "arm" else 4096, True, True, log)
            elapsed = time.perf_counter_ns() - start
            assert len(log) == 116
        else:
            board.receive(sock, b"\x73\x03")
            start = time.perf_counter_ns()
            for i, v in enumerate([29, 28, 30, 29, 31, 29], 1):
                sock.sendall(bytes([v]))
                board.receive(sock, bytes([161 if i in (1, 4, 6) else 160, i, i + 3]))
            elapsed = time.perf_counter_ns() - start
    return elapsed, sha(src)


if __name__ == "__main__":
    for a in ("arm", "ia32"):
        for kind in ("edge", "held"):
            path = out / f"pairs-{a}-{kind}.json"
            data = (
                json.loads(path.read_bytes())
                if path.exists()
                else {"pairs_ns": [], "sha256": [None, None]}
            )
            pairs = data["pairs_ns"]
            for i in range(len(pairs), 31):
                pair = [0, 0]
                for j in [1, 0] if i % 2 else [0, 1]:
                    pair[j], digest = sample(a, kind, j)
                    assert data["sha256"][j] in (None, digest)
                    data["sha256"][j] = digest
                pairs.append(pair)
                if i == 30:
                    data["stats_ns"] = summary(pairs)
                path.write_text(json.dumps(data, indent=2) + "\n", newline="\n")
                print(a, kind, i, pair, flush=True)
