"""Measure the same 32 to 54 byte workload in equal-length paths."""

from common import *

pins = {
    "word": "d80a3031f2699240b89328933f01878217915f26",
    "pool": "a1fff97e5278810fb80adc94ad81120d37b9708a",
    "safe": pin,
}


def build(root, name):
    w = root / name
    r.pin = pins[name]
    r.prepare(w)
    f = w / "experiments/p9/check.mjs"
    if name == "safe":
        for d in ("apps/sampler", "systems/sampler", "systems/mixed"):
            shutil.copytree(d, w / d, ignore=shutil.ignore_patterns("target"))
        f.write_text(
            f.read_text().replace('"--features","boot"', '"--features","boot,batch"')
        )
    env = dict(r.env, P9_ONLY="arm,pc,p9,gateway")
    rows = json.loads(
        sp.check_output(["node", "experiments/p9/check.mjs", r.deps], cwd=w, env=env)
    )["results"]
    assert len(rows) == 2
    for row in rows:
        inspect(w / "target" / row["target"] / "release/gateway", row)
        row["recipe"] = name
    r.write(w / "out/p9.json", dict(results=rows))
    sp.run([sys.executable, "-B", "experiments/p10/trace.py", w], check=True, env=r.env)
    for ext in ("json", "gz"):
        shutil.copyfile(w / ("out/p9-gateway." + ext), dest / (name + "-sp." + ext))
    return rows


with tempfile.TemporaryDirectory(prefix="tt-p19-gw-", dir=P.home()) as tmp:
    root = P(tmp)
    rows = []
    for name in pins:
        rows += build(root, name)
    for row in rows:
        assert all(row[k] == rows[0][k] for k in ("rx", "tx", "fragments"))
    r.write(dest / "gateway.json", rows)
    src = P("experiments/phase1/perf.py").read_text()
    src = (
        src[: src.index("images = dict(")]
        + 'images={k:w.parent/k/"target/thumbv7m-none-eabi/release/gateway" for k in ("word","pool","safe")}\n'
        + src[src.index("sp.run(") :]
    )
    src = src.replace(
        "from run import",
        'import sys\nsys.path.insert(0,"experiments/phase1")\nfrom run import',
    ).replace(
        '        for label in ["cpp", "rust"] if block % 2 == 0 else ["rust", "cpp"]:',
        """        order=list(images)
        j=(block//2)%len(order)
        order=order[j:]+order[:j]
        for label in order if block%2==0 else order[::-1]:""",
    )
    assert "order=list" in src
    sp.run(
        [sys.executable, "-B", "-", root / "safe", "guest", "rtt"],
        input=src.encode(),
        env=r.env,
        check=True,
    )
    for kind in ("guest", "rtt"):
        shutil.copyfile(root / "safe/out" / (kind + ".json"), dest / (kind + ".json"))
