"""Offline audit of mixed-board data. Run from the repository root, without -O."""

import gzip, hashlib, json, re, statistics as st, sys, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "experiments/tools")
from active_report import replay

if not __debug__:
    raise RuntimeError
here = P("experiments/p22-eval")
out = P(sys.argv[1]) if len(sys.argv) > 1 else here / "results"


def get(key):
    return json.loads((out / (key + ".json")).read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def put(name, data):
    (out / name).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


pin = get("inputs")["pin"]
assert pin == "c6d4740ee700c551a6892dd57eb9578173db7bfc"


def prior(path):
    return json.loads(sp.check_output(["git", "show", pin + ":experiments/" + path]))


assert get("inputs")["board"] == "lm3s6965evb"
inputs = get("sources")
for script, h in inputs["script_hashes"].items():
    assert (
        hashlib.sha256(P(script).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == h
    ), script
import io, tarfile

src = {
    path: row["hash"]
    for group in inputs["rust_sources"].values()
    for path, row in group.items()
}
with tarfile.open(
    fileobj=io.BytesIO(sp.check_output(["git", "archive", pin, *src]))
) as tar:
    for member in tar:
        if member.isfile():
            assert hashlib.sha256(
                tar.extractfile(member).read()
            ).hexdigest() == src.pop(member.name)
assert not src
assert get("ports")["rtos\\tasks.rs"] == inputs["rtos"]["tasks.rs"]["hash"]
ports = prior("compare/results/ports.json")
for name, h in ports.items():
    if name.endswith((".tgz", ".config")):
        assert get("ports")[name] == h
for mode in ("host", "miri"):
    log = (out / (mode + ".txt")).read_text(encoding="utf8")
    expected = prior("p22/results/host.json")
    if mode == "miri":
        expected.remove("bounded_full")
    else:
        stats = re.findall(
            r"states=(\d+) shortest_max=\d+ accepted=(\d+) rejected=(\d+) mismatches=0",
            log,
        )
        assert [int(s) for s, a, b in stats] == [55, 2989]
        assert sum(int(a) + int(b) for s, a, b in stats) == 78429
    assert "FAILED" not in log
    assert sorted(re.findall(r"^test (\S+) \.\.\.", log, re.M)) == expected
    assert sum(map(int, re.findall(r"test result: ok\. (\d+) passed", log))) == len(
        expected
    )
trust = {}
for arch, data in get("boundary").items():
    assert {k for k, v in data["expanded"].items() if v} == {"tt-startup"}
    assert len(data["images"]) == 9
    trust[arch] = {}
    for name, x in data["images"].items():
        assert (
            x["tcb"] == x["bycrate"]["tt-startup"]
            and sum(x["bycrate"].values()) == x["total"]
        )
        trust[arch][name] = [x["tcb"], x["total"]]
assert len(trust) == 2
# Verify replays and distinguish simultaneous maxima from sums of per-task maxima.
mem = {}
layout = get("layout")
for name, h in inputs["firmware"].items():
    assert h == layout["word-gateway" if name == "word.elf" else "p9-" + name]["sha256"]
for k, v in layout.items():
    if k.startswith("original"):
        continue
    samples = []
    for prefix in ("", "trial2/", "trial3/"):
        row = get(prefix + k)
        m = row["meta"]
        assert m["source"] == sha(P("experiments/tools/trace_sp.rs"))
        assert m["sha256"] == v["sha256"] and m["stacks"] == get(k)["meta"]["stacks"]
        raw = gzip.decompress((out / (prefix + k + ".gz")).read_bytes())
        # replay checks the 32-byte records and the trailing u64 instruction count.
        a = replay(m, raw)
        assert (
            a == row["active"] and a["joint"] <= a["total"] == a["kernel"] + a["user"]
        )
        samples.append(a)
    reserve = sum(size for addr, size in m["stacks"].values())
    if k.startswith(("cpp", "p9", "word")):
        reserve += 16 * (len(m["stacks"]) - 1)
    assert reserve + v["static"] == v["budget"]
    mem[k] = {p: v[p] for p in ("flash", "static", "budget")}
    for f in ("kernel", "user", "total", "joint"):
        values = [x[f] for x in samples]
        mem[k][f] = dict(
            raw=values, median=st.median(values), min=min(values), max=max(values)
        )
assert len(mem) == 13
for name, x in mem.items():
    print(
        name, x["flash"], x["static"], x["budget"], x["total"]["raw"], x["joint"]["raw"]
    )
sp.run([sys.executable, "-B", "experiments/compare/verify.py", out], check=True)
# Compare request distributions as well as paired medians for each fresh-boot block.
timing = {}
for kind in ("rtt", "guest"):
    data = get(kind)
    labels = list(data["elf"])
    assert len(labels) == 5
    for i in range(10):
        order = labels[(i // 2) :] + labels[: (i // 2)]
        assert [b["system"] for b in data["blocks"] if b["index"] == i] == (
            order[::-1] if i % 2 else order
        )
    series = {}
    for label in labels:
        blocks = [b["raw"] for b in data["blocks"] if b["system"] == label]
        series[label] = [
            st.median([v / 1e6 if kind == "rtt" else v[3] - v[0] + 1 for v in row])
            for row in blocks
        ]
    for label in labels:
        diff = [a - b for a, b in zip(series["rust"], series[label])]
        timing.setdefault(label, {})[kind] = dict(
            stats=data[label],
            blocks=series[label],
            batch_minus_control=diff,
            batch_lower=sum(d < 0 for d in diff),
        )
summary = dict(pin=pin, memory=mem, performance=timing, boundary=trust)
put("summary.json", summary)
for label, x in timing.items():
    g = x["guest"]["stats"]
    print(
        label,
        [g[k]["median"] for k in ("receive", "translate", "send", "first_to_last")],
        x["rtt"]["stats"]["median"],
    )
print("PASS: 39 SP traces, 18 boundary scans, 72 host tests, 71 Miri tests")
