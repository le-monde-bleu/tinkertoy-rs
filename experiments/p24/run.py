"""Run in repo root. Reuse P23's pinned emulator, ELF and trace checks."""

import json, sys, tempfile, runpy
from pathlib import Path as P

p = runpy.run_path("experiments/p23/run.py")["stage"].__globals__
p["base"] = "9f2c465d1caba2955d925551ff6b18c5fa7cf9fd"
p["parts"] += ["experiments/p15/check.mjs", "experiments/p19/work.mjs"]
out = P("experiments/p24/results")
out.mkdir(exist_ok=True)
r = p["r"]
assert __debug__
for job in sys.argv[1:] or [
    "before",
    "after",
    "isolated",
    "checks",
    "boundary",
    "swaps",
]:
    with tempfile.TemporaryDirectory(prefix="tt24-", dir=P.home()) as tmp:
        w = p["w"] = P(tmp)
        p["stage"](w, job == "before")
        if job in ("isolated", "swaps", "boundary"):
            import probes

            getattr(probes, job)(w, p, out)
            continue
        if job == "checks":
            sys.path.insert(0, "experiments/p23")
            import checks

            checks.tests(w, p["run"], out, r)
            continue
        assert job in ("before", "after")
        rows = p["measure"]()
        for script in ["p15/check", "p19/work"]:
            for x in json.loads(
                p["run"]("node", "experiments/" + script + ".mjs", r.deps)
            ):
                x.setdefault("role", "sampler")
                x["mode"] = "boot"
                p["inspect"](w / "target" / x["target"] / "release" / x["role"], x)
                rows.append(x)
        assert len(rows) == 20
        r.write(out / (job + ".json"), rows)
        if job == "after":
            old = r.read(out / "before.json")
            p["compare"](rows[:10], old[:10])
            for a, b in zip(old, rows):
                for k in ("target", "role", "mode", "stacks", "state", "output"):
                    assert a.get(k) == b.get(k), (k, b["role"])
                assert sorted(a["pool"].values()) == sorted(b["pool"].values())
