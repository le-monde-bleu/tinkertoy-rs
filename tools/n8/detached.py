"""Executed in the fresh N7 clone. Verify local observations independently of release pins."""

import os, subprocess, sys
from pathlib import Path as P

root = P(__file__).resolve().parents[2]
# N4 and N5 import compose at module scope. Bind the requested reference
# before either can cache a module from the compatibility checkout.
if "N10_R36" in os.environ:
    oracle = P(os.environ["N10_R36"]).resolve()
    assert len(sys.argv) > 1 and oracle == P(sys.argv[1]).resolve()
    assert subprocess.check_output(
        ["git", "-C", oracle, "rev-parse", "HEAD"], text=True
    ).strip() == "6ab3f0e4372546619b2c816e57063401ff15431b"
    sys.path.insert(0, str(oracle / "sdk"))
    import compose, resource_contracts

sys.path.insert(0, str(root / "tools/n5"))
import verify

sys.path.insert(0, str(root / "tools/n6"))
import verify6 as v

assert __debug__
if len(sys.argv) > 1:
    v.collect(P(sys.argv[1]), {"native/arm/buddy_heap": -4, "native/arm/retain": -4})
else:
    v.collect(P("../tinkertoy-rs-n8test"))
v.sections()
fresh = {}
for k, h in verify.load(v.out / "prior.json").items():
    if k.startswith("N3/"):
        rel = k[3:]
        f = P("target/n3") / rel
        x = verify.load(f.with_suffix(".json"))
        old = verify.load(P("results/native/n3/images.json"))[rel]
        assert x["sha256"] == h == v.sha(f.with_suffix(".elf"))
        assert x["boot"] == old["boot"] and x["features"] == old["features"]
        fresh[rel] = dict(
            sha256=h, original=old["sha256"], sizes=x["sizes"], frames=x["frames"]
        )
assert len(fresh) == 76
verify.save("relinked.json", fresh)
candidate = P("target/n6/candidate.tsv")
before = (root / "results/open-assembly/n10/historical.tsv").read_text().splitlines()
after = candidate.read_text().splitlines()
assert len(after) == 9
if len(sys.argv) > 1:
    assert v.pin.read_text().splitlines() == after
else:
    assert before[0] == after[0]
for prev, line in zip(before[1:], after[1:], strict=True):
    target, pair, h, trace = line.split()
    assert prev.split()[:2] == [target, pair]
    arch = next(a for a, t in v.targets.items() if t == target)
    name = next(n for n, p in v.pairs.items() if p == pair)
    assert v.sha(P("target/n6") / arch / f"observe-{name}-full.elf") == h
    path = v.out / f"{arch}-{pair}.json"
    x, y = verify.load(path), verify.load(root / path)
    assert x.pop("sha256") == h and y.pop("sha256") == prev.split()[2] and x == y
# Keep historical archives and authority unchanged. The validator resolves
# sibling files relative to D, so use a separate observation-only directory.
import shutil, tempfile

with tempfile.TemporaryDirectory(dir="target") as folder:
    verify.D = P(folder) / "n6"
    shutil.copytree(v.out, verify.D)
    (verify.D.parent / "n3").mkdir()
    shutil.copyfile(v.out / "relinked.json", verify.D.parent / "n3/images.json")
    v.pin = candidate
    v.validate()
verify.D = v.out
(v.out / "observed.tsv").write_bytes(candidate.read_bytes())
verify.save(
    "sha256.json",
    {
        p.name: v.hashlib.sha256(p.read_text().encode()).hexdigest()
        for p in v.out.iterdir()
        if p.name != "sha256.json"
    },
)
