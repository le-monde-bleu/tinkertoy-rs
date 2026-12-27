"""Independent finite oracle and mutation campaign. Run from repository root."""

from pathlib import Path as P
from oracle import zero, transition, reference, commands
import subprocess as sp, sys, json, shutil, statistics, hashlib, random

assert __debug__
src = P("tools/resource-lab/src")
tmp = P("target/reslab/host")
tmp.mkdir(exist_ok=False, parents=True)
out = P(sys.argv[1])
out.mkdir(exist_ok=False, parents=True)


def case(data, small=False):
    assert len(data) < 256
    return bytes([len(data)]) + bytes(
        x for pair in zip(data, reference(data, small)) for x in pair
    )


def explore(small):
    paths = {zero: b""}
    todo = [zero]
    for s in todo:
        for b in range(256):
            if b & 8:
                continue
            dest, _ = transition(s, b, small)
            if dest not in paths:
                paths[dest] = paths[s] + bytes([b])
                todo.append(dest)
    assert len(paths) == (2 if small else 841)
    data = bytearray()
    for path in paths.values():
        for bit in [0, 8]:
            prefix = bytes(b | bit for b in path)
            for b in range(256):
                data += case(prefix + bytes([b]), small)
    rng = random.Random(22)
    for _ in range(2000):
        data += case(bytes(rng.randrange(160) for _ in range(100)), small)
    return data


sets = {
    "small": explore(True),
    "full": explore(False),
    "queue": case(bytes.fromhex("21 29 01 01 19 09 11 19")),
    "stack": case(bytes.fromhex("21 41 31 41 21 22 32 42")),
    "joint": case(bytes.fromhex("21 01 31 11 31 41 22 01 02 32")),
    "loan": case(bytes.fromhex("51 81 61 81 71 81 52 91 92 71 82")),
    "bench": commands,
}
for name, data in sets.items():
    (tmp / name).write_bytes(data)


def build(path, g, mode):
    flags = ["--cfg", f'feature="{g}"']
    if mode != "full":
        flags += ["--cfg", f'feature="{mode}"']
    exe = tmp / "check.exe"
    sp.run(
        [
            "rustc",
            "--edition=2021",
            "-A",
            "unused",
            "-Copt-level=s",
            *flags,
            path / "host.rs",
            "-o",
            exe,
        ],
        check=True,
    )
    return exe


def run(exe, *names):
    return list(map(int, sp.check_output([exe, *(tmp / n for n in names)]).split()))


report = {
    "rust": sp.check_output(["rustc", "-Vv"], text=True),
    "cases": {k: hashlib.sha256(v).hexdigest() for k, v in sets.items()},
    "groups": {},
    "mutations": {},
}
for g in "abcd":
    for mode in ["full", "swap", "small"]:
        exe = build(src, g, mode)
        diffs, rejects, size, *ns = (
            run(exe, "small") if mode == "small" else run(exe, "full", "bench")
        )
        assert diffs == 0
        rec = dict(errors=diffs, rejected=rejects, state=size, elapsed_ns=ns)
        if ns:
            rec["median_ns"] = statistics.median(ns[1:]) / (50000 * len(commands))
        report["groups"][g + "-" + mode] = rec
        print(g, mode, rec.get("median_ns"), flush=True)
    joint = {
        "a": ("op == 3 && q.0.get(i) != 0", "false"),
        "b": ("op != 3 || r == 0", "true"),
        "c": ("op != 3 || !self.queue.pending(i)", "true"),
        "d": ("r.get(i) == 0", "true"),
    }[g]
    for fault, (old, new) in {
        "retire": joint,
        "alias": ("bytes[i] = v", "bytes[0] = v"),
        "early": ("(8, 3) if v == 48 + g", "(8, 2 | 3) if v & 7 == g"),
    }.items():
        path = tmp / (g + fault)
        shutil.copytree(src, path)
        f = path / ("model/" + g + ".rs" if fault == "retire" else "model.rs")
        code = f.read_text()
        assert code.count(old) == 1, old
        f.write_text(code.replace(old, new))
        exe = build(path, g, "swap")
        errs = {k: run(exe, k)[0] for k in ("queue", "stack", "joint", "loan", "full")}
        assert (
            errs["full"]
            and errs[dict(retire="joint", alias="queue", early="loan")[fault]]
        )
        report["mutations"][g + "-" + fault] = errs
(out / "host.json").write_text(json.dumps(report, indent=2) + "\n", newline="\n")
