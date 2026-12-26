"""Optional audit of approved and freshly observed full-protection ELFs."""

from pathlib import Path as P
import hashlib, io, json, sys

sys.path.insert(0, ".emu")
from elftools.elf.elffile import ELFFile

assert __debug__
old, current = map(P, sys.argv[1:])
out = P("results/open-assembly/n18")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def sections(path, expected):
    data = path.read_bytes()
    assert sha(data) == expected
    return {s.name: s.data() for s in ELFFile(io.BytesIO(data)).iter_sections()}


pins = P("host/contract-check/evidence.tsv").read_text().splitlines()
fresh = (current / "target/n6/candidate.tsv").read_text().splitlines()
assert pins[0] == fresh[0]
observations = {}
for a, b in zip(pins[1:], fresh[1:], strict=True):
    t, key, prev, _ = a.split()
    assert b.split()[:2] == [t, key]
    arch = "arm" if t.startswith("thumb") else "ia32"
    now = b.split()[2]
    name = {
        "lazy-free_list": "default",
        "linked-free_list": "linked",
        "lazy-buddy": "buddy",
        "lazy-free_list-kill": "kill",
    }[key]
    p = P("target/n6") / arch / f"observe-{name}-full.elf"
    x = sections(old / p, prev)
    y = sections(current / p, now)
    assert x.keys() == y.keys()
    observations[arch + "-" + key] = dict(
        approved=prev,
        candidate=now,
        sections={
            k: dict(
                before=sha(v), after=sha(y[k]), old_bytes=len(v), new_bytes=len(y[k])
            )
            for k, v in x.items()
            if k
        },
    )
(out / "review/sections.json").write_text(
    json.dumps(observations, sort_keys=True, indent=2) + "\n", newline="\n"
)
