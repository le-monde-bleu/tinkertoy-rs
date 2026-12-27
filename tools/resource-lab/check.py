"""Replay saved observations. Pass --live to also compare the just-built ELF files."""

from pathlib import Path as P
from oracle import reference, commands
import csv, sys, json, gzip, struct, hashlib, re, collections, itertools

sys.path.insert(0, "tools")
import active_report as ar

assert __debug__
root = P(sys.argv[1])
host = json.loads((root / "host/host.json").read_text())
assert len(host["mutations"]) == 12
for k, e in host["mutations"].items():
    assert e["full"] > 0
    expected = {"alias": "queue", "early": "loan", "retire": "joint"}[k.split("-")[1]]
    assert {n for n, v in e.items() if v and n != "full"} == {expected}
rows = []
loaded = {}
if "--live" in sys.argv:
    sys.path.insert(0, "tools/n12")
    import observe as obs


def cost(name, r):
    raw = gzip.decompress(
        (root / "boards" / ("n12-arm-reslab-" + name + ".gz")).read_bytes()
    )
    assert ar.replay(r["meta"], raw) == r["active"]
    records = list(ar.RECORD.iter_unpack(raw[:-8]))
    assert (
        len(records) == r["meta"]["records"]
        and int.from_bytes(raw[-8:], "little") == r["meta"]["instructions"]
    )
    calls = collections.defaultdict(list)
    for j, x in enumerate(records):
        if j and x[-1] == 11 and records[j - 1][-1] == 0:
            h = j - 1
            while h and records[h - 1][-1] == 0:
                h -= 1
            calls[x[1]].append(x[0] - records[h][0])
    (send,) = [pc for pc, events in calls.items() if len(events) == len(r["history"])]
    intervals = calls[send][1:]
    assert r["active"]["exception_entries"]["22"] == len(intervals)
    return send, intervals


for mode, g in itertools.product(("full", "swap", "small"), "abcd"):
    name = g + "-" + mode
    a, x = [
        json.loads((root / "boards" / (arch + "-" + name + ".json")).read_text())
        for arch in ("arm", "ia32")
    ]
    data = (
        commands
        if mode != "small"
        else bytes.fromhex("00 08 01 11 18 18 02 10 21 51 91 ff")
    )
    assert (
        a["history"]
        == x["history"]
        == [["", "73"]]
        + [
            [f"{b:02x}", f"{r:02x}"]
            for b, r in zip(data, reference(data, mode == "small"))
        ]
    )
    send, intervals = cost(name, a)
    if "--live" in sys.argv:
        for arch, r in [("arm", a), ("ia32", x)]:
            elf = (
                P("target") / ("n12-" + arch + "-reslab-" + name) / "monitor.elf"
            ).read_bytes()
            assert hashlib.sha256(elf).hexdigest() == r["sha"]
            import io

            obj = obs.board.ELFFile(io.BytesIO(elf))
            loaded[arch + "-" + name] = {
                sec.name: [
                    sec["sh_addr"],
                    sec.data_size,
                    hashlib.sha256(sec.data()).hexdigest(),
                ]
                for sec in obj.iter_sections()
                if sec["sh_flags"] & 2
            }
            if arch == "arm":
                assert elf[65536 + send - 2 : 65536 + send + 2] == bytes.fromhex(
                    "04 20 00 df"
                )
    h = host["groups"][name]
    assert h["errors"] == 0
    lines = [
        l.strip()
        for l in P("tools/resource-lab/src/model/" + g + ".rs").read_text().splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]
    decisions = sum(len(re.findall(r"\b(?:if|match)\b|&&|\|\||\?", l)) for l in lines)
    rows.append(
        [
            name,
            len(lines),
            decisions,
            h["state"],
            *a["sizes"][:2],
            a["active"]["kernel"],
            a["active"]["user"],
            *x["sizes"][:2],
            send,
            sum(intervals),
            " ".join(map(str, intervals)),
        ]
    )
fields = "config lines decision_tokens state arm_flash arm_static active_msp active_task ia_file ia_load svc_pc instructions intervals".split()
if "--live" in sys.argv:
    (root / "alloc.json").write_text(json.dumps(loaded, indent=1) + "\n", newline="\n")
    with (root / "metrics.csv").open("w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([fields, *rows])
with (root / "metrics.csv").open() as f:
    assert list(csv.reader(f)) == [fields] + [list(map(str, r)) for r in rows]
for row in rows:
    print(*row[:-1])

saved = json.loads((root / 'alloc.json').read_text())
assert len(saved)==24
for arch in ('arm','ia32'):
    assert all(saved[arch+'-'+g+'-small']==saved[arch+'-a-small'] for g in 'bcd')
