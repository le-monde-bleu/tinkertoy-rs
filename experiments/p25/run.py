"""P25 uses P24's paired reference images and P23's fixed host tooling."""

import json, sys, tempfile, runpy
from pathlib import Path as P

assert __debug__
p = runpy.run_path("experiments/p23/run.py")["stage"].__globals__
p["parts"] += ["experiments/p15/check.mjs", "experiments/p19/work.mjs"]
sys.path[:0] = ["experiments/p24", "experiments/p23"]
import probes, checks

out = P("experiments/p25/results")
out.mkdir(exist_ok=True)
r = p["r"]


def trace(s):
    return s.replace("EDGE A0 STOP B4 RETRY", "EDGE STOP RETRY").replace(
        "EDGE 3 OFF FREE 2 ISOLATED 0",
        "EDGE 3 OFF" + ("\n" if "\nEDGE 1" in s else "\\n") + "EDGE FREE",
    )


def gateway(w):
    src = w / "systems/gateway/src/main.rs"
    old = "assert_eq!(Call::<RECEIVE>::call(&mut port, t.sequence()), 0);"
    assert src.read_text().count(old) == 1
    src.write_text(
        src.read_text().replace(
            old, "assert!(Call::<RECEIVE>::call(&mut port, t.sequence()) == 0);"
        )
    )
    rows = r.read(out / "release.json")
    for mode in ["boot,batch", "boot,batch-copy"]:
        for x in p["board"](mode, "gateway"):
            (i,) = [
                i
                for i, b in enumerate(rows)
                if all(b[k] == x[k] for k in ("target", "role", "mode"))
            ]
            rows[i] = x
    p["compare"](rows[:10], r.read(P("experiments/p24/results/after.json"))[:10])
    r.write(out / "gateway-boolean.json", rows[6:10])


def images(w, acceptance):
    rows = [] if acceptance else p["measure"]()
    for script in ["p15/check", "p19/work"]:
        if acceptance:
            f = w / ("experiments/" + script + ".mjs")
            s = f.read_text()
            assert s.count('"boot"') == 1
            f.write_text(s.replace('"boot"', '"boot,acceptance"'))
        for x in json.loads(p["run"]("node", "experiments/" + script + ".mjs", r.deps)):
            x.setdefault("role", "sampler")
            x["mode"] = "boot"
            p["inspect"](w / "target" / x["target"] / "release" / x["role"], x)
            rows.append(x)
    ref = r.read(P("experiments/p24/results/after.json"))
    if not acceptance:
        p["compare"](rows[:10], ref[:10])
    else:
        ref = ref[10:]
    for a, b in zip(ref, rows, strict=True):
        for k in ("target", "role", "mode", "state", "stacks"):
            assert a[k] == b[k], (k, b["role"])
        assert sorted(a["pool"].values()) == sorted(b["pool"].values())
        assert trace(a.get("output", "")) == b.get("output", "")
        for k in (".data", ".bss"):
            assert a["sections"].get(k) == b["sections"].get(k)
    r.write(out / ("acceptance.json" if acceptance else "release.json"), rows)


for job in sys.argv[1:] or ["release", "acceptance", "checks", "swaps", "boundary"]:
    with tempfile.TemporaryDirectory(prefix="tt25-", dir=P.home()) as tmp:
        w = p["w"] = P(tmp)
        p["stage"](w, False)
        script = w / "experiments/p19/work.mjs"
        script.write_text(trace(script.read_text()))
        if job in ("release", "acceptance"):
            images(w, job == "acceptance")
        elif job == "gateway-boolean":
            gateway(w)
        elif job == "checks":
            probes.isolated(w, p, out)
            checks.tests(w, p["run"], out, r)
        elif job == "swaps":
            probes.swaps(w, p, out)
        elif job == "boundary":
            # Extend the P24 path attribution list for the shared result printer.
            src = P("experiments/p24/probes.py").read_text()
            src = src.replace(
                "for a, b in [",
                """src=src.replace('"systems/shared/alarm.rs",','"systems/shared/alarm.rs","systems/shared/decimal.rs",')
    for a, b in [""",
                1,
            )
            ns = {}
            exec(src, ns)
            ns["boundary"](w, p, out)
        else:
            raise ValueError(job)
