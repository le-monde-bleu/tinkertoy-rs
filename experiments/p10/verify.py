"""Offline acceptance. Run from repository root. Requires only Python and Git."""

import gzip, hashlib, json, re, sys, subprocess
from pathlib import Path as P

sys.path.insert(0, "experiments/tools")
from active_report import replay

if not __debug__:
    raise RuntimeError("assertions required")
root = P("experiments/p10/results")


def read(name):
    return json.loads((root / (name + ".json")).read_bytes())


def fingerprint(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


if sys.argv[1:] == ["--freeze"]:
    names = ".cargo Cargo.toml Cargo.lock foundation modules composition systems/irrigation systems/smoke apps/protocol apps/monitor apps/actuator apps/gateway".split()
    files = subprocess.check_output(
        ["git", "ls-files", "--", *names], text=True
    ).splitlines()
    (root / "inputs.json").write_text(
        json.dumps({p: fingerprint(P(p)) for p in files}, indent=2) + "\n"
    )
for name, h in read("inputs").items():
    assert fingerprint(P(name)) == h, name
subprocess.run(
    [sys.executable, "-B", "experiments/p95/audit.py", root, "experiments/p96"],
    check=True,
)


def tests(name):
    return sorted(
        re.findall(r"^test (.+) \.\.\. ok$", (root / (name + ".txt")).read_text(), re.M)
    )


assert tests("host") == tests("miri") and len(tests("host")) == 33
images = read("report")["images"]
for t in ("arm", "ia"):
    for r in read("field") + read("routes"):
        if r["target"].startswith("thumb") != (t == "arm"):
            continue
        assert (
            r["output"] == "AIR OK\n"
            and r["sha256"] == images[t + "/" + r["variant"]]["sha256"]
        )
    audit = read("disassembly")[t]
    assert len(audit) == 20
    assert audit["direct"]["mapped"] == audit["table"]["mapped"]
    for key in ["monitor", "actuator"]:
        assert audit["before-" + key]["copy"] and not audit[key]["copy"]
    for key, r in audit.items():
        if not key.startswith("before-"):
            assert (
                r["sha256"]
                == images[
                    t
                    + "/"
                    + ("current/" if key in ("monitor", "actuator", "gateway") else "")
                    + key
                ]["sha256"]
            )
assert len(read("field")) == 12 and len(read("routes")) == 8
for t, rows in read("prune").items():
    assert len(rows) == 5
    for pair in rows.values():
        assert [v["probe"] != v["control"] for v in pair.values()] == [True, False]
for p in root.glob("*.gz"):
    r = read(p.stem)
    assert (
        json.loads(json.dumps(replay(r["meta"], gzip.decompress(p.read_bytes()))))
        == r["active"]
    )
    prefix = "initial-" if p.stem.startswith("initial-") else ""
    v = p.stem.removeprefix(prefix).split("-")[0]
    key = (
        "arm/" + dict(p9="current", cpp="fixed", n30="n30")[v] + "/" + r["meta"]["role"]
    )
    assert r["meta"]["sha256"] == read(prefix + "report")["images"][key]["sha256"]
assert len(list(root.glob("*.gz"))) == 11
cpp = read("cpp-build")
assert len(cpp) == 7
for name, item in cpp.items():
    if name == "compiler":
        continue
    v = "fixed" if "-uart-" in name else "original"
    role = name.split("-")[-1].split(".")[0]
    assert item["original"] == item["rebuilt"] == images[f"arm/{v}/{role}"]["sha256"]
assert len(read("prune")) == 2
assert len(read("p9")["results"]) == 15
for role in ("monitor", "actuator", "gateway"):
    group = [r for r in read("p9")["results"] if r["role"] == role]
    assert len(group) == 5 and len({r["normalized"] for r in group}) == 1
    for r in group:
        arch = "arm" if r["target"].startswith("thumb") else "ia"
        v = {"p9": "current", "n30": "n30"}.get(r["variant"], "fixed")
        assert images[f"{arch}/{v}/{role}"]["sha256"] == r["sha256"]
for t, cases in read("p96-check").items():
    expected = 19 if t.startswith("thumb") else 4
    assert sum(value != "compiled" for value in cases["p96"].values()) == expected
print(
    "P10 production manifest, host/Miri, 20 downstream runs, differential probes, ELF identities and SP replay OK"
)
