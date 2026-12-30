"""Reuse frozen P10 trace and phase1 timing drivers without editing their defaults."""

import sys, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "experiments/phase1")
import run as r

w = P(sys.argv[1]).resolve()
out = w / "out"


def adapt(src, *pairs):
    s = P(src).read_text(encoding="utf8")
    for a, b in pairs:
        assert s.count(a) == 1, a
        s = s.replace(a, b)
    return s


if "trace" in sys.argv:
    s = adapt(
        "experiments/p10/trace.py",
        ("lm3s811evb", "lm3s6965evb"),
        (
            "    assert sha(image)",
            """    port = v in ("freertos","zephyr")
    if port:
        import rtos_water
        image=root/"target"/v/(role+".elf")
        regions=rtos_water.symbols(image,v,role)[0]
        row=dict(row,sha256=sha(image))
        if role!="gateway":
            rx=bytearray.fromhex(row["rx"])
            rx[4:8]=regions["input"][0].to_bytes(4,"little")
            row["rx"]=rx.hex()
    assert sha(image)""",
        ),
        (
            "    _, _, kernel, users = m.layout(image)",
            "    if not port:\n        _, _, kernel, users = m.layout(image)",
        ),
        ("    regions = {str", "        regions = {str"),
        ('    regions["irq"]', '        regions["irq"]'),
        (
            "    (save,) = saves",
            '    if v=="zephyr": assert not saves; saves=[0xffffffff]\n    (save,) = saves',
        ),
        ("    water = [", "    water = None if port else ["),
        (
            "        run(r)",
            """        run(r)
        if r["variant"]=="p9":
            for v in sys.argv[2:]:
                if v not in ("freertos","zephyr"):continue
                run(dict(r,variant=v))""",
        ),
    )
    if (w / "word.elf").exists():
        s = s.replace(
            "    assert sha(image)",
            '    if v=="word":image=root/"word.elf"\n    assert sha(image)',
        )
        s += """
for sample in json.loads((out/"word.json").read_bytes())["results"]:
    if sample["variant"]=="p9":run(dict(sample,variant="word"))
"""
    for trial in ("trial2", "trial3"):
        if trial in sys.argv:
            (out / trial).mkdir(exist_ok=True)
            s = s.replace(
                "dest = out / (key", f'dest = out / "{trial}" / (key'
            ).replace('(out / (key + ".gz"))', f'(out / "{trial}" / (key + ".gz"))')
    (w / "trace.py").write_text(s, encoding="utf8")
    sp.run(
        [sys.executable, "-B", w / "trace.py", w, *sys.argv[2:]], check=True, env=r.env
    )
kinds = [i for i in sys.argv[2:] if i in ("rtt", "guest")]
if kinds:
    s = adapt(
        "experiments/phase1/perf.py",
        ("lm3s811evb", "lm3s6965evb"),
        (
            "from run import",
            'import sys\nsys.path.insert(0,"experiments/phase1")\nfrom run import',
        ),
        (
            "images = dict(",
            'images = dict(\n    freertos=w/"target/freertos/gateway.elf", zephyr=w/"target/zephyr/gateway.elf",',
        ),
        (
            '        for label in ["cpp", "rust"] if block % 2 == 0 else ["rust", "cpp"]:',
            """        order=list(images)
        j=(block//2)%4
        order=order[j:]+order[:j]
        for label in order if block%2==0 else order[::-1]:""",
        ),
    )
    if (w / "word.elf").exists():
        s = s.replace("images = dict(", 'images = dict(word=w/"word.elf",').replace(
            "(block//2)%4", "(block//2)%len(order)"
        )
    (w / "perf.py").write_text(s, encoding="utf8")
    sp.run([sys.executable, "-B", w / "perf.py", w, *kinds], check=True, env=r.env)
