"""Faults in the six actual replacement paths. Separate copies, independent of experiment28.py."""

import experiment28 as r
from pathlib import Path as P
import re, difflib, json

r.tmp = P("target/negative28").resolve()
r.lab = r.tmp / "tools/n28/lab"
module = "src/system/modules.rs"
variants = {
    "queue": (
        "src/contracts/request.rs",
        "let p = self.0[0];",
        "let p = self.0[1];",
        "fifo_order",
    ),
    "pool": (
        module,
        "self.0[i] = Some(sample);",
        "self.0[i] = Some(sample.wrapping_add(1));",
        "reuse",
    ),
    "controller": (module, "self.wake(1).unwrap()", "self.wake(0).unwrap()", "stage"),
    "method": (
        module,
        "self.0.resume();\n        value\n",
        "self.0.resume();\n        value.wrapping_add(1)\n",
        "stage",
    ),
    "wire": (r.app, "const REPLY: u16 = 0;", "const REPLY: u16 = 1;", "protocol"),
    "queue pool": (
        r.app,
        "q.push(p.put(x).unwrap() as u8)",
        "q.push(p.put(x).unwrap() as u8 ^ 1)",
        "inbox",
    ),
}


def campaign():
    r.copy()
    results = {}
    for key, (path, a, b, required) in variants.items():
        files = {r.app: r.tmp / r.app, path: r.tmp / path}
        old = {k: v.read_bytes() for k, v in files.items()}
        data = {k: v.decode().replace("\r\n", "\n") for k, v in old.items()}
        for root in key.split():
            for left, right in r.replacements[root]:
                assert data[r.app].count(left) == 1
                data[r.app] = data[r.app].replace(left, right)
        assert data[path].count(a) == 1, (key, a)
        data[path] = data[path].replace(a, b)
        diffs = {}
        try:
            for k, p in files.items():
                p.write_text(data[k], newline="\n")
                diffs[k] = list(
                    difflib.unified_diff(
                        old[k].decode().splitlines(),
                        data[k].splitlines(),
                        n=0,
                        lineterm="",
                    )
                )
            exe, t = r.build()
            row = {"diff": diffs, "compile_us": t}
            for method, names in [
                ("full", sorted(r.deps)),
                ("selected", r.select(set(key.split()), r.deps)),
                ("hand", sorted(r.manual[key].split())),
            ]:
                proc, us = r.execute([exe, "--test-threads=1", "--exact", *names])
                checks = dict(
                    re.findall(r"^test ([\w:]+) \.\.\. (ok|FAILED)$", proc.stdout, re.M)
                )
                failures = sorted(k for k in checks if checks[k] == "FAILED")
                assert (
                    proc.returncode == 101
                    and sorted(checks) == names
                    and required in failures
                ), (key, proc.stdout[-1200:])
                row[method] = dict(us=us, fail=failures, cases=checks)
                if method == "full":
                    row["diagnostic"] = proc.stdout[proc.stdout.index("failures:") :][
                        -1600:
                    ]
            assert row["full"]["fail"] == row["hand"]["fail"] == row["selected"]["fail"]
            print(key, failures, flush=True)
            results[key] = row
            r.record("negative.json", results)
        finally:
            for k, p in files.items():
                p.write_bytes(old[k])


if __name__ == "__main__":
    campaign()
