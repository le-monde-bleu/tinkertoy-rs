"""Offline validation and resource comparison for the R16 archive."""

import csv, json, sys
from interaction16 import OUT as UART, CASES, recipe, exercise
from measure import BASE, layout, report
from board import message

OUT = UART.parent
PRIOR = OUT.parent / "2026-12-22-modules"


def rows(path):
    return list(csv.DictReader(path.read_text(encoding="utf8").splitlines()))


class Replay:
    def __init__(self, items):
        self.items = list(reversed(items))
        self.pending = b""

    def sendall(self, packet):
        self.pending += packet

    def recv(self, count):
        tx, rx = self.items.pop()
        assert self.pending == bytes.fromhex(tx) and count == 4
        self.pending = b""
        return bytes.fromhex(rx)


def uart():
    table = rows(UART / "matrix.csv")
    allowed = 0
    counts = 0
    assert len(table) == 24
    for case, r in zip(CASES, table, strict=True):
        q, p, m, b = case
        assert tuple(r[k] for k in ["queue", "protocol", "shared", "buffers"]) == tuple(
            map(str, case)
        )
        path = UART / f"{q}-{p}-{int(m)}-{b}"
        assert (path / "assembly.rs").read_text() == recipe(case)
        image = path / "monitor.elf"
        if m and b == 2 and p != "Tagged":
            assert (
                r["decision"] == "reject"
                and r["reason"].startswith("E0080")
                and not image.exists()
            )
            continue
        assert r["decision"] == "allow"
        allowed += 1
        stats = report(image)
        assert stats["sha256"] == r["sha256"]
        assert [int(r[k]) for k in ("flash", "static_ram", "msp", "task")] == [
            stats["flash"],
            stats["static_ram"],
            stats["kernel"],
            *stats["users"],
        ]
        log = json.loads((path / "trace.json").read_bytes())
        assert bytes.fromhex(log["header"]) == message(0, BASE + layout(image)[3][0][0])
        peer = Replay(log["frames"])
        exercise(peer, p, m, b)
        assert (
            not peer.items
            and not peer.pending
            and len(log["frames"]) == int(r["commands"])
        )
        counts += len(log["frames"])
    assert allowed == 20
    print(
        "UART archive PASS",
        allowed,
        "accepted,",
        24 - allowed,
        "rejected,",
        counts,
        "commands",
    )


def compare():
    histories = rows(OUT / "shared-history.csv")
    assert [h["queue"] for h in histories] == ["Ring", "Shift"]
    for h in histories:
        assert int(h["seeds"]) * int(h["steps_per_seed"]) == 128 * 8192
        assert int(h["started"]) == sum(
            int(h[k]) for k in ("expired", "data", "cancelled")
        )
        assert all(
            int(h[k]) > 0 for k in ("busy", "expired", "data", "cancelled", "unmatched")
        )
    assert list(histories[0].values())[1:] == list(histories[1].values())[1:]
    assert all(r["exit"] == "0" for r in rows(OUT / "history-run.csv"))

    assert (
        OUT / "baseline.txt"
    ).read_text().strip() == "4b5c5ac7cea6c93f26a202a4402544eceb6e86fa"
    assert all(r["exit"] == "0" for r in rows(OUT / "baseline-run.csv"))
    assert all(
        len(
            [
                r
                for r in rows(OUT / "host.csv")
                if r["suite"] == "interaction"
                and r["configuration"] == k
                and int(r["passed"]) >= 6
            ]
        )
        == 1
        for k in ("default", "fmt-http", "all")
    )
    diff = []

    def add(group, name, key, a, b):
        diff.append([group, name, key, a, b, int(b) - int(a)])

    for file in ("images", "active"):
        data = rows(OUT / (file + ".csv"))
        a, b = (
            [r for r in data if r["stage"] == stage] for stage in ("before", "after")
        )
        assert len(a) == (16 if file == "images" else 3)
        for x, y in zip(a, b, strict=True):
            assert (x.get("arch"), x["role"]) == (y.get("arch"), y["role"])
            for key in x:
                if key == "stacks_B" and x["arch"] == "ia32":
                    assert x[key] == y[key] == ""  # no separate stack measurement
                    continue
                if key not in ("stage", "sha256", "arch", "role"):
                    add(
                        file,
                        x.get("arch", "arm") + "/" + x["role"],
                        key,
                        x[key],
                        y[key],
                    )
    for folder in ("probe", "builtin", "external"):
        a, b = [
            json.loads((d / folder / "report.json").read_bytes()) for d in (PRIOR, OUT)
        ]
        for k in ("flash", "static_ram", "kernel"):
            add("live", folder, k, a[k], b[k])
        for i, (x, y) in enumerate(zip(a["users"], b["users"], strict=True)):
            add("live", folder, f"task{i}", x, y)
    for file in ("paired.csv", "modules.csv"):
        for x, y in zip(rows(PRIOR / file), rows(OUT / file), strict=True):
            keys = ("flash_B", "static_B", "object_B")
            label = [k for k in x if k not in keys]
            assert all(x[k] == y[k] for k in label)
            for k in keys:
                add(
                    file,
                    "/".join(
                        x[t]
                        for t in label
                        if t
                        not in ("words", "host_words", "digest", "external_buffer_B")
                    ),
                    k,
                    x[k],
                    y[k],
                )
    with (OUT / "resource-delta.csv").open("w", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(["suite", "case", "metric", "before_B", "after_B", "delta_B"])
        w.writerows(diff)
    print("Compared", len(diff), "metrics,", sum(r[-1] != 0 for r in diff), "changes")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    uart()
    if "--uart-only" not in sys.argv:
        compare()
