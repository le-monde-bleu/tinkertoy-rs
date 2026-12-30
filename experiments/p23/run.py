"""Offline P22 vs working tree. Run at repository root with Python -B."""

import io, json, sys, subprocess as sp, tempfile, shutil, tarfile, re
from pathlib import Path as P

sys.path.insert(0, "experiments/p19")
from common import r, inspect

base = "2c21c037f215369eeb0142276b185beb8dc5597b"
out = P("experiments/p23/results")
out.mkdir(exist_ok=True)
parts = "Cargo.toml Cargo.lock .cargo foundation composition modules systems apps experiments/machine.mjs experiments/p1/baseline.json experiments/p9/check.mjs".split()


def stage(w, old):
    if old:
        with tarfile.open(
            fileobj=io.BytesIO(sp.check_output(["git", "archive", base, *parts]))
        ) as ar:
            for f in ar:
                if f.isfile():
                    dest = w / f.name
                    assert w in dest.resolve().parents
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(ar.extractfile(f).read())
    else:
        for f in parts:
            dest = w / f
            dest.parent.mkdir(exist_ok=True, parents=True)
            if P(f).is_dir():
                shutil.copytree(f, dest)
            else:
                shutil.copyfile(f, dest)
    p = w / "experiments/p9/check.mjs"
    src = p.read_text()
    assert src.count('? "boot,batch"') == 1
    p.write_text(src.replace('? "boot,batch"', "? process.env.MODE"))


def run(*args, **env):
    return sp.check_output(args, cwd=w, env=dict(r.env, **env), encoding="utf8")


def board(mode, roles):
    result = json.loads(
        run(
            "node",
            "experiments/p9/check.mjs",
            r.deps,
            P9_ONLY="arm,pc,p9," + roles,
            GATEWAY_BATCH=str(int(mode != "boot")),
            MODE=mode,
        )
    )
    for x in result["results"]:
        x["mode"] = mode
        inspect(w / "target" / x["target"] / "release" / x["role"], x)
        assert bool(x["pool"]) == (mode != "boot")
        assert x["stacks"] > 0
        yield x


def measure():
    rows = [
        x
        for mode, roles in [
            ("boot", "monitor,actuator,gateway"),
            ("boot,batch", "gateway"),
            ("boot,batch-copy", "gateway"),
        ]
        for x in board(mode, roles)
    ]
    assert len(rows) == 10
    return rows


def compare(rows, ref):
    for x in rows:
        (b,) = [y for y in ref if all(x[k] == y[k] for k in ("target", "role", "mode"))]
        for k in ("normalized", "tx", "fragments", "stacks"):
            assert b[k] == x[k], k
        assert sorted(b["pool"].values()) == sorted(x["pool"].values())


def main(job):
    global w
    with tempfile.TemporaryDirectory(dir=P.home(), prefix="tt23-") as temp:
        w = P(temp)
        stage(w, job == "before")
        if job in ("before", "after"):
            rows = measure()
            if job == "after":
                compare(rows, r.read(out / "before.json"))
            r.write(out / (job + ".json"), rows)
        else:
            import checks

            if job == "tests":
                checks.tests(w, run, out, r)
            elif job == "swaps":
                checks.swaps(w, run, out, r, board, compare)
            elif job == "boundary":
                checks.boundary(w, out, r)
            else:
                raise ValueError(job)


if __name__ == "__main__":
    assert __debug__
    for job in sys.argv[1:] or ["before", "after", "tests", "swaps", "boundary"]:
        main(job)
