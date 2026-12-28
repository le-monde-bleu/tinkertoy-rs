"""Warm the binary, rotate all six orders and compare subprocess wall time."""

import experiment28 as r
import itertools, re, time, statistics
from pathlib import Path as P


def sample():
    r.tmp = P("target/paired28").resolve()
    r.lab = r.tmp / "tools/n28/lab"
    r.copy()
    report = {}
    for name, file, edits, roots, hand, _, _ in r.cases():
        if name not in r.manual:
            continue
        f = r.tmp / file
        original = f.read_bytes()
        s = original.decode().replace("\r\n", "\n")
        for a, b in edits:
            assert s.count(a) == 1
            s = s.replace(a, b)
        try:
            f.write_text(s, newline="\n")
            exe, t = r.build()
            batch = []
            measured = {}
            for order in [
                ("full", "hand", "selected"),
                *itertools.permutations(("full", "hand", "selected")),
            ]:
                times = []
                for mode in order:
                    start = time.perf_counter_ns()
                    names = (
                        sorted(r.deps)
                        if mode == "full"
                        else (
                            sorted(r.manual[name].split())
                            if mode == "hand"
                            else r.select(roots, r.deps)
                        )
                    )
                    cost = time.perf_counter_ns() - start
                    p, us = r.execute(
                        [exe, "--exact", *names, "--test-threads=1", "--nocapture"]
                    )
                    assert (
                        not p.returncode
                        and sorted(re.findall(r"^test ([\w:]+) \.\.\.", p.stdout, re.M))
                        == names
                    ), p.stdout
                    times.append([mode, cost, us])
                batch.append(times)
            report[name] = dict(compile_us=t, orders=batch)
            r.record("timings.json", report)
            print(name, flush=True)
        finally:
            f.write_bytes(original)


if __name__ == "__main__":
    sample()
