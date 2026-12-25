"""Run inside a disposable N14 replay tree, with a separate frozen ELF directory."""

import hashlib, json, shutil, sys
from pathlib import Path as P

sys.path.insert(0, "tools/n4")
from replay import boot, recipes

assert __debug__
original = P(sys.argv[1]).resolve()
assert original != P.cwd()
work = P("target/n15-pins")
work.mkdir(exist_ok=True)
archive = P("results/open-assembly/n14/legacy")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


approved = P("host/contract-check/evidence.tsv").read_text().splitlines()
candidate = P("target/n6/candidate.tsv").read_text().splitlines()
assert len(approved) == 9 and approved[0] == candidate[0]
for prior, new in zip(approved[1:], candidate[1:], strict=True):
    target, key, elf, trace = prior.split()
    t, k, h, g = new.split()
    assert (t, k) == (target, key)
    arch = "arm" if t.startswith("thumb") else "ia32"
    entry = archive / f"{arch}-{key}.json"
    fresh = work / entry.name
    if not fresh.exists():
        shutil.copyfile(entry, fresh)
    assert sha(fresh) == g and json.loads(fresh.read_bytes())["sha256"] == h
    frozen = next(
        p
        for p in (original / "target/n6" / arch).glob("observe-*.elf")
        if sha(p) == elf
    )
    image = work / "approved" / f"{arch}-{key}.elf"
    image.parent.mkdir(exist_ok=True)
    shutil.copyfile(frozen, image)
    boot(arch, key, "observe", dict(recipes())[key], image)
    result = image.with_suffix(".json")
    assert sha(result) == trace
    assert dict(json.loads(fresh.read_bytes()), sha256=elf) == json.loads(
        result.read_bytes()
    )
    # Keep the two independent runs separate. Only approved bytes enter the pinned suite.
    shutil.copyfile(result, entry)
