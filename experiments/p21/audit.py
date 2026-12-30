"""Count the same recipe boundaries on both trees and reconcile deployed artifacts."""

import io, json, subprocess as sp, tarfile, re, hashlib
from pathlib import Path as P

if not __debug__:
    raise RuntimeError
out = P("experiments/p21/results")
pin = "f1be14709116444ac8f24f76ce633310a8a3ddab"


def read(name):
    return json.loads((out / (name + ".json")).read_bytes())


def stats(data):
    lines = [s.split("//")[0].strip() for s in data.splitlines()]
    lines = [s for s in lines if s]
    text = "\n".join(lines)
    # Exclude impl ... for ... and match/route arms from control keywords.
    return dict(
        loc=len(lines),
        body=sum(
            not s.startswith(("use ", "pub use "))
            and not re.fullmatch(r"[{}(),;\s]+", s)
            for s in lines
        ),
        decisions=len(re.findall(r"\b(?:if|while|match|loop)\b|^for\s", text, re.M)),
        aliases=len(re.findall(r"^(?:pub )?type ", text, re.M)),
        functions=len(re.findall(r"\bfn \w+", text)),
    )


def counts(files):
    def get(n):
        return files.get(n, "")

    r = {}
    for (
        app
    ) in "monitor actuator gateway pipeline lifecycle sampler thermal edge".split():
        pkg = (
            "irrigation"
            if app in ("monitor", "actuator", "gateway")
            else ("sampler" if app == "sampler" else "workloads")
        )
        main = pkg + "/" + ("main" if app == "sampler" else app)
        lib = get("irrigation/lib")
        # Only the matching half of the shared irrigation library belongs to each recipe.
        input_part, controller = lib.split("// One permanently idle")
        shared = {
            "monitor": [
                input_part,
                get("irrigation/event_port"),
                get("irrigation/protocol"),
            ],
            "actuator": [
                input_part,
                get("irrigation/event_port"),
                get("irrigation/protocol"),
            ],
            "gateway": [
                lib.split("#[derive(Default)]")[0],
                controller,
                get("irrigation/threads"),
            ],
            "thermal": [get("workloads/alarm")],
            "pipeline": [get("workloads/transfer"), get("mixed/lib")],
            "sampler": [get("sampler/session")],
            "edge": [get("workloads/alarm"), get("mixed/lib")],
        }
        body = get(main)
        r[app] = dict(
            entry=stats(body)["loc"], **stats("\n".join([body] + shared.get(app, [])))
        )
    r["unique"] = stats("\n".join(files.values()))
    return r


paths = ["systems/" + p + "/src" for p in ["irrigation", "sampler", "workloads"]] + [
    "systems/mixed/src/lib.rs"
]


def short(p):
    return p.split("/")[1] + "/" + P(p).stem


with tarfile.open(
    fileobj=io.BytesIO(sp.check_output(["git", "archive", pin, *paths]))
) as t:
    before = {
        short(x.name): t.extractfile(x).read().decode()
        for x in t
        if x.name.endswith(".rs")
    }
after = {
    short(f.as_posix()): f.read_text(encoding="utf8")
    for path in map(P, paths)
    for f in ([path] if path.is_file() else path.glob("*.rs"))
}
assert set(after) - set(before) == {
    "irrigation/threads",
    "sampler/session",
    "workloads/transfer",
}
assert not set(before) - set(after)
assert not any(re.search(r"\bunsafe\b", s) for s in after.values())
sp.run(
    [
        "git",
        "diff",
        "--quiet",
        pin,
        "--",
        "modules",
        "foundation",
        "apps",
        # Only the retired SDK inputs and its two legacy examples were removed.
        ":(exclude,glob)apps/*/system.toml",
        ":(exclude)apps/reference/demo.rs",
        ":(exclude)apps/reference/monitor.rs",
        "composition",
        "systems/mixed",
        "Cargo.toml",
        "Cargo.lock",
    ],
    check=True,
)
report = dict(
    before=counts(before),
    after=counts(after),
    sources={k: hashlib.sha256(v.encode()).hexdigest() for k, v in after.items()},
)


