"""Offline verification, including the original phase-I SP and timing replay."""

from pathlib import Path as P
import sys, runpy, json, re, tempfile
from statistics import median

sys.path.insert(0, "experiments/phase1")
import run

if not __debug__:
    raise SystemExit("assertions required")
run.pin = "d80a3031f2699240b89328933f01878217915f26"
o = P(sys.argv[1]) if len(sys.argv) > 1 else P(__file__).parent / "results"
ref = P("experiments/p1016/results/recipe.json")
sys.argv = ["verify.py", str(o), str(ref)]
# The historical tool fixes P10.11 in its source. Change only the input
# selector in a private copy so the P10.13 driver can still check its tree.
source = (run.here / "verify.py").read_text(encoding="utf8")
selector = 'previous = read(P("experiments/p1011/uart.json"))["results"]'
assert source.count(selector) == 1
with tempfile.TemporaryDirectory() as temp:
    replay = P(temp) / "verify.py"
    replay.write_text(
        source.replace(selector, 'previous = read(P(sys.argv[2]))["images"]'),
        encoding="utf8",
    )
    runpy.run_path(str(replay), run_name="__main__")


def get(k):
    return run.read(o / (k + ".json"))


def txt(k):
    return (o / (k + ".txt")).read_text(encoding="utf8")


def tests(k):
    return sorted(re.findall(r"^test (.+) \.\.\. ok$", txt(k), re.M))


assert len(tests("host")) == 49 and tests("host") == tests("miri")
assert len(txt("entry").splitlines()) == 6 and txt("dependencies").count("OK") == 8
assert len(json.loads(txt("budget"))["rejected"]) == 4
images = get("report")["images"]
targets = {"thumbv7m-none-eabi", "i686-unknown-linux-gnu"}
for k in ("p2", "p7", "p8"):
    a = get(k + "-machine")
    if k == "p2":
        assert a["edges"]["tt-startup"] == []
        a = a["results"]
    assert (
        len(a) == 4
        and len({(i["target"], i.get("mode", i.get("bin"))) for i in a}) == 4
    )
    assert {i["target"] for i in a} == targets
for k in ("p4", "p5", "p6", "p96"):
    assert targets <= json.loads(txt(k)).keys()
assert json.loads(txt("p7"))["extension"]
probe = get("probe")
assert len(probe["rejected"]) == 2 and probe["default_composition"] == [
    "tt-composition",
    "tt-modules",
]
assert len(get("symbols")) == 6
for t in targets:
    lcs = get("lcs-after")[t]
    assert [n for n, v in lcs["expanded_hits"].items() if v] == ["tt-startup"]
    assert probe["markers"][t] == dict(
        monitor=["route", "frame"], actuator=["route", "frame"], gateway=["table"]
    )
    for role in ["monitor", "actuator", "gateway"]:
        assert lcs["images"][role]["trusted"] == ["tt-startup"]

        def one(rows):
            (x,) = [v for v in rows if (v["role"], v["target"]) == (role, t)]
            return x

        base = one(run.read(ref)["images"])
        v = one([x for x in get("p9")["results"] if x["variant"] == "p9"])
        s = one(get("symbols"))
        assert s["sha256"] == v["sha256"] and not s["alloc_symbols"]
        if role != "gateway":
            assert s["stack_base"] == int.from_bytes(
                bytes.fromhex(v["rx"])[4:8], "little"
            )
            for k in ("direct_with_receiver", "routed_with_old_input"):
                assert one(probe[k])["normalized"] == v["normalized"]
        if t.startswith("thumb"):
            assert images["p9-" + role]["flash"] == base["code"]
        else:
            x = get("ia32")[role][0]
            assert (x["load"], x["bss"]) == (base["code"], base["bss"])
for label, tag in [("cpp", "cpp"), ("rust", "p9")]:
    row = get("loop-" + label)
    assert row["elf"] == {
        k: images[tag + "-" + k]["sha256"] for k in ("monitor", "actuator", "gateway")
    }
    assert len(row["events"]) == 62
for i, (a, b) in enumerate(zip(get("loop-cpp")["events"], get("loop-rust")["events"])):
    assert a[:2] == b[:2] and (a[2][:8] == b[2][:8] if i < 2 else a == b)
for role, x in get("assembly").items():
    print(role, sum(x["paper"]), *[sum(x[k]["substantive"]) for k in ("cpp", "rust")])
for n, cb, rb, c, r, estimate in get("buddy")["rows"]:
    assert c == r and cb == max(rb, 4) and rb == 2 ** (n - 3) and estimate == 16 * n
blocks = get("rtt")["blocks"]
pairs = [
    {j["system"]: median(j["raw"]) for j in blocks[i : i + 2]} for i in range(0, 20, 2)
]
print("Rust lower RTT median in", sum(p["cpp"] > p["rust"] for p in pairs), "pairs")
print("PASS: P10.16")