def key(x):
    return x["target"], (
        "word" if x["role"] == "gateway" and not x["pool"] else x["role"]
    )


pairs = {key(x): x for x in read("before")}
new = {key(x): x for x in read("after")}
assert len(pairs) == len(new) == 18
for k, x in new.items():
    prev = pairs[k]
    assert (
        prev["stacks"] == x["stacks"]
        and prev["sections"][".bss"] == x["sections"][".bss"]
    )
    assert list(x["pool"].values()) == list(prev["pool"].values())
    if k[1] not in ("gateway", "word"):
        assert x["file"] == prev["file"]
        if k[0].startswith("thumb"):
            assert x["load"] == prev["load"]
print(report["before"]["unique"], report["after"]["unique"])
for n in report["before"]:
    print(
        n,
        *[
            (report[s][n].get("entry"), report[s][n]["loc"], report[s][n]["body"])
            for s in ("before", "after")
        ]
    )
for k, x in new.items():
    if k[1] in ("gateway", "word"):
        print(k, pairs[k]["file"], x["file"], x["memory"])
import gzip, sys

sys.path.insert(0, "experiments/tools")
from active_report import replay

for case, marker in [("capacity", "Fits<4, 1>"), ("wake", "Route<Wake>")]:
    assert marker in (out / (case + ".txt")).read_text()
snap = read("gateway-sp")
assert snap["meta"]["sha256"] == new["thumbv7m-none-eabi", "gateway"]["sha256"]
assert (
    json.loads(
        json.dumps(
            replay(snap["meta"], gzip.decompress((out / "gateway-sp.gz").read_bytes()))
        )
    )
    == snap["active"]
)
for records in [read("before"), read("after")]:
    for x in records:
        k = key(x)
        expect = {"gateway": 108, "sampler": 16, "edge": 16}.get(k[1])
        assert list(x["pool"].values()) == ([expect] if expect else [])
for x in list(new.values()) + read("swaps"):
    y = new[key(x)]
    for field in ("tx", "normalized", "output", "stacks"):
        if field in y:
            assert x[field] == y[field]
    if x.get("change") in ("split", "full"):
        assert list(x["pool"].values()) == [20]
for target in ["thumbv7m-none-eabi", "i686-unknown-linux-gnu"]:
    records = [x for x in read("swaps") if x["target"] == target]
    assert len(records) == 10
    assert {(x["role"], x["change"]) for x in records} == {
        ("monitor", "sparse"),
        ("actuator", "sparse"),
        ("thermal", "sparse"),
        ("pipeline", "ring"),
        ("edge", "full"),
        ("sampler", "split"),
        ("lifecycle", "array"),
        *(("gateway", mode) for mode in ("ReadyQueue", "WaitQueue", "Scheduler")),
    }
for x in json.loads(P("experiments/p20/results/boards.json").read_bytes())["apps"]:
    for field in ("file", "sections", "stacks", "memory"):
        assert x[field] == pairs[key(x)][field]
    for field in ("tx", "normalized", "output"):
        if field in x:
            assert x[field] == new[key(x)][field]


def names(label):
    s = (out / (label + ".txt")).read_text()
    assert "FAILED" not in s
    return re.findall(r"^test (\S+) \.\.\. ok$", s, re.M)


assert (
    len(names("host")) == 20
    and len(names("miri")) == 9
    and set(names("miri")) <= set(names("host"))
)
assert "invalid_wait_head_never_consumes_uart" in names("miri")
print(
    "PASS: 18 default / word, 20 substitutions, 2 rejections, host 20, Miri 9, gateway SP replay"
)
(out / "summary.json").write_text(
    json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
)
